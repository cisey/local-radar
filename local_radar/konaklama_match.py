"""Offline accommodation candidate matching. No network or publishing."""
import argparse
import csv
import hashlib
import io
import json
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path
import re
import tempfile
from .konaklama_queue import fold, category, canonical_location, CATEGORIES

MAX_BYTES = 20 * 1024 * 1024
MAX_ROWS = 30000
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
    return result if len(result.replace(" ", "")) >= 5 else ""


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


def read_input(path, source_label):
    """Only four selected fields are retained; extras are ignored, never exported."""
    source_label = _safe_name(source_label)
    path = Path(path)
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Input exceeds 20 MiB")
    contents = raw.decode("utf-8-sig")
    if path.suffix.lower() == ".csv":
        reader = csv.DictReader(io.StringIO(contents), strict=True)
        headers = reader.fieldnames or []
        if len(set(headers)) != len(headers):
            raise ValueError("Duplicate CSV header")
        rows = list(reader)
        if any(None in row or any(v is None for v in row.values()) for row in rows):
            raise ValueError("Malformed CSV row")
    elif path.suffix.lower() == ".json":
        rows = json.loads(contents, object_pairs_hook=_object)
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            raise ValueError("JSON must be an array of flat records")
    else:
        raise ValueError("Use UTF-8 CSV or JSON")
    if not rows or len(rows) > MAX_ROWS:
        raise ValueError("Invalid record count (1–30000)")
    result = []
    for i, row in enumerate(rows, 1):
        try:
            columns = defaultdict(list)
            for header in row:
                if not isinstance(header, str):
                    raise ValueError("Invalid header")
                columns[fold(header).replace(" ", "_")].append(header)
            values = {}
            for field, choices in ALIASES.items():
                matches = [h for c in choices for h in columns[c]]
                if len(matches) != 1 or not isinstance(row[matches[0]], str):
                    raise ValueError("Each record needs one name, province, district and category column")
                values[field] = row[matches[0]]
            il, ilce = canonical_location(values["province"], values["district"])
            name = _safe_name(values["name"])
            kind = _safe_name(values["category"])
            norm = normalized(name)
            if not norm:
                raise ValueError("Empty normalized name")
            typ = next((c for c in CATEGORIES if fold(c) == fold(kind)), category(kind))
            # Exclude sensitive institutional/dorm names even if the type label is generic.
            if category(name) is None:
                typ = None
            result.append({"row": i, "name": name, "province": il, "district": ilce,
                           "category": typ, "normalized": norm, "alias": alias(norm)})
        except (ValueError, TypeError) as exc:
            raise ValueError(f"Record {i}: {exc}") from exc
    return result, {"label": source_label, "sha256": hashlib.sha256(raw).hexdigest(), "rows": len(result)}


def compare(candidates, reference, candidate_meta, reference_meta):
    """All matches are proposals, never identity/location/permit confirmations."""
    by_exact, by_alias, by_token, by_name = (defaultdict(list) for _ in range(4))
    for ref in reference:
        area = (ref["province"], ref["district"])
        by_exact[(*area, ref["normalized"])].append(ref)
        by_name[ref["normalized"]].append(ref)
        if ref["alias"]:
            by_alias[(*area, ref["alias"])].append(ref)
            for token in set(ref["alias"].split()):
                if len(token) >= 4:
                    by_token[(*area, token)].append(ref)
    candidate_dups = Counter((r["province"], r["district"], r["normalized"]) for r in candidates)
    results = []
    for row in candidates:
        area = (row["province"], row["district"])
        key = (*area, row["normalized"])
        suggestions = []
        reason = ""
        state = "no_match"
        if row["category"] is None:
            state, reason = "excluded", "excluded_category_or_name"
        else:
            exact = by_exact[key]
            alias_matches = by_alias[(*area, row["alias"])] if row["alias"] else []
            cross = [r for r in by_name[row["normalized"]] if (r["province"], r["district"]) != area]
            if exact:
                suggestions = [(r, 1.0) for r in exact]
                state, reason = ("exact_unique", "one_exact_name_same_area") if len(exact) == 1 else ("manual_review", "multiple_exact_rows")
            elif alias_matches:
                suggestions = [(r, 1.0) for r in alias_matches]
                state, reason = ("alias_candidate", "generic_words_removed") if len(alias_matches) == 1 else ("manual_review", "multiple_alias_rows")
            elif cross:
                suggestions = [(r, 1.0) for r in cross]
                state, reason = "manual_review", "same_name_other_district"
            elif row["alias"]:
                pool = {r["row"]: r for token in row["alias"].split() if len(token) >= 4 for r in by_token[(*area, token)]}
                # Refuse over-broad blocks rather than pretending a partial search is complete.
                if len(pool) > 1000:
                    state, reason = "manual_review", "too_many_possible_rows"
                else:
                    for r in pool.values():
                        score = SequenceMatcher(None, row["alias"], r["alias"], autojunk=False).ratio()
                        if score >= 0.82:
                            suggestions.append((r, score))
                    suggestions.sort(key=lambda item: (-item[1], item[0]["row"]))
                    if suggestions:
                        state, reason = ("fuzzy_candidate", "similar_distinctive_name") if len(suggestions) == 1 else ("manual_review", "multiple_fuzzy_rows")
            if candidate_dups[key] > 1:
                state, reason = "manual_review", "duplicate_candidate_name"
            elif not any(len(token) >= 3 and token not in GENERIC for token in row["normalized"].split()):
                state, reason = "manual_review", "non_distinctive_name"
            elif row["category"] == "Diğer / inceleme":
                state, reason = "manual_review", "unknown_candidate_category"
            elif suggestions and any(r["category"] != row["category"] for r, _ in suggestions):
                state, reason = "manual_review", "category_mismatch_or_unknown"
            elif state == "exact_unique" and cross:
                state, reason = "manual_review", "same_name_also_other_district"
        results.append({"candidate_row": row["row"], "province": row["province"], "district": row["district"],
                        "category": row["category"] or "", "name": row["name"], "state": state, "reason": reason,
                        "suggestion_count": len(suggestions), "suggestions": [{"reference_row": r["row"], "name": r["name"],
                            "province": r["province"], "district": r["district"], "category": r["category"] or "",
                            "score": round(score, 4)} for r, score in suggestions[:5]],
                        "identity_verified": False, "route_eligible": False})
    return {"schema": 1, "algorithm": "district-name-v1", "candidate_source": candidate_meta,
            "reference_source": reference_meta, "private_local_only": True,
            "counts": {state: sum(r["state"] == state for r in results) for state in STATES}, "results": results}


def run(candidate_path, reference_path, candidate_label, reference_label, *, authorized=False):
    if authorized is not True:
        raise ValueError("Confirm both local sources are authorized for this private use")
    candidates, cmeta = read_input(candidate_path, candidate_label)
    reference, rmeta = read_input(reference_path, reference_label)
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
    fields = ["candidate_row", "province", "district", "category", "name", "state", "reason",
              "suggestion_count", "suggestions", "identity_verified", "route_eligible"]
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
    args = parser.parse_args(argv)
    try:
        report = run(args.candidates, args.reference, args.candidate_source, args.reference_source,
                     authorized=args.authorized_local_use)
        folder = export(report)
    except (OSError, ValueError, csv.Error) as exc:
        parser.exit(2, f"{exc}\n")
    print(json.dumps(report["counts"]), folder)


if __name__ == "__main__":
    main()
