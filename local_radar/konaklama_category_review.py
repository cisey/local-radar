"""Private, offline accommodation category suggestions for already-held Overture rows.

This sidecar does not change the Local Radar matcher, a candidate's category,
review state, identity, location, or publication eligibility.
"""
import argparse
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import tempfile

from . import konaklama_match as match
from .konaklama_queue import ambiguous_lodging, excluded_lodging

MAX_REPORT_BYTES = 128 * 1024 * 1024
UNKNOWN = "Diğer / inceleme"
LICENSES = {"CDLA-Permissive-2.0", "Apache-2.0", "CC0-1.0"}

# A name must independently contain an explicit type cue. Provider taxonomy
# alone is insufficient for the unknown categories. Compounds are consumed
# before individual keywords so "apart otel" is not a conflicting signal.
SIGNALS = [
    ("Apart", r"\b(?:apart otel|apart hotel|aparthotel|apartotel)\b"),
    ("Butik otel", r"\b(?:butik otel|butik hotel|boutique hotel)\b"),
    ("Bungalov", r"\b(?:bungalov(?:u|lar|lari)?|bungalow(?:s)?)\b"),
    ("Villa", r"\b(?:villa(?:si|lar|lari)?|villas)\b"),
    ("Dağ evi", r"\b(?:dag ev(?:i|leri)|mountain hut)\b"),
    ("Tiny House", r"\b(?:tiny house(?:s)?|tinyhome)\b"),
    ("Pansiyon", r"\b(?:pansiyon(?:u|lari)?|pension)\b"),
    ("Apart", r"\bapart(?:i|lari)?\b"),
    ("Tatil köyü", r"\btatil koyu\b"),
    ("Motel", r"\bmotel(?:i|leri)?\b"),
    ("Hostel", r"\bhostel(?:s)?\b"),
    ("Kamp / karavan", r"\b(?:kamp(?:i|ing)?|camping|campground|karavan|rv park)\b"),
    ("Öğretmenevi", r"\b(?:ogretmenevi|ogretmen evi)\b"),
    ("Misafirhane", r"\b(?:misafirhane(?:si)?|konukevi|konuk evi)\b"),
    ("Otel", r"\b(?:otel(?:i|leri)?|hotel(?:s)?)\b"),
]
SIGNALS = [(label, re.compile(pattern)) for label, pattern in SIGNALS]
# Distinct service words in a name may be valid amenities or non-lodging
# businesses. Either way, keep category uncertain rather than infer/delete.
MIXED = re.compile(
    r"\b(?:restaurant(?:s)?|restorant(?:i)?|restoran(?:i|lari)?|lokanta(?:si)?|"
    r"cafe(?:si)?|kafe(?:si)?|bistro|pastane(?:si)?|kahvalti|dugun|emlak|"
    r"bufe|market|magaza|ekipman(?:lari)?|rent a car|kayak merkezi|"
    r"piknik|kampus|ogrenci|evcil hayvan pansiyonu)\b"
    r"|\b(?:kiz|erkek)\s+(?:pansiyon(?:u|lari)?|hostel)\b")
ALL = {label for label, _ in SIGNALS}
COMPATIBLE = {
    "lodging": ALL,
    "holiday_rental_home": {"Villa", "Bungalov", "Dağ evi", "Tiny House", "Apart"},
    "cabin": {"Bungalov", "Dağ evi", "Tiny House"},
    "mountain_hut": {"Dağ evi"},
    "lodge": {"Bungalov", "Dağ evi", "Pansiyon", "Tiny House"},
    "inn": {"Pansiyon", "Otel", "Butik otel"},
    "bed_and_breakfast": {"Pansiyon"},
    "resort": {"Tatil köyü", "Otel", "Butik otel"},
    "hotel": {"Otel", "Butik otel"},
    "motel": {"Motel"},
    "hostel": {"Hostel"},
    "service_apartment": {"Apart"},
    "campground": {"Kamp / karavan"},
    "rv_park": {"Kamp / karavan"},
    # ski_resort covers non-accommodation activities. Do not infer a category.
}


def propose(name, reported_type):
    """One explicit compatible cue, or an unresolved reason. Never verification."""
    normalized = match.normalized(name)
    if excluded_lodging(normalized):
        return None, "excluded_scope", []
    remaining = normalized
    labels = set()
    for label, pattern in SIGNALS:
        if pattern.search(remaining):
            labels.add(label)
            remaining = pattern.sub(" ", remaining)
    signals = sorted(labels)
    if ambiguous_lodging(normalized) or MIXED.search(normalized):
        return None, "mixed_business_signals", signals
    if len(labels) > 1:
        return None, "multiple_category_signals", signals
    if not labels:
        return None, "no_explicit_name_signal", []
    label = next(iter(labels))
    if label not in COMPATIBLE.get(reported_type, set()):
        return None, "provider_type_conflict_or_unsupported", signals
    return label, "compatible_explicit_name_and_reported_type", signals


def _read_bytes(path, limit):
    with Path(path).open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Input exceeds size limit")
    return raw


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _read_report(path):
    raw = _read_bytes(path, MAX_REPORT_BYTES)
    report = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=match._object)
    if not isinstance(report, dict) or report.get("schema") != 2 or report.get("algorithm") != "district-name-v5" or report.get("private_local_only") is not True:
        raise ValueError("Expected a private current Local Radar comparison report")
    return report, _sha(raw)


def review(source_path, comparison_path, *, authorized=False):
    """Read an exact source/report pair; preserve all existing matching decisions."""
    if authorized is not True:
        raise ValueError("Confirm authorized private local source use")
    if Path(source_path).suffix.lower() != ".csv":
        raise ValueError("Expected the standard local Overture CSV projection")
    raw = _read_bytes(source_path, match.MAX_BYTES)
    report, report_sha = _read_report(comparison_path)
    source_sha = _sha(raw)
    source_meta = report.get("candidate_source")
    if not isinstance(source_meta, dict) or source_meta.get("sha256") != source_sha:
        raise ValueError("Comparison candidate input hash differs")
    # Reuse matcher validation (scope, category, provenance, row count,
    # coordinates, duplicates in headers), then tie exact CSV bytes to it.
    candidates, meta = match.read_input(source_path, "Local Overture review")
    if meta["sha256"] != source_sha:
        raise ValueError("Source changed during review")
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")), strict=True)
    necessary = {"id", "name", "category", "province", "district", "release", "sources", "licenses", "confidence"}
    if not necessary.issubset(reader.fieldnames or ()):
        raise ValueError("Expected standard Overture source columns")
    raw_rows = list(reader)
    rows = report.get("results")
    if not isinstance(rows, list) or len(rows) != len(candidates) or len(raw_rows) != len(candidates):
        raise ValueError("Comparison row count differs")
    expected = {r["row"]: (r, orig) for r, orig in zip(candidates, raw_rows)}
    seen = set()
    output = []
    states = Counter()
    existing_reasons = Counter()
    suggestions = Counter()
    unresolved = Counter()
    unknown_reason_count = unknown_reason_suggested = 0
    ambiguous_count = 0
    for r in rows:
        if not isinstance(r, dict):
            raise ValueError("Invalid comparison row")
        i = r.get("candidate_row")
        if type(i) is not int or i in seen or i not in expected:
            raise ValueError("Duplicate or unknown candidate row")
        seen.add(i)
        a, orig = expected[i]
        if not a.get("source_details") or any(r.get(k) is not False for k in
                ("identity_verified", "location_verified", "source_link_verified", "route_eligible")):
            raise ValueError("Comparison is not an unverified Overture candidate report")
        if any(r.get(k) != a[k] for k in ("name", "province", "district")) or r.get("candidate_source_id") != a["source_id"] or r.get("category") != (a["category"] or ""):
            raise ValueError("Comparison row does not match its source")
        state = r.get("state")
        reason = r.get("reason")
        if state not in match.STATES or not isinstance(reason, str) or r.get("review_required") is not (state not in ("no_match", "excluded")):
            raise ValueError("Invalid comparison state or review flag")
        states[state] += 1
        if state != "manual_review" or a["category"] != UNKNOWN:
            continue
        existing_reasons[reason] += 1
        if reason == "unknown_candidate_category":
            unknown_reason_count += 1
        provider = orig["category"].strip().lower()
        license_values = {s.strip() for s in orig["licenses"].split(";")}
        if not license_values or not license_values <= LICENSES:
            label, code, signals = None, "unsupported_reported_license", []
        else:
            label, code, signals = propose(a["name"], provider)
        if label:
            suggestions[label] += 1
            if reason == "unknown_candidate_category":
                unknown_reason_suggested += 1
        else:
            unresolved[code] += 1
        if code in ("mixed_business_signals", "multiple_category_signals", "provider_type_conflict_or_unsupported"):
            ambiguous_count += 1
        output.append({
            "candidate_row": i, "candidate_source_id": a["source_id"], "province": a["province"], "district": a["district"],
            "name": a["name"], "reported_provider_type": provider, "current_category": a["category"], "match_state": state,
            "match_reason": reason, "suggested_category": label or "", "suggestion_reason": code,
            "explicit_name_signals": "; ".join(signals), "review_required": True,
            "category_verified": False, "identity_verified": False, "location_verified": False,
            "source_link_verified": False, "route_eligible": False, "publish_eligible": False,
        })
    counts = report.get("counts")
    expected_counts = {s: states[s] for s in match.STATES}
    if counts != expected_counts:
        raise ValueError("Comparison state totals differ")
    summary = {
        "schema": 1, "private_local_only": True, "source_sha256": source_sha, "comparison_sha256": report_sha,
        "candidate_count": len(candidates), "unchanged_comparison_counts": expected_counts,
        "unknown_manual_rows": len(output), "suggestion_count": sum(suggestions.values()),
        "unresolved_count": sum(unresolved.values()), "ambiguous_count": ambiguous_count,
        "unknown_category_reason_rows": unknown_reason_count,
        "unknown_category_reason_suggested": unknown_reason_suggested,
        "original_manual_review_reasons": dict(sorted(existing_reasons.items())),
        "suggested_categories": dict(sorted(suggestions.items())), "unresolved_reasons": dict(sorted(unresolved.items())),
        "note": "Only review prioritization. Reported provenance is not verified. No category, matching, route or publication decision changes.",
    }
    return summary, output


FIELDS = ["candidate_row", "candidate_source_id", "province", "district", "name", "reported_provider_type",
          "current_category", "match_state", "match_reason", "suggested_category", "suggestion_reason",
          "explicit_name_signals", "review_required", "category_verified", "identity_verified", "location_verified",
          "source_link_verified", "route_eligible", "publish_eligible"]


def _csv_cell(value):
    text = str(value)
    return "'" + text if text.lstrip().startswith(("=", "+", "-", "@")) else text


def export(summary, rows, root="output/konaklama-category-review"):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="private-", dir=root))
    with (folder / "category-summary.json").open("x", encoding="utf-8") as stream:
        json.dump(summary, stream, ensure_ascii=False, indent=2)
    with (folder / "category-review.csv").open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        # Suggested labels first for fast human triage; stable row order within.
        for row in sorted(rows, key=lambda r: (not bool(r["suggested_category"]), r["suggested_category"], r["candidate_row"])):
            writer.writerow({k: _csv_cell(row[k]) for k in FIELDS})
    return folder


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("overture_csv")
    parser.add_argument("comparison_json")
    parser.add_argument("--authorized-local-use", action="store_true")
    parser.add_argument("--output", default="output/konaklama-category-review")
    args = parser.parse_args(argv)
    try:
        report, rows = review(args.overture_csv, args.comparison_json, authorized=args.authorized_local_use)
        folder = export(report, rows, args.output)
    except (OSError, ValueError, csv.Error, RecursionError) as exc:
        parser.exit(2, f"{exc}\n")
    print(json.dumps({k: report[k] for k in ("candidate_count", "unknown_manual_rows", "suggestion_count", "unresolved_count")}), folder)


if __name__ == "__main__":
    main()