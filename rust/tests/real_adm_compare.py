"""Pinned public geoBoundaries audit; synthetic points on actual boundaries, no venue data.
Fail on a mismatch, retaining detailed evidence. No download here.
"""
import hashlib
import json
import pathlib
import sys
from collections import Counter
from shapely.geometry import shape
from shapely.ops import transform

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
sys.exit(int(report["mismatch_count"]!=0))
