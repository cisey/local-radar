"""Offline detail import contract. These safety semantics are new, not claimed Python parity."""
import copy
import json
import pathlib
import subprocess
import sys
import tempfile
binary=pathlib.Path(sys.argv[1]).resolve()
def link(i):
    return f"https://www.google.com/maps/place/Example{i}/data=!1s0x1:0x{i:x}"
def row(i,**extra):
    return {"Yer":f"Mekân {i}","Puan":4.7,"Yorum Sayısı":123,"Harita Linki":link(i),"Enlem":37.01,"Boylam":37.79,**extra}
def detail(i,date="16.12.2026",**extra):
    return {"link":link(i)+"?hl=tr","Detay Tarihi":date,**extra}
records=[row(1,Telefon="eski",Web="https://example.invalid",**{"Detay Tarihi":"15.12.2026"}),
         row(2,Telefon="eski",**{"Detay Tarihi":"16.12.2026"}),row(3),row(3),
         row(4,**{"Detay Tarihi":"17.12.2026"}),row(5),row(6),row(7),row(8)]
details=[detail(1,Telefon=" yeni ",Adres2="Adres: örnek"),detail(2,Telefon="çelişki"),
         detail(3,Telefon="belirsiz"),detail(4,Telefon="eski tarih"),detail(5,Web="javascript:alert(1)"),
         detail(6,Telefon=""),detail(7,Telefon="A"),detail(7,Telefon="B"),
         detail(8,date="invalid",Telefon="A"),detail(9,Telefon="yok")]
payload={"records":records,"details":details}
def call(op,payload):
    return json.loads(subprocess.check_output([str(binary),op],input=json.dumps(payload,ensure_ascii=False),encoding="utf-8"))
result=call("detail-merge",payload)
expected=copy.deepcopy(records)
expected[0].update({"Telefon":"yeni","Adres2":"Adres: örnek","Detay Tarihi":"16.12.2026","Detay Alan Tarihleri":{"Telefon":"16.12.2026","Adres2":"16.12.2026","Web":"15.12.2026"}})
assert result["records"]==expected
assert result["updated"]==1
assert [r["status"] for r in result["decisions"]]==["updated","same_date_conflict","ambiguous_record","older_detail","invalid_detail","empty_detail","duplicate_detail","duplicate_detail","invalid_date","unmatched"]
assert call("detail-merge",{"records":result["records"],"details":details})["updated"]==0
# Older than the row's latest date, but newer than this particular field.
split=row(10,Telefon="old phone",Web="https://new.example",**{"Detay Tarihi":"17.12.2026","Detay Alan Tarihleri":{"Telefon":"01.12.2026","Web":"17.12.2026"}})
fresh=call("detail-merge",{"records":[split],"details":[detail(10,Telefon="fresh phone")]})
assert fresh["updated"]==1
assert fresh["records"][0]["Detay Tarihi"]=="17.12.2026"
assert fresh["records"][0]["Detay Alan Tarihleri"]=={"Telefon":"16.12.2026","Web":"17.12.2026"}
assert fresh["records"][0]["Web"]=="https://new.example"
mixed=call("detail-merge",{"records":[split],"details":[detail(10,Telefon="fresh phone",Web="https://old.example")]})
assert mixed["updated"]==1 and mixed["records"]==fresh["records"]
assert mixed["decisions"][0]["status"]=="partially_updated"
assert mixed["decisions"][0]["rejected_fields"]=={"Web":"older_detail"}
same=copy.deepcopy(split)
same["Detay Alan Tarihleri"]["Web"]="16.12.2026"
mixed=call("detail-merge",{"records":[same],"details":[detail(10,Telefon="fresh phone",Web="https://conflict.example")]})
assert mixed["records"][0]["Telefon"]=="fresh phone" and mixed["records"][0]["Web"]=="https://new.example"
assert mixed["decisions"][0]["rejected_fields"]=={"Web":"same_date_conflict"}
assert call("detail-merge",{"records":fresh["records"],"details":[detail(10,Telefon="stale",date="15.12.2026")]})["decisions"][0]["status"]=="older_detail"
assert call("detail-merge",{"records":fresh["records"],"details":[detail(10,Telefon="different")]})["decisions"][0]["status"]=="same_date_conflict"
assert call("export-json",fresh["records"])[0]["Detay Alan Tarihleri"]==fresh["records"][0]["Detay Alan Tarihleri"]
with tempfile.TemporaryDirectory() as tmp:
    p=pathlib.Path(tmp)
    sources=[p/"places.json",p/"details.json"]
    for path,content in zip(sources,[records,details]):
        path.write_text(json.dumps(content,ensure_ascii=False),encoding="utf-8-sig")
    before=[f.read_bytes() for f in sources]
    dest=p/"report.json"
    request={"records":str(sources[0]),"details":str(sources[1]),"output":str(dest)}
    summary=call("detail-report",request)
    assert summary["updated"]==1 and summary["records"]==len(records)
    assert summary["counts"]["duplicate_detail"]==2 and summary["counts"]["updated"]==1
    assert sum(summary["counts"].values())==len(details)
    assert json.loads(dest.read_text(encoding="utf-8"))==result
    saved=dest.read_bytes()
    for target in [dest,sources[0],sources[1]]:
        rejected=subprocess.run([str(binary),"detail-report"],input=json.dumps({**request,"output":str(target)}),encoding="utf-8",capture_output=True)
        assert rejected.returncode!=0
    assert saved==dest.read_bytes() and before==[f.read_bytes() for f in sources]
print("Offline detail import: exact-link matching, conflict/stale/duplicate rejection, no-clobber and idempotency passed")
