"""Import old raw/resume data and manual records without writing to source files."""
import json
import pathlib
import subprocess
import sys
import tempfile
import copy

ROOT=pathlib.Path(__file__).resolve().parents[2]
binary=pathlib.Path(sys.argv[1]).resolve()
sample=json.loads((ROOT/"rust/examples/offline_request.json").read_text(encoding="utf-8"))
with tempfile.TemporaryDirectory() as d:
    folder=pathlib.Path(d)
    raw=folder/"raw_test.json"
    manual=folder/"manual_places.json"
    cards=sample["request"]["cards"]
    manual_rows=[{"ad":"Çay & Kahve","ilce":"Nizip","puan":4.5,"yorum":40,"tur":"Kafe"},
                 {"ad":cards[0]["ad"],"ilce":"Nizip","puan":5,"yorum":1000},
                 {"ad":"Başka İlçe","ilce":"Konak","puan":5,"yorum":100}]
    manual.write_text(json.dumps(manual_rows,ensure_ascii=False),encoding="utf-8")
    sample["request"].pop("cards")
    for i,content in enumerate([cards,{"tum":{str(i):c for i,c in enumerate(cards)}}]):
        raw.write_text(json.dumps(content,ensure_ascii=False),encoding="utf-8")
        before=raw.read_bytes(),manual.read_bytes()
        req=copy.deepcopy(sample)
        req["output_dir"]=str(folder/f"output-{i}")
        payload={"raw_path":str(raw),"manual_path":str(manual),"bundle":req}
        path=folder/"request.json"
        path.write_text(json.dumps(payload,ensure_ascii=False),encoding="utf-8-sig")
        summary=json.loads(subprocess.check_output([str(binary),"import-bundle","--file",str(path)],encoding="utf-8"))
        assert summary["records"]==3,summary
        rows=json.loads((pathlib.Path(req["output_dir"])/"places.json").read_text(encoding="utf-8"))
        row=next(r for r in rows if r["Yer"]=="Çay & Kahve")
        assert row["Harita Linki"].endswith("%C3%87ay+%26+Kahve+Nizip")
        assert row["Yorum Sayısı"]==40
        assert before==(raw.read_bytes(),manual.read_bytes())
    raw.write_text('{"bad":true}',encoding="utf-8")
    req["output_dir"]=str(folder/"malformed")
    payload["bundle"]=req
    failure=subprocess.run([str(binary),"import-bundle"],input=json.dumps(payload),encoding="utf-8",capture_output=True)
    assert failure.returncode!=0 and not pathlib.Path(req["output_dir"]).exists()
print("Legacy raw/resume and manual import checks passed")
