"""Offline accommodation candidate matching. No network or publishing."""
import argparse
import csv
import hashlib
import io
import math
import json
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path
import re
import tempfile
from .geo import mesafe_km, valid_point
from .konaklama_queue import fold, category, canonical_location, CATEGORIES, IL_ILCE, ambiguous_lodging

MAX_BYTES = 20 * 1024 * 1024
MAX_ROWS = 30000
MAX_FUZZY_COMPARISONS = 10000
MAX_FUZZY_WORK = 15000000
ALIASES = {
    "name": {"ad", "name", "tesis_adi", "tesis_adi_ornek_yazim"},
    "province": {"il", "province"},
    "district": {"ilce", "district"},
    "category": {"tur", "type", "category", "tesis_turu", "tesis_turleri"},
}
STATES = ("exact_unique", "alias_candidate", "fuzzy_candidate", "manual_review", "no_match", "excluded")
GENERIC = set("otel hotel hotels pansiyon pension apart apartotel motel butik boutique hostel bungalow bungalov kamp camping karavan tatil koyu evleri evi konaklama tesisleri tesis".split())


def normalized(value):
    return " ".join(re.findall(r"[^\W_]+", fold(value), flags=re.UNICODE))


def alias(value):
    result = " ".join(token for token in value.split() if token not in GENERIC)
    return result if len(result.replace(" ", "")) >= 3 else ""


def _safe_name(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 250 or any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise ValueError("Invalid facility name")
    return value.strip()


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


OVERTURE_TYPES = {
    "hotel": "Otel", "motel": "Motel", "hostel": "Hostel",
    "campground": "Kamp / karavan", "rv_park": "Kamp / karavan",
    "service_apartment": "Apart",
    # These broad Overture types do not imply a specific Turkish accommodation class.
    "holiday_rental_home": "Diğer / inceleme", "cabin": "Diğer / inceleme",
    "ski_resort": "Diğer / inceleme", "resort": "Diğer / inceleme",
    "inn": "Diğer / inceleme", "lodging": "Diğer / inceleme",
    "lodge": "Diğer / inceleme", "bed_and_breakfast": "Diğer / inceleme",
}


def _source_details(row):
    """Retain only explicit, supplied Overture provenance, never geometry or other metadata."""
    required = {"id", "confidence", "sources", "licenses", "release"}
    if not required.issubset(row):
        if "release" in row and "id" in row:
            raise ValueError("Overture projection lacks source/license/confidence fields")
        return None
    ident = _safe_name(row["id"])
    release = _safe_name(row["release"])
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}\.\d+", release):
        raise ValueError("Invalid Overture release")
    confidence = row["confidence"]
    if isinstance(confidence, bool):
        raise ValueError("Invalid confidence")
    try:
        confidence = float(confidence)
    except (ValueError, TypeError) as exc:
        raise ValueError("Invalid confidence") from exc
    if not math.isfinite(confidence) or not 0 <= confidence <= 1:
        raise ValueError("Invalid confidence")
    def metadata(value):
        if isinstance(value, list) and all(isinstance(v, str) for v in value):
            value = "; ".join(value)
        if not isinstance(value, str) or not value.strip() or len(value) > 1000 or any(ord(c) < 32 for c in value):
            raise ValueError("Invalid source/license provenance")
        return value.strip()
    return {"reported_gers_id": ident, "release": release,
            "source_confidence": confidence, "sources": metadata(row["sources"]),
            "licenses": metadata(row["licenses"]), "provenance_verified": False}


_CATEGORIES = {fold(c): c for c in CATEGORIES}
REVIEW_DISTANCE_KM = 0.25
# 0.0025 degrees latitude and 0.005 longitude are each wider than 250 m
# throughout the accepted Turkey bounding box; inspect adjacent cells only.
NEARBY_POOL_LIMIT = 1000
MAX_NEARBY_CHECKS = 100000
_WEAK_FUZZY = set("grand royal thermal termal resort spa palace beach residence suites suite luxury city".split())
_LOCALITY_WORDS = set(normalized(" ".join(IL_ILCE.keys())).split())
_LOCALITY_WORDS.update(normalized(place) for districts in IL_ILCE.values() for place in districts.split(",")
                       if len(normalized(place)) >= 4 and " " not in normalized(place))


def _cell(point):
    return math.floor(point[0] / .0025), math.floor(point[1] / .005)


def _branch_markers(value):
    return set(re.findall(r"\b(?:blok|sube|bina)\s+([a-z]|[0-9]+)\b", value)
               + re.findall(r"\b([a-z]|[0-9]+)\s+(?:blok|sube|bina)\b", value)
               + re.findall(r"\b([0-9]+)$", value))


def _weak_fuzzy_pair(row, ref):
    # Similar district/marketing words alone don't distinguish a property.
    weak = GENERIC | _WEAK_FUZZY | set(normalized(row["province"] + " " + row["district"]).split())
    left = set(row["alias"].split()) - weak
    right = set(ref["alias"].split()) - weak
    # A locality can be embedded in a name outside its administrative area.
    # Similar names still need a shared distinguishing token other than locality.
    locality = _LOCALITY_WORDS
    left -= locality
    right -= locality
    common = left & right
    different = left ^ right
    return not common or (len(common) == 1 and bool(left - right) and bool(right - left)
                          and all(len(token) <= 3 for token in different))


def _branch_conflict(row, ref):
    left = _branch_markers(row["normalized"])
    right = _branch_markers(ref["normalized"])
    return bool(left and right and left != right)


def _point(row, columns, geometry):
    """Transient comparison only. No coordinates, addresses or URLs in reports."""
    lat = [h for k in ("lat", "latitude", "enlem") for h in columns[k]]
    lon = [h for k in ("lon", "lng", "longitude", "boylam") for h in columns[k]]
    if geometry is ... and "geometry" in row:
        geometry = row["geometry"]
    if "coordinates" in row:
        if geometry is not ...:
            return "invalid"
        geometry = {"type": "Point", "coordinates": row["coordinates"]}
    if not lat and not lon and geometry is ...:
        return None
    if geometry is not ...:
        if lat or lon or not isinstance(geometry, dict) or geometry.get("type") != "Point":
            return "invalid"
        coords = geometry.get("coordinates")
        if not isinstance(coords, list) or len(coords) not in (2, 3):
            return "invalid"
        x, y = coords[:2]
    else:
        if len(lat) != 1 or len(lon) != 1:
            return "incomplete"
        x, y = row[lon[0]], row[lat[0]]
    if isinstance(x, bool) or isinstance(y, bool):
        return "invalid"
    try:
        x, y = float(x), float(y)
    except (ValueError, TypeError, OverflowError):
        return "invalid"
    # A broad envelope rejects impossible points for this Turkey-only list.
    # It cannot verify a province, district, entrance or even the country.
    if not valid_point(y, x) or not (35 <= y <= 43 and 25 <= x <= 46):
        return "invalid"
    return y, x


def _id_evidence(a, b):
    left, right = a.get("source_id"), b.get("source_id")
    if not left or not right:
        return "missing"
    if bool(a.get("source_details")) != bool(b.get("source_details")):
        return "different_namespaces"
    return "same_reported_id" if left == right else "different_reported_ids"


def _evidence(a, b):
    left, right = a.get("_point"), b.get("_point")
    if left is None and right is None:
        location = "not_provided"
    elif "invalid" in (left, right):
        location = "invalid"
    elif not isinstance(left, tuple) or not isinstance(right, tuple):
        location = "incomplete"
    else:
        location = "far" if mesafe_km(left, right) > REVIEW_DISTANCE_KM else "near_unverified"
    name = "exact" if a["normalized"] == b["normalized"] else (
        "alias" if a["alias"] and a["alias"] == b["alias"] else "similar")
    return {"id": _id_evidence(a, b), "name": name, "coordinates": location,
            "same_area": (a["province"], a["district"]) == (b["province"], b["district"]),
            "same_category": a["category"] == b["category"] and a["category"] not in (None, "Diğer / inceleme")}


def read_input(path, source_label, *, scope=None, scope_confirmed=False):
    """Read permitted fields, ignoring private extras. Points are transient."""
    source_label = _safe_name(source_label)
    if scope and scope_confirmed is not True:
        raise ValueError("Confirm that the reference file was prefiltered to the declared single district")
    if scope_confirmed and not scope:
        raise ValueError("A confirmed scope requires province and district")
    scope = canonical_location(*scope) if scope else None
    path = Path(path)
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Input exceeds 20 MiB")
    contents = raw.decode("utf-8-sig")
    geometries = None
    if path.suffix.lower() == ".csv":
        reader = csv.DictReader(io.StringIO(contents), strict=True)
        headers = reader.fieldnames or []
        if len(set(headers)) != len(headers):
            raise ValueError("Duplicate CSV header")
        rows = list(reader)
        if any(None in row or any(v is None for v in row.values()) for row in rows):
            raise ValueError("Malformed CSV row")
    elif path.suffix.lower() in (".json", ".geojson"):
        try:
            rows = json.loads(contents, object_pairs_hook=_object)
        except RecursionError as exc:
            raise ValueError("Input JSON nesting is too deep") from exc
        if isinstance(rows, dict) and rows.get("type") == "FeatureCollection":
            features = rows.get("features")
            if not isinstance(features, list) or not all(isinstance(feature, dict) and
                    feature.get("type") == "Feature" and isinstance(feature.get("properties"), dict) for feature in features):
                raise ValueError("Invalid GeoJSON features")
            if any("id" in f and "id" in f["properties"] and f["id"] != f["properties"]["id"] for f in features):
                raise ValueError("Conflicting GeoJSON IDs")
            geometries = [f.get("geometry") for f in features]
            rows = [dict(f["properties"], **({"id": f["id"]} if "id" in f and "id" not in f["properties"] else {})) for f in features]
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            raise ValueError("JSON must be an array of flat records")
    else:
        raise ValueError("Use UTF-8 CSV or JSON")
    if not rows or len(rows) > MAX_ROWS:
        raise ValueError("Invalid record count (1–30000)")
    result = []
    location_modes = set()
    for i, row in enumerate(rows, 1):
        try:
            columns = defaultdict(list)
            for header in row:
                if not isinstance(header, str):
                    raise ValueError("Invalid header")
                columns[fold(header).replace(" ", "_")].append(header)
            values = {}
            location_mode = tuple(any(columns[c] for c in ALIASES[field]) for field in ("province", "district"))
            location_modes.add(location_mode)
            if scope and (len(location_modes) > 1 or location_mode in ((True, False), (False, True))):
                raise ValueError("Reference scope requires both location columns in every row or neither in all rows")
            for field, choices in ALIASES.items():
                matches = [h for c in choices for h in columns[c]]
                if not matches and scope and field in ("province", "district"):
                    values[field] = scope[0 if field == "province" else 1]
                    continue
                if len(matches) != 1 or not isinstance(row[matches[0]], str):
                    raise ValueError("Each record needs one name, province, district and category column")
                values[field] = row[matches[0]]
            il, ilce = canonical_location(values["province"], values["district"])
            if scope and (il, ilce) != scope:
                raise ValueError("Input district conflicts with supplied single-district scope")
            source_details = _source_details(row)
            source_id = _safe_name(row["id"]) if "id" in row else None
            name = _safe_name(values["name"])
            kind = _safe_name(values["category"])
            norm = normalized(name)
            if not norm:
                raise ValueError("Empty normalized name")
            typ = (OVERTURE_TYPES.get(kind.lower(), "Diğer / inceleme") if source_details
                   else _CATEGORIES.get(fold(kind)) or category(kind))
            point = _point(row, columns, geometries[i-1] if geometries is not None else ...)
            # Exclude sensitive institutional/dorm names even if the type label is generic.
            if category(name) is None:
                typ = None
            elif typ is not None and ambiguous_lodging(norm):
                typ = "Diğer / inceleme"
            result.append({"row": i, "name": name, "province": il, "district": ilce,
                           "category": typ, "normalized": norm, "alias": alias(norm),
                           "source_details": source_details, "source_id": source_id, "_point": point})
        except (ValueError, TypeError) as exc:
            raise ValueError(f"Record {i}: {exc}") from exc
    return result, {"label": source_label, "sha256": hashlib.sha256(raw).hexdigest(), "rows": len(result), "declared_scope": list(scope) if scope else None, "scope_verified": False, "scope_confirmed_by_user": bool(scope_confirmed),
                    "location_origin": "declared_scope" if location_modes == {(False, False)} else "input_columns"}


def compare(candidates, reference, candidate_meta, reference_meta):
    """All matches are proposals, never identity/location/permit confirmations."""
    by_exact, by_alias, by_token = (defaultdict(list) for _ in range(3))
    name_areas = defaultdict(lambda: defaultdict(list))
    name_counts = Counter()
    by_cell = defaultdict(list)
    for ref in reference:
        area = (ref["province"], ref["district"])
        by_exact[(*area, ref["normalized"])].append(ref)
        name_areas[ref["normalized"]][area].append(ref)
        name_counts[ref["normalized"]] += 1
        if ref["category"] is not None and isinstance(ref["_point"], tuple):
            by_cell[(*area, *_cell(ref["_point"]))].append(ref)
        if ref["alias"]:
            by_alias[(*area, ref["alias"])].append(ref)
            for token in set(ref["alias"].split()):
                if len(token) >= 4:
                    by_token[(*area, token)].append(ref)
    alias_counts = Counter(r["alias"] for r in reference if r["alias"])
    reported_ids = {(bool(r.get("source_details")), r["source_id"]): r for r in reference if r.get("source_id")}
    reference_ids = Counter(r["source_id"] for r in reference if r.get("source_id"))
    candidate_ids = Counter(r["source_id"] for r in candidates if r.get("source_id"))
    scope = tuple(reference_meta.get("declared_scope") or ())
    candidate_dups = Counter((r["province"], r["district"], r["normalized"]) for r in candidates)
    alias_dups = Counter((r["province"], r["district"], r["alias"]) for r in candidates if r["alias"])
    results = []
    fuzzy_comparisons = 0
    fuzzy_work = 0
    fuzzy_exhausted = False
    nearby_checks = 0
    for row in candidates:
        area = (row["province"], row["district"])
        key = (*area, row["normalized"])
        suggestions = []
        count = 0
        reason = ""
        state = "no_match"
        if row["category"] is None:
            state, reason = "excluded", "excluded_category_or_name"
        elif scope and area != scope:
            state, reason = "manual_review", "outside_declared_reference_scope"
        else:
            exact = by_exact[key]
            alias_matches = by_alias[(*area, row["alias"])] if row["alias"] else []
            cross_count = name_counts[row["normalized"]] - len(exact)
            if exact:
                count = len(exact)
                suggestions = [(r, 1.0) for r in exact[:5]]
                state, reason = ("exact_unique", "one_exact_name_same_area") if count == 1 else ("manual_review", "multiple_exact_rows")
            elif alias_matches:
                count = len(alias_matches)
                suggestions = [(r, 1.0) for r in alias_matches[:5]]
                state, reason = ("alias_candidate", "generic_words_removed") if count == 1 else ("manual_review", "multiple_alias_rows")
            elif cross_count:
                count = cross_count
                for other_area, records in name_areas[row["normalized"]].items():
                    if other_area != area:
                        suggestions.extend((r, 1.0) for r in records[:5-len(suggestions)])
                    if len(suggestions) == 5:
                        break
                state, reason = "manual_review", "same_name_other_district"
            elif row["alias"]:
                if candidate_dups[key] > 1 or alias_dups[(*area, row["alias"])] > 1 or (
                        row.get("source_id") and candidate_ids[row["source_id"]] > 1):
                    # The final duplicate reason below makes expensive fuzzy work unnecessary.
                    blocks = []
                else:
                    blocks = [by_token[(*area, token)] for token in sorted(set(row["alias"].split())) if len(token) >= 4]
                pool = {}
                # Refuse over-broad blocks without copying/iterating every row.
                if fuzzy_exhausted and any(blocks):
                    state, reason = "manual_review", "fuzzy_budget_exhausted_incomplete"
                    count = None
                elif any(len(block) > 1000 for block in blocks):
                    state, reason = "manual_review", "too_many_possible_rows"
                    count = None
                else:
                    for block in blocks:
                        pool.update((r["row"], r) for r in block)
                        if len(pool) > 1000:
                            break
                    if len(pool) > 1000:
                        state, reason = "manual_review", "too_many_possible_rows"
                        count = None
                    else:
                        work = sum(len(row["alias"]) * len(r["alias"]) for r in pool.values())
                        if fuzzy_comparisons + len(pool) > MAX_FUZZY_COMPARISONS or fuzzy_work + work > MAX_FUZZY_WORK:
                            state, reason = "manual_review", "fuzzy_budget_exhausted_incomplete"
                            count = None
                            fuzzy_exhausted = True
                        else:
                            fuzzy_comparisons += len(pool)
                            fuzzy_work += work
                            for r in sorted(pool.values(), key=lambda item: item["row"]):
                                score = SequenceMatcher(None, row["alias"], r["alias"], autojunk=False).ratio()
                                if score >= 0.82:
                                    suggestions.append((r, score))
                            suggestions.sort(key=lambda item: (-item[1], item[0]["row"]))
                            count = len(suggestions)
                            suggestions = suggestions[:5]
                            if count:
                                state, reason = ("fuzzy_candidate", "similar_distinctive_name") if count == 1 else ("manual_review", "multiple_fuzzy_rows")
            if state == "no_match" and row["alias"] and isinstance(row["_point"], tuple):
                x, y = _cell(row["_point"])
                cells = [by_cell.get((*area, x + i, y + j), ()) for i in (-1, 0, 1) for j in (-1, 0, 1)]
                cell_count = sum(map(len, cells))
                if cell_count > NEARBY_POOL_LIMIT:
                    state, reason, count = "manual_review", "nearby_pool_too_broad", None
                elif nearby_checks + cell_count > MAX_NEARBY_CHECKS:
                    state, reason, count = "manual_review", "nearby_budget_exhausted_incomplete", None
                else:
                    nearby_checks += cell_count
                    pool = [r for cell in cells for r in cell
                            if r["alias"] and mesafe_km(row["_point"], r["_point"]) <= REVIEW_DISTANCE_KM]
                    work = sum(len(row["alias"]) * len(r["alias"]) for r in pool)
                    if pool and (fuzzy_exhausted or fuzzy_comparisons + len(pool) > MAX_FUZZY_COMPARISONS
                                 or fuzzy_work + work > MAX_FUZZY_WORK):
                        state, reason, count = "manual_review", "fuzzy_budget_exhausted_incomplete", None
                        fuzzy_exhausted = True
                    else:
                        fuzzy_comparisons += len(pool)
                        fuzzy_work += work
                        for r in pool:
                            score = SequenceMatcher(None, row["alias"], r["alias"], autojunk=False).ratio()
                            if score >= 0.82:
                                suggestions.append((r, score))
                        if suggestions:
                            suggestions.sort(key=lambda item: (-item[1], item[0]["row"]))
                            count = len(suggestions)
                            suggestions = suggestions[:5]
                            state, reason = "manual_review", "nearby_similar_name_unverified"
            if row.get("source_id") and candidate_ids[row["source_id"]] > 1:
                state, reason = "manual_review", "duplicate_candidate_source_id"
            elif candidate_dups[key] > 1:
                state, reason = "manual_review", "duplicate_candidate_name"
            elif row["alias"] and alias_dups[(*area, row["alias"])] > 1:
                state, reason = "manual_review", "duplicate_candidate_alias"
            elif not any(len(token) >= 3 and token not in GENERIC for token in row["normalized"].split()):
                state, reason = "manual_review", "non_distinctive_name"
            elif row["category"] == "Diğer / inceleme":
                state, reason = "manual_review", "unknown_candidate_category"
            elif suggestions and any(r.get("source_id") and
                    reference_ids[r["source_id"]] > 1 for r, _ in suggestions):
                state, reason = "manual_review", "duplicate_reference_source_id"
            elif suggestions and any(r["category"] != row["category"] for r, _ in suggestions):
                state, reason = "manual_review", "category_mismatch_or_unknown"
            elif state == "exact_unique" and cross_count:
                state, reason = "manual_review", "same_name_also_other_district"
            elif state in ("exact_unique", "alias_candidate") and row["alias"] and (
                    alias_counts[row["alias"]] > 1 or cross_count):
                state, reason = "manual_review", "ambiguous_reference_alias"
            elif state == "alias_candidate" and len(row["alias"].replace(" ", "")) < 5:
                state, reason = "manual_review", "short_alias_unverified"
            elif state == "fuzzy_candidate" and any(_branch_conflict(row, r) for r, _ in suggestions):
                state, reason = "manual_review", "different_branch_markers"
            elif state == "fuzzy_candidate" and any(alias_counts[r["alias"]] > 1 for r, _ in suggestions):
                state, reason = "manual_review", "ambiguous_reference_fuzzy_alias"
            elif state == "fuzzy_candidate" and any(_weak_fuzzy_pair(row, r) for r, _ in suggestions):
                state, reason = "manual_review", "weak_distinctive_name"
            elif state in ("exact_unique", "alias_candidate", "fuzzy_candidate") and reference_meta.get("location_origin") == "declared_scope":
                state, reason = "manual_review", "declared_scope_" + state + "_unverified"
            same_id = reported_ids.get((bool(row.get("source_details")), row.get("source_id")))
            if same_id and (not suggestions or same_id["row"] != suggestions[0][0]["row"]):
                state, reason = "manual_review", "reported_id_points_elsewhere"

        evidence = [_evidence(row, ref) for ref, _ in suggestions]
        if state in ("exact_unique", "alias_candidate", "fuzzy_candidate"):
            hint = evidence[0]
            if hint["coordinates"] in ("far", "invalid", "incomplete"):
                state, reason = "manual_review", "coordinates_" + hint["coordinates"]
            elif hint["id"] == "different_reported_ids":
                state, reason = "manual_review", "different_reported_ids"
        results.append({"candidate_row": row["row"], "province": row["province"], "district": row["district"],
                        "category": row["category"] or "", "name": row["name"], "candidate_source_id": row.get("source_id"), "state": state, "reason": reason,
                        "reference_location_origin": reference_meta.get("location_origin", "input_columns"),
                        "suggestion_count": count, "suggestions": [{"reference_row": r["row"], "name": r["name"],
                            "province": r["province"], "district": r["district"], "category": r["category"] or "",
                            "score": round(score, 4), "reference_source_id": r.get("source_id"), "source_details": r.get("source_details"),
                            "evidence": hint} for (r, score), hint in zip(suggestions, evidence)],
                        "review_required": state not in ("no_match", "excluded"),
                        "source_link_verified": False, "location_verified": False,
                        "identity_verified": False, "route_eligible": False})
    # Any multiple candidate rows suggesting the same sole reference require manual review.
    proposal_counts = Counter(r["suggestions"][0]["reference_row"] for r in results
                              if r["suggestion_count"] == 1 and r["suggestions"])
    for row in results:
        if row["suggestion_count"] == 1 and row["suggestions"] and proposal_counts[row["suggestions"][0]["reference_row"]] > 1:
            row["state"], row["reason"] = "manual_review", "many_candidates_one_reference"
    return {"schema": 2, "algorithm": "district-name-v5", "candidate_source": candidate_meta,
            "reference_source": reference_meta, "private_local_only": True,
            "fuzzy_work": {"comparisons": fuzzy_comparisons, "work_units": fuzzy_work,
                           "comparison_limit": MAX_FUZZY_COMPARISONS, "work_limit": MAX_FUZZY_WORK, "budget_exhausted": fuzzy_exhausted},
            "counts": {state: sum(r["state"] == state for r in results) for state in STATES}, "results": results}


def run(candidate_path, reference_path, candidate_label, reference_label, *, authorized=False, reference_scope=None, reference_scope_confirmed=False):
    if authorized is not True:
        raise ValueError("Confirm both local sources are authorized for this private use")
    candidates, cmeta = read_input(candidate_path, candidate_label)
    reference, rmeta = read_input(reference_path, reference_label, scope=reference_scope, scope_confirmed=reference_scope_confirmed)
    if cmeta["sha256"] == rmeta["sha256"]:
        raise ValueError("Choose two separate input datasets")
    return compare(candidates, reference, cmeta, rmeta)


def _csv_cell(value):
    value = str(value)
    return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value


def export(report):
    """Unique private output folder, no overwrite, no source copy, no upload."""
    root = Path("output/konaklama-match").resolve()
    root.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="private-", dir=root))
    with (folder / "comparison.json").open("x", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
    fields = ["candidate_row", "province", "district", "category", "name", "candidate_source_id", "state", "reason",
              "reference_location_origin", "suggestion_count", "suggestions", "review_required",
              "source_link_verified", "location_verified", "identity_verified", "route_eligible"]
    with (folder / "comparison.csv").open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in report["results"]:
            writer.writerow({k: _csv_cell(json.dumps(v, ensure_ascii=False) if k == "suggestions" else v) for k, v in row.items()})
    return folder


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidates")
    parser.add_argument("reference")
    parser.add_argument("--candidate-source", required=True)
    parser.add_argument("--reference-source", required=True)
    parser.add_argument("--authorized-local-use", action="store_true")
    parser.add_argument("--reference-province")
    parser.add_argument("--reference-district")
    parser.add_argument("--confirm-reference-prefiltered", action="store_true")
    args = parser.parse_args(argv)
    try:
        if bool(args.reference_province) != bool(args.reference_district):
            raise ValueError("Provide both reference province and district")
        scope = (args.reference_province, args.reference_district) if args.reference_province else None
        report = run(args.candidates, args.reference, args.candidate_source, args.reference_source,
                     authorized=args.authorized_local_use, reference_scope=scope,
                     reference_scope_confirmed=args.confirm_reference_prefiltered)
        folder = export(report)
    except (OSError, ValueError, csv.Error) as exc:
        parser.exit(2, f"{exc}\n")
    print(json.dumps(report["counts"]), folder)


if __name__ == "__main__":
    main()
