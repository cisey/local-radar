"""Compare the Rust ADM audit with the existing Shapely implementation on local files.

No download, no publication, no source edits. Run with the legacy dependencies
installed. Boundary directory must contain ADM1.geojson and ADM2.geojson.
The optional report is created exclusively, never overwritten.
"""
import argparse
import hashlib
import json
import math
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import ilce_ata

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def number(v):
    try:
        x = float(v)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError, OverflowError):
        return None

def category(distance):
    return "ic" if distance == 0 else "yakin" if distance <= 250 else "orta" if distance <= 1000 else "uzak"

def compare(binary, boundaries, records, site_names):
    adm1, adm2 = (boundaries / f"ADM{i}.geojson" for i in (1, 2))
    paths = [adm1, adm2, records]
    hashes = [digest(p) for p in paths]
    data = json.loads(records.read_text(encoding="utf-8-sig"))
    rows = data if isinstance(data, list) else data["I"]
    if not isinstance(rows, list):
        raise ValueError("records must be a list or an O/I guide")
    request = {"adm1": str(adm1), "adm2": str(adm2), "records": str(records), "site_names": site_names}
    start = time.perf_counter()
    result = json.loads(subprocess.check_output([str(binary.resolve()), "district-audit"],
        input=json.dumps(request, ensure_ascii=False), encoding="utf-8", timeout=1800))
    rust_seconds = time.perf_counter() - start
    old = ilce_ata.SINIR_KLASORU
    start = time.perf_counter()
    try:
        ilce_ata.SINIR_KLASORU = str(boundaries)
        districts, tree = ilce_ata.sinirlari_yukle()  # Does not call indir().
    finally:
        ilce_ata.SINIR_KLASORU = old
    site = {ilce_ata.ilce_anahtar(p, d): (p, d) for p, ds in site_names.items() for d in ds}
    provinces = {ilce_ata.fold(p): p for p in site_names}
    if len(result["rows"]) != len(rows) or result["districts"] != len(districts):
        raise ValueError("row or district count mismatch")
    mismatches = []
    matched = 0
    missing = 0
    for index, (row, output) in enumerate(zip(rows, result["rows"])):
        if output["index"] != index:
            raise ValueError("row order mismatch")
        lat = number(row.get("Enlem", row.get("e")))
        lon = number(row.get("Boylam", row.get("b")))
        got = output["assignment"]
        if lat is None or lon is None or abs(lat) > 90 or abs(lon) > 180:
            expected = None
            missing += 1
        else:
            p, d, m = ilce_ata.yer_bul(districts, tree, lat, lon)
            p, d = site.get(ilce_ata.ilce_anahtar(p, d), (provinces.get(ilce_ata.fold(p), p), d))
            expected = {"province": p, "district": d, "category": category(m), "distance_m": m}
        equal = (got is None and expected is None) or (
            got is not None and expected is not None
            and all(got[k] == expected[k] for k in ("province", "district", "category"))
            and math.isclose(got["distance_m"], expected["distance_m"], rel_tol=0.0, abs_tol=0.01))
        if equal:
            matched += 1
        else:
            mismatches.append({"index": index, "rust": got, "python": expected})
    python_seconds = time.perf_counter() - start
    if hashes != [digest(p) for p in paths]:
        raise RuntimeError("source file changed during audit")
    return {"scope": "local ADM1/ADM2 + local records, no download, includes geometry load",
            "sha256": dict(zip(("adm1", "adm2", "records"), hashes)),
            "rows": len(rows), "districts": len(districts), "matched": matched,
            "missing_or_invalid_coordinates": missing, "mismatch_count": len(mismatches),
            "mismatches": mismatches, "python_seconds": python_seconds,
            "rust_seconds": rust_seconds, "distance_tolerance_m": 0.01}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("binary", type=pathlib.Path)
    parser.add_argument("--boundaries", required=True, type=pathlib.Path)
    parser.add_argument("--records", required=True, type=pathlib.Path)
    parser.add_argument("--site-names", type=pathlib.Path)
    parser.add_argument("--report", required=True, type=pathlib.Path)
    args = parser.parse_args()
    if args.report.exists():
        parser.error("choose a new report path")
    site = json.loads(args.site_names.read_text(encoding="utf-8-sig")) if args.site_names else {}
    result = compare(args.binary, args.boundaries, args.records, site)
    with args.report.open("x", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(json.dumps({k:v for k,v in result.items() if k != "mismatches"}, ensure_ascii=False))
    return int(result["mismatch_count"] != 0)

if __name__ == "__main__":
    sys.exit(main())
