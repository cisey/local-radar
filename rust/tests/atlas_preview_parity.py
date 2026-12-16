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
    wrong={**req,"existing":{**prior,"schema_version":1}}
    failure=subprocess.run([str(binary),"atlas-preview"],input=json.dumps(wrong),encoding="utf-8",capture_output=True)
    assert failure.returncode!=0
print("Four incremental schema-v2 previews match pinned Python reference")
