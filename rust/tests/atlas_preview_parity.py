"""Synthetic local schema-v2 update parity with pinned Lezzet Atlası source.
No production data loaded, written, or published.
"""
import datetime
import json
import pathlib
import subprocess
import sys
import tempfile
import copy
binary=pathlib.Path(sys.argv[1]).resolve()
reference=pathlib.Path(sys.argv[2]).resolve()
sys.path.insert(0,str(reference))
import veri_cikar as legacy
today=datetime.date.today().strftime("%d.%m.%Y")
def place(n,pid,review,district="",lat=37.01,lon=37.79):
    return {"n":n,"p":"4,5","y":review,"u":0,"s":4.4,"t":"Kafe","a":"","f":"","m":"Bilinmiyor","c":district,
            "l":"https://example.invalid/!1s"+pid+"!4m","e":lat,"b":lon,"w":0,"A":"Yemek","S":"Kafe & Kahve"}
def update(filename,items,district=None):
    return {"dosya":filename,"ilce":district,"tarih":today,"V":{"O":{"Yemek":["Kafe & Kahve"]},"I":items}}
a=place("A","a",100)
b=place("B","b",50)
c=place("C","c",80)
a_new=place("A","a",200,"Nizip")
a_new["m"]="Fatih Mahallesi"
req={"province":"Gaziantep","slug":"Gaziantep","today":today}
with tempfile.TemporaryDirectory() as tmp:
    prior=None
    for whole,districts in [
        (update("Gaziantep-Tum-Ilceler.html",[a,b]),[update("Nizip.html",[a_new,c],"Nizip")]),
        (None,[update("Nizip.html",[a_new],"Nizip"),update("Karkamis.html",[b],"Karkamış")]),
        (update("Gaziantep-Tum-Ilceler.html",[a,b,c]),[]),
        (None,[update("Nizip.html",[a_new,c],"Nizip")]),
    ]:
        expected_path=legacy.il_json_guncelle("Gaziantep",il_adi="Gaziantep",tum_guncelleme=copy.deepcopy(whole),
            ilce_guncellemeleri=copy.deepcopy(districts),il_klasoru=tmp,indeks_guncelle=False)
        expected=json.loads(pathlib.Path(expected_path).read_text(encoding="utf-8"))
        actual=json.loads(subprocess.check_output([str(binary),"atlas-preview"],input=json.dumps({**req,"existing":prior,"whole":whole,"districts":districts},ensure_ascii=False),encoding="utf-8"))
        assert actual==expected,(actual,expected)
        prior=expected
    other=copy.deepcopy(prior)
    other["slug"]="Sakarya"
    other["il"]="Sakarya"
    other["rehberler"]={}
    legacy.DATA_ILCE_LISTESI=str(pathlib.Path(tmp)/"index"/"ilce_listesi.json")
    (pathlib.Path(tmp)/"Sakarya.json").write_text(json.dumps(other),encoding="utf-8")
    _,_,summary=legacy.indeks_jsonlardan_uret(il_klasoru=tmp,indeks_guncelle=False)
    expected_index=json.loads(pathlib.Path(legacy.DATA_ILCE_LISTESI).read_text(encoding="utf-8"))
    actual_index=json.loads(subprocess.check_output([str(binary),"atlas-index-preview"],input=json.dumps({"provinces":[other,prior]},ensure_ascii=False),encoding="utf-8"))
    assert actual_index=={"ilce_listesi":expected_index,"rehberler":list(summary),"ozet":summary},actual_index
    failure=subprocess.run([str(binary),"atlas-index-preview"],input=json.dumps({"provinces":[prior,prior]}),encoding="utf-8",capture_output=True)
    assert failure.returncode!=0
    wrong={**req,"existing":{**prior,"schema_version":1}}
    failure=subprocess.run([str(binary),"atlas-preview"],input=json.dumps(wrong),encoding="utf-8",capture_output=True)
    assert failure.returncode!=0

# Safety behavior intentionally differs from permissive legacy merges.
def preview(whole,districts):
    return json.loads(subprocess.check_output([str(binary),"atlas-preview"],input=json.dumps({**req,"whole":whole,"districts":districts}),encoding="utf-8"))
good=place("A","a",20)
bad={**good,"p":"9,8","y":99999,"e":91.0,"b":181.0}
other={**place("B","b",10),"e":37.2,"b":None}
partial={**other,"e":None,"b":37.8}
result=preview(update("Gaziantep-Tum-Ilceler.html",[good,other]),[update("Nizip.html",[bad,partial],"Nizip")])
assert result["I"][0]["p"]=="4,5" and result["I"][0]["y"]==20
assert result["I"][1]["e"] is None and result["I"][1]["b"] is None
assert result["rehberler"]["Gaziantep-Tum-Ilceler.html"]["koord_sayisi"]==1

# LR-30: duplicate identities within a source are ambiguous and must fail
# before the index can depend on input order. Across sources still merges.
def reject_duplicate(**payload):
    result=subprocess.run([str(binary),"atlas-preview"],input=json.dumps({**req,**payload},ensure_ascii=False),encoding="utf-8",capture_output=True)
    assert result.returncode!=0 and "duplicate Atlas ID" in result.stderr,result
    assert not result.stdout.strip()
for items in [[good,bad],[bad,good]]:
    reject_duplicate(whole=update("Gaziantep-Tum-Ilceler.html",items),districts=[update("Nizip.html",[bad],"Nizip")])
    reject_duplicate(whole=update("Gaziantep-Tum-Ilceler.html",[good]),districts=[update("Nizip.html",items,"Nizip")])
# Both explicit normalized IDs and link-derived IDs use the same key.
reject_duplicate(whole=update("Gaziantep-Tum-Ilceler.html",[good,{**bad,"id":"a"}]),districts=[])
existing=preview(update("Gaziantep-Tum-Ilceler.html",[good]),[update("Nizip.html",[good],"Nizip")])
for key in ["I","ek"]:
    malformed=copy.deepcopy(existing)
    malformed[key]=[good,bad]
    reject_duplicate(existing=malformed)
malformed=copy.deepcopy(existing)
malformed["rehberler"]["Nizip.html"]["ids"]=["a","a"]
reject_duplicate(existing=malformed)

print("Four incremental schema-v2 previews and index match pinned Python reference")
