"""Pinned public geoBoundaries audit; synthetic points on actual boundaries, no venue data.
Fail on a mismatch, retaining detailed evidence. No download here.
"""
import hashlib
import json
import pathlib
import sys
import subprocess

ROOT=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from district_compare_local import compare
import ilce_ata

EXPECTED={
    "ADM1.geojson":("01697a1722cf62db3b5f4e78ae73e7972edae52d2254ccfffa9163fc6cdbc918",10128401),
    "ADM2.geojson":("8e7594ab12d916e3b93f920475a300c364dfb94a0e40bfa6d55f43aff0c7fd97",16115778),
}
binary=pathlib.Path(sys.argv[1]).resolve()
boundaries=pathlib.Path(sys.argv[2]).resolve()
out=pathlib.Path(sys.argv[3]).resolve()
out.mkdir(parents=True,exist_ok=True)
for name,(digest,size) in EXPECTED.items():
    p=boundaries/name
    assert p.stat().st_size==size,(name,"size mismatch")
    with p.open("rb") as f:
        assert hashlib.file_digest(f,"sha256").hexdigest()==digest,(name,"hash mismatch")
old=ilce_ata.SINIR_KLASORU
try:
    ilce_ata.SINIR_KLASORU=str(boundaries)
    districts,_=ilce_ata.sinirlari_yukle()
finally:
    ilce_ata.SINIR_KLASORU=old
assert len(districts)>900,("unexpected district count",len(districts))
# One strictly interior representative point from every district, generated
# independently by legacy GEOS. Include all districts rather than favorable samples.
import math
sx=111320.0*math.cos(math.radians(39))
sy=110574.0
rows=[]
for i,(province,name,g) in enumerate(districts):
    p=g.representative_point()
    rows.append({"Yer":f"ADM2-{i}","İl":province,"İlçe":name,"Enlem":p.y/sy,"Boylam":p.x/sx})
# Deterministic extra sample outside Turkey; tests nearest, not containment.
for i,(lat,lon) in enumerate([(35.5,35.5),(42.5,32.0),(36.0,28.0),(41.0,44.0),(37.0,25.0)]):
    rows.append({"Yer":f"external-{i}","Enlem":lat,"Boylam":lon})
records=out/"generated-points.json"
records.write_text(json.dumps(rows,ensure_ascii=False),encoding="utf-8")
report=compare(binary,boundaries,records,{})
report["source"]="geoBoundaries gbOpen TUR ADM1/ADM2; commit 9469f09592ced973a3448cf66b6100b741b64c0d"
report["source_license"]="CC BY 4.0 (geoBoundaries attribution)"
report["generated_interior_points"]=len(districts)
report["external_points"]=5
report["legacy_province_count"]=len({p for p,_,_ in districts})
(out/"comparison.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({k:v for k,v in report.items() if k!="mismatches"},ensure_ascii=False))
# Keep the original test and report. Challenge the nearest/containment logic
# separately using a deterministic edge on each district's largest polygon.
# Exact shared-boundary ties may legitimately choose different districts.
# They are still reported as strict mismatches, not silently passed.
edge_rows=[]
for i,(province,name,g) in enumerate(districts):
    polygon=max(g.geoms,key=lambda p:p.area) if g.geom_type=="MultiPolygon" else g
    coords=list(polygon.exterior.coords)
    a,b=max(zip(coords,coords[1:]),key=lambda pair:math.hypot(pair[1][0]-pair[0][0],pair[1][1]-pair[0][1]))
    dx,dy=b[0]-a[0],b[1]-a[1]
    length=math.hypot(dx,dy)
    assert length>0,("degenerate district edge",i)
    x,y=(a[0]+b[0])/2,(a[1]+b[1])/2
    # Projected distances are meters in the original legacy projection.
    # Do not claim an offset is inside the source district: the oracle decides.
    for offset in (0,-0.5,0.5,-25,25,-250,250):
        edge_rows.append({"Yer":f"edge-{i}:{offset}","İl":province,"İlçe":name,
            "Enlem":(y+offset*dx/length)/sy,"Boylam":(x-offset*dy/length)/sx})
assert len(edge_rows)==7*len(districts)
edge_path=out/"generated-edge-points.json"
edge_path.write_text(json.dumps(edge_rows,ensure_ascii=False),encoding="utf-8")
edge_report=compare(binary,boundaries,edge_path,{},compatibility=True)
compat=edge_report.pop('compatibility')
(out/'edge-compatibility.json').write_text(json.dumps(compat,ensure_ascii=False,indent=2),encoding='utf-8')
assert len(compat['rows'])==len(edge_rows)
assert compat['decisions'].get('unresolved',0)==0, compat['decisions']
assert compat['decisions'].get('legacy_boundary_resolution',0)==edge_report['mismatch_count']
assert compat['decisions'].get('rust_match',0)==edge_report['matched']
for row in compat['rows']:
    selected, expected=row['selected'],row['python']
    assert selected is not None and expected is not None
    assert all(selected[k]==expected[k] for k in ('province','district','category'))
    assert math.isclose(selected['distance_m'],expected['distance_m'],rel_tol=0,abs_tol=0.01)
print(json.dumps({'compatibility_decisions':compat['decisions'],'geos_version':compat['geos_version']}))
edge_report["source"]=report["source"]
edge_report["scope"]="strict legacy comparison at district edges and offsets, including shared-boundary ties"
edge_report["offsets_m"]=[0,-0.5,0.5,-25,25,-250,250]
edge_report["mismatch_by_offset"]={str(offset):0 for offset in edge_report["offsets_m"]}
for mismatch in edge_report["mismatches"]:
    row=edge_rows[mismatch["index"]]
    offset=row["Yer"].split(":")[-1]
    edge_report["mismatch_by_offset"][offset]+=1
    mismatch["point"]=row
(out/"edge-comparison.json").write_text(json.dumps(edge_report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({k:v for k,v in edge_report.items() if k!="mismatches"},ensure_ascii=False))
# Additional review evidence; strict parity exit condition remains unchanged.
audit=json.loads(subprocess.check_output([str(binary),"district-audit"],
    input=json.dumps({"adm1":str(boundaries/"ADM1.geojson"),"adm2":str(boundaries/"ADM2.geojson"),"records":str(edge_path)}),
    encoding="utf-8",timeout=1800))
unflagged=[]
oracle_candidate_missing=[]
for m in edge_report["mismatches"]:
    row=audit["rows"][m["index"]]
    if row["comparison"]!="boundary_uncertain_review":
        unflagged.append(m)
    expected=m["python"]
    candidates=row["boundary_candidates"]
    if expected is None or not any(
        c["province"]==expected["province"] and c["district"]==expected["district"]
        and math.isclose(c["distance_m"],expected["distance_m"],rel_tol=0.0,abs_tol=0.01)
        for c in candidates
    ):
        oracle_candidate_missing.append({"mismatch":m,"candidates":candidates})
review={"strict_mismatch_count":edge_report["mismatch_count"],"flagged_mismatches":edge_report["mismatch_count"]-len(unflagged),
        "unflagged_mismatches":unflagged,"all_review_count":audit["comparison_counts"].get("boundary_uncertain_review",0),
        "oracle_candidate_found":edge_report["mismatch_count"]-len(oracle_candidate_missing),
        "oracle_candidate_missing_count":len(oracle_candidate_missing),
        "oracle_candidate_missing":oracle_candidate_missing}
(out/"edge-review.json").write_text(json.dumps(review,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({k:v for k,v in review.items() if k!="oracle_candidate_missing"},ensure_ascii=False))
# Render the same real-boundary sample as a separate human-readable artifact.
html_path=out/"edge-review.html"
summary=json.loads(subprocess.check_output([str(binary),"district-review"],
    input=json.dumps({"request":{"adm1":str(boundaries/"ADM1.geojson"),"adm2":str(boundaries/"ADM2.geojson"),"records":str(edge_path)},"output":str(html_path)}),
    encoding="utf-8",timeout=1800))
assert summary["records"]==len(edge_rows)
assert summary["comparison_counts"]==audit["comparison_counts"]
assert html_path.is_file() and html_path.stat().st_size>0
print(json.dumps({"html_review_records":summary["records"],"html_review_boundary_count":review["all_review_count"]}))
# Exercise the exact desktop/CLI subprocess wrapper with a real nonzero
# strict result. A successful wrapper publishes evidence, not parity approval.
wrapped=out/"edge-compatibility-wrapped.json"
wrapped_req={"python":sys.executable,"source":str(ROOT),"binary":str(binary.resolve()),"boundaries":str(boundaries.resolve()),"records":str(edge_path.resolve()),"output":str(wrapped.resolve())}
wrapped_summary=json.loads(subprocess.check_output([str(binary),"district-compat"],input=json.dumps(wrapped_req),encoding="utf-8",timeout=1800))
assert wrapped_summary["records"]==len(edge_rows)
assert wrapped_summary["strict_mismatches"]==edge_report["mismatch_count"]
assert wrapped_summary["legacy_boundary_resolution"]==compat["decisions"].get("legacy_boundary_resolution",0)
assert wrapped_summary["rust_match"]==compat["decisions"].get("rust_match",0)
assert wrapped_summary["unresolved"]==0
wrapped_report=json.loads(wrapped.read_text(encoding="utf-8"))
assert wrapped_report["compatibility"]["rows"]==compat["rows"]
assert wrapped_report["sha256"]==edge_report["sha256"]
assert wrapped_report["binary_sha256"]==edge_report["binary_sha256"]
print(json.dumps({"wrapped_compatibility_summary":wrapped_summary},ensure_ascii=False))
# Never reinterpret a strict legacy mismatch as a successful parity test.
sys.exit(int(report["mismatch_count"]!=0 or edge_report["mismatch_count"]!=0 or bool(unflagged) or bool(oracle_candidate_missing)))
