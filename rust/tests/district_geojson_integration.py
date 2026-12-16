"""Synthetic ADM1/ADM2 GeoJSON audit against Shapely; never modifies sources."""
import json
import pathlib
import subprocess
import sys
import tempfile
import math
from shapely.geometry import Point,shape
from shapely.ops import transform

ROOT=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
import ilce_ata
binary=pathlib.Path(sys.argv[1]).resolve()
def box(x,y,w,h):
    return [[x,y],[x+w,y],[x+w,y+h],[x,y+h],[x,y]]
def feature(name,coords,kind="Polygon"):
    return {"type":"Feature","properties":{"shapeName":name},"geometry":{"type":kind,"coordinates":coords}}
def collection(features):
    return {"type":"FeatureCollection","features":features}
p1=feature("İl A",[box(37,37,0.1,0.1)])
p2=feature("İl B",[box(37.1,37,0.1,0.1)])
d1=feature("İl A Merkez",[box(37,37,0.1,0.1),box(37.04,37.04,0.02,0.02)])
d2=feature("İl B Merkez",[[box(37.1,37,0.05,0.1)],[box(37.15,37,0.05,0.1)]],"MultiPolygon")
rows=[{"Yer":"A","Enlem":37.01,"Boylam":37.01,"İl":"İl A","İlçe":"Merkez"},{"Yer":"B","Enlem":37.01,"Boylam":37.19,"İl":"İl A","İlçe":"Merkez"},
      {"Yer":"Hole","Enlem":37.05,"Boylam":37.05},{"Yer":"Outside","Enlem":36.999,"Boylam":37.01},
      {"Yer":"Far","Enlem":36.9,"Boylam":37.01},{"Yer":"Missing","Enlem":None}]
with tempfile.TemporaryDirectory() as tmp:
    p=pathlib.Path(tmp)
    paths=[p/"ADM1.geojson",p/"ADM2.geojson",p/"places.json"]
    for path,value in zip(paths,[collection([p1,p2]),collection([d1,d2]),rows]):
        path.write_text(json.dumps(value,ensure_ascii=False),encoding="utf-8-sig")
    req=dict(zip(["adm1","adm2","records"],map(str,paths)))
    req["site_names"]={"İl A":["Merkez"],"İl B":["Merkez"]}
    before=[path.read_bytes() for path in paths]
    result=json.loads(subprocess.check_output([str(binary),"district-audit"],input=json.dumps(req),encoding="utf-8"))
    assert result["provinces"]==2 and result["districts"]==2
    geometries=[transform(ilce_ata._xy,shape(f["geometry"])) for f in [d1,d2]]
    for row,out in zip(rows,result["rows"]):
        if row["Enlem"] is None:
            assert out["assignment"] is None
            continue
        distances=[g.distance(Point(*ilce_ata._xy(row["Boylam"],row["Enlem"]))) for g in geometries]
        index=min(range(2),key=distances.__getitem__)
        m=distances[index]
        assignment=out["assignment"]
        assert math.isclose(assignment["distance_m"],m,abs_tol=1e-6),assignment
        assert assignment["province"]==["İl A","İl B"][index] and assignment["district"]=="Merkez"
        assert assignment["category"]==("ic" if m==0 else "yakin" if m<=250 else "orta" if m<=1000 else "uzak")
    assert sum(result["counts"].values())==len(rows)
    assert [r["comparison"] for r in result["rows"]]==["match","province_mismatch","outside_boundary_review","outside_boundary_review","outside_boundary_review","missing_coordinates"]
    assert sum(result["comparison_counts"].values())==len(rows)
    # Separate source-label cases; do not modify the original fixture inputs.
    guide=p/"guide.json"
    guide.write_text(json.dumps({"il":"İl A","I":[
        {"n":"wrong district","e":37.01,"b":37.01,"c":"Yanlış"},
        {"n":"alias","e":37.01,"b":37.01,"c":"İl A Merkez"},
        {"n":"missing district","e":37.01,"b":37.01,"c":"Bilinmiyor"}
    ]},ensure_ascii=False),encoding="utf-8")
    other=json.loads(subprocess.check_output([str(binary),"district-audit"],input=json.dumps({**req,"records":str(guide)}),encoding="utf-8"))
    assert [r["comparison"] for r in other["rows"]]==["district_mismatch","match","province_match_district_unknown"]
    assert other["rows"][0]["source_province"]=="İl A"
    assert other["rows"][0]["source_district"]=="Yanlış"
    # Keep prior assignments unchanged, but mark exact shared boundaries and
    # distance-threshold rounding as review, not confirmed mismatch or match.
    edge=p/"edge.json"
    edge.write_text(json.dumps([
        {"Yer":"shared","İl":"İl B","İlçe":"Merkez","Enlem":37.01,"Boylam":37.1},
        {"Yer":"threshold","İl":"İl A","İlçe":"Merkez","Enlem":37-250/110574,"Boylam":37.01},
        {"Yer":"inside","İl":"İl A","İlçe":"Merkez","Enlem":37.01,"Boylam":37.01}
    ],ensure_ascii=False),encoding="utf-8")
    reviewed=json.loads(subprocess.check_output([str(binary),"district-audit"],input=json.dumps({**req,"records":str(edge)}),encoding="utf-8"))
    assert [r["comparison"] for r in reviewed["rows"]]==["boundary_uncertain_review","boundary_uncertain_review","match"]
    assert [r["review_reason"] for r in reviewed["rows"]]==["within_1cm_of_boundary","within_1cm_of_distance_threshold",None]
    # The review exposes every near-tied district without changing the
    # strict legacy comparison. Ordinary interior points need no candidates.
    candidates=reviewed["rows"][0]["boundary_candidates"]
    assert {(c["province"],c["district"]) for c in candidates}=={("İl A","Merkez"),("İl B","Merkez")}
    assert all(c["distance_m"]<=0.01 for c in candidates)
    assert reviewed["rows"][1]["boundary_candidates"][0]["province"]=="İl A"
    assert reviewed["rows"][2]["boundary_candidates"]==[]
    assert reviewed["rows"][0]["latitude"]==37.01 and reviewed["rows"][0]["longitude"]==37.1
    assert result["rows"][-1]["latitude"] is None and result["rows"][-1]["longitude"] is None
    assert reviewed["rows"][0]["assignment"]["distance_m"]==0
    assert math.isclose(reviewed["rows"][1]["assignment"]["distance_m"],250,abs_tol=1e-6)
    assert before==[path.read_bytes() for path in paths]
    exported=p/"rust-report.json"
    command=[str(binary),"district-report"]
    payload=json.dumps({"request":req,"output":str(exported)})
    summary=json.loads(subprocess.check_output(command,input=payload,encoding="utf-8"))
    assert summary["records"]==len(rows) and summary["counts"]==result["counts"] and summary["comparison_counts"]==result["comparison_counts"]
    assert json.loads(exported.read_text(encoding="utf-8"))==result
    saved=exported.read_bytes()
    assert subprocess.run(command,input=payload,encoding="utf-8",capture_output=True).returncode!=0
    assert exported.read_bytes()==saved
    # Report cannot replace the source.
    assert subprocess.run(command,input=json.dumps({"request":req,"output":str(paths[2])}),encoding="utf-8",capture_output=True).returncode!=0
    # Human-readable offline report, independent of the strict parity decision.
    review_path=p/"review.html"
    edge_data=json.loads(edge.read_text(encoding="utf-8"))
    edge_data[0]["Yer"]='<script>alert("x")</script>'
    edge.write_text(json.dumps(edge_data,ensure_ascii=False),encoding="utf-8")
    edge_before=edge.read_bytes()
    review_command=[str(binary),"district-review"]
    review_payload=json.dumps({"request":{**req,"records":str(edge)},"output":str(review_path)})
    review_summary=json.loads(subprocess.check_output(review_command,input=review_payload,encoding="utf-8"))
    html=review_path.read_text(encoding="utf-8")
    assert review_summary["comparison_counts"]==reviewed["comparison_counts"]
    assert "Sınır / mesafe eşiği belirsiz (2)" in html
    assert "İl A / Merkez" in html and "İl B / Merkez" in html
    assert "37.0100000, 37.1000000" in html
    assert "&lt;script&gt;" in html and "<script>" not in html
    assert "default-src 'none'" in html
    assert subprocess.run(review_command,input=review_payload,encoding="utf-8",capture_output=True).returncode!=0
    assert review_path.read_text(encoding="utf-8")==html and edge.read_bytes()==edge_before
    assert before==[path.read_bytes() for path in paths]
    # Exercise the same local comparison utility owners can run on their own data.
    # Legacy reader opens UTF-8, not BOM; use separate clean local copies.
    clean=p/"clean"
    clean.mkdir()
    for source in paths[:2]:
        (clean/source.name).write_text(source.read_text(encoding="utf-8-sig"),encoding="utf-8")
    site=p/"site.json"
    site.write_text(json.dumps(req["site_names"]),encoding="utf-8")
    report=p/"comparison.json"
    cmd=[sys.executable,str(ROOT/"rust/tests/district_compare_local.py"),str(binary),"--boundaries",str(clean),"--records",str(paths[2]),"--site-names",str(site),"--report",str(report)]
    subprocess.check_call(cmd)
    compared=json.loads(report.read_text(encoding="utf-8"))
    assert compared["matched"]==len(rows) and compared["mismatch_count"]==0
    compatibility=p/"compatibility.json"
    compat_cmd=cmd[:-1]+[str(compatibility),"--compatibility"]
    subprocess.check_call(compat_cmd)
    report_data=json.loads(compatibility.read_text(encoding="utf-8"))
    assert report_data["compatibility"]["decisions"]=={"rust_match":len(rows)}
    assert len(report_data["compatibility"]["rows"])==len(rows)
    assert all(x["selected"]==x["rust"] for x in report_data["compatibility"]["rows"])
    assert len(report_data["binary_sha256"])==64
    wrapped=p/"wrapped-compat.json"
    wrapped_req={"python":sys.executable,"source":str(ROOT),"binary":str(binary),"boundaries":str(clean),"records":str(paths[2]),"site_names":str(site),"output":str(wrapped)}
    wrapped_cmd=[str(binary),"district-compat"]
    summary=json.loads(subprocess.check_output(wrapped_cmd,input=json.dumps(wrapped_req),encoding="utf-8"))
    assert summary["records"]==len(rows) and summary["strict_mismatches"]==0 and summary["rust_match"]==len(rows) and summary["unresolved"]==0
    saved=wrapped.read_bytes()
    assert subprocess.run(wrapped_cmd,input=json.dumps(wrapped_req),encoding="utf-8",capture_output=True).returncode!=0
    assert wrapped.read_bytes()==saved
    assert json.loads(saved)["compatibility"]["decisions"]=={"rust_match":len(rows)}
    import hashlib
    evidence=json.loads(saved)
    assert evidence["oracle_source_sha256"]=={
        "compare_script":hashlib.sha256((ROOT/"rust/tests/district_compare_local.py").read_bytes()).hexdigest(),
        "ilce_ata":hashlib.sha256((ROOT/"ilce_ata.py").read_bytes()).hexdigest(),
    }
    assert evidence["site_names_file_sha256"]==hashlib.sha256(site.read_bytes()).hexdigest()
    mixed=p/"coordinate-types.json"
    mixed.write_text(json.dumps([{"Enlem":" 37.01 ","Boylam":"37.01"},{"Enlem":True,"Boylam":37.01},{"Enlem":"3_7","Boylam":37.01},{"Enlem":"3.701e1","Boylam":37.01}]),encoding="utf-8")
    typed_report=p/"coordinate-types-report.json"
    typed={**wrapped_req,"records":str(mixed),"output":str(typed_report)}
    typed_summary=json.loads(subprocess.check_output(wrapped_cmd,input=json.dumps(typed),encoding="utf-8"))
    assert typed_summary["strict_mismatches"]==0 and typed_summary["records"]==4
    typed_rows=json.loads(typed_report.read_text(encoding="utf-8"))["compatibility"]["rows"]
    assert [r["selected"] is not None for r in typed_rows]==[True,False,False,True]
    if sys.platform.startswith("linux"):
        # Explicit symlink-venv regression: the system interpreter might have
        # Shapely too, so check the actual prefix in a temporary oracle copy.
        import venv
        import shutil
        environment=p/"symlink-venv"
        venv.EnvBuilder(symlinks=True,with_pip=False,system_site_packages=True).create(environment)
        launcher=environment/"bin/python"
        assert launcher.is_symlink()
        oracle=p/"venv-oracle"
        (oracle/"rust/tests").mkdir(parents=True)
        shutil.copy2(ROOT/"ilce_ata.py",oracle/"ilce_ata.py")
        script=(ROOT/"rust/tests/district_compare_local.py").read_text(encoding="utf-8")
        script=script.replace("import sys\n","import sys\nassert pathlib.Path(sys.prefix).resolve()==pathlib.Path("+repr(str(environment))+").resolve(), 'venv launcher lost'\n",1)
        (oracle/"rust/tests/district_compare_local.py").write_text(script,encoding="utf-8")
        venv_output=p/"venv-report.json"
        request={**wrapped_req,"python":str(launcher),"source":str(oracle),"output":str(venv_output)}
        result=json.loads(subprocess.check_output(wrapped_cmd,input=json.dumps(request),encoding="utf-8"))
        assert result["records"]==len(rows) and result["strict_mismatches"]==0
    assert subprocess.run(compat_cmd,capture_output=True).returncode!=0
    # Explicit adversarial decisions: no unflagged or wrong-candidate override.
    sys.path.insert(0,str(ROOT/"rust/tests"))
    from district_compare_local import compatibility_decision
    oracle={"province":"A","district":"B","category":"ic","distance_m":0.0}
    rust={"province":"A","district":"C","category":"ic","distance_m":0.0}
    candidate={"province":"A","district":"B","distance_m":0.0}
    flagged={"review_reason":"within_1cm_of_boundary","boundary_candidates":[candidate]}
    assert compatibility_decision(rust,oracle,False,flagged)==(oracle,"legacy_boundary_resolution")
    assert compatibility_decision(rust,oracle,False,{"boundary_candidates":[candidate]})==(None,"unresolved")
    assert compatibility_decision(rust,oracle,False,{**flagged,"boundary_candidates":[{**candidate,"distance_m":0.02}]})==(None,"unresolved")
    assert compatibility_decision(rust,oracle,False,{**flagged,"review_reason":"unknown"})==(None,"unresolved")
    assert compatibility_decision(rust,None,False,flagged)==(None,"unresolved")
    assert subprocess.run(cmd,capture_output=True).returncode!=0
    assert before==[path.read_bytes() for path in paths]
    # Overlap case: the first district merely touches the point; the
    # second strictly contains it. Compare the actual legacy STRtree lookup.
    overlap=p/"overlap"
    overlap.mkdir()
    a=feature("Boundary",[box(37,37,0.05,0.1)])
    b=feature("Interior",[box(37.04,37,0.04,0.1)])
    (overlap/"ADM1.geojson").write_text(json.dumps(collection([p1])),encoding="utf-8")
    (overlap/"ADM2.geojson").write_text(json.dumps(collection([a,b])),encoding="utf-8")
    overlap_rows=overlap/"places.json"
    overlap_rows.write_text(json.dumps([{"Yer":"overlap","Enlem":37.02,"Boylam":37.05}]),encoding="utf-8")
    overlap_req={"adm1":str(overlap/"ADM1.geojson"),"adm2":str(overlap/"ADM2.geojson"),"records":str(overlap_rows)}
    overlap_result=json.loads(subprocess.check_output([str(binary),"district-audit"],input=json.dumps(overlap_req),encoding="utf-8"))
    assert overlap_result["rows"][0]["assignment"]["district"]=="Interior"
    overlap_report=overlap/"comparison.json"
    subprocess.check_call([sys.executable,str(ROOT/"rust/tests/district_compare_local.py"),str(binary),"--boundaries",str(overlap),"--records",str(overlap_rows),"--report",str(overlap_report)])
    assert json.loads(overlap_report.read_text(encoding="utf-8"))["mismatch_count"]==0
    paths[1].write_text('{"type":"FeatureCollection","features":[]}',encoding="utf-8")
    failed=subprocess.run([str(binary),"district-audit"],input=json.dumps(req),encoding="utf-8",capture_output=True)
    assert failed.returncode!=0
print("GeoJSON district association, holes, multipolygons, names and read-only audit passed")
