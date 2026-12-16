"""End-to-end offline export test including XLSX, with no source data writes."""
import csv
import json
import pathlib
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from openpyxl import load_workbook

ROOT=pathlib.Path(__file__).resolve().parents[2]
binary=pathlib.Path(sys.argv[1]).resolve()
request=json.loads((ROOT/"rust/examples/offline_request.json").read_text(encoding="utf-8"))
with tempfile.TemporaryDirectory() as d:
    out=pathlib.Path(d)/"bundle"
    request["output_dir"]=str(out)
    args=[str(binary),"bundle"]
    data=json.dumps(request,ensure_ascii=False)
    summary=json.loads(subprocess.check_output(args,input=data,encoding="utf-8"))
    assert summary["records"]==2
    assert set(p.name for p in out.iterdir())==set(summary["files"])
    rows=json.loads((out/"places.json").read_text(encoding="utf-8"))
    assert len(rows)==2
    with (out/"places.csv").open(encoding="utf-8-sig",newline="") as f:
        assert len(list(csv.DictReader(f)))==2
    with (out/"excluded.csv").open(encoding="utf-8-sig",newline="") as f:
        reader=csv.reader(f)
        assert next(reader)==["Yer","Puan","Yorum","Neden elendi"]
        assert list(reader)==[]
    ET.parse(out/"places.kml")
    guide=json.loads((out/"guide.json").read_text(encoding="utf-8"))
    html=(out/"guide.html").read_text(encoding="utf-8")
    assert json.JSONDecoder().raw_decode(html.split("const V=",1)[1])[0]==guide
    wb=load_workbook(out/"places.xlsx")
    ws=wb["Places"]
    assert ws.max_row==3 and ws.freeze_panes=="A2" and ws.auto_filter.ref=="A1:T3"
    assert ws["F2"].value==4.7 and ws["N2"].hyperlink.target.startswith("https://")
    wb.close()
    before=(out/"places.json").read_bytes()
    failure=subprocess.run(args,input=data,encoding="utf-8",capture_output=True)
    assert failure.returncode!=0 and (out/"places.json").read_bytes()==before
    # Completion marker must be fully parseable and list only installed files.
    assert json.loads((out/"summary.json").read_text(encoding="utf-8"))==summary

    # Read-only verifier accepts a moved directory, not a partial/forged manifest.
    import shutil
    def check(directory):
        return subprocess.run([str(binary),"bundle-check"],input=json.dumps(str(directory)),encoding="utf-8",capture_output=True)
    moved=pathlib.Path(d)/"relocated"
    shutil.copytree(out,moved)
    verified=check(moved)
    assert verified.returncode==0,verified.stderr
    assert json.loads(verified.stdout)["records"]==2
    marker=moved/"summary.json"
    original=marker.read_bytes()
    marker.unlink()
    assert check(moved).returncode!=0
    marker.write_bytes(original)
    manifest=json.loads(original)
    for files in [manifest["files"][:-1],manifest["files"]+["../foreign"],manifest["files"]+["places.json"]]:
        marker.write_text(json.dumps({**manifest,"files":files}),encoding="utf-8")
        assert check(moved).returncode!=0
    marker.write_bytes(original)
    places=moved/"places.json"
    saved=places.read_bytes()
    places.write_text("[]",encoding="utf-8")
    assert check(moved).returncode!=0
    places.write_bytes(saved)
    (moved/"places.xlsx").unlink()
    assert check(moved).returncode!=0
    assert marker.read_bytes()==original

print("Offline bundle / Excel / overwrite protection passed")
