"""Offline pool, existing guide schema and synthetic district geometry checks."""
import datetime
import json
import math
import pathlib
import subprocess
import sys
import tempfile
import os
import re

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[2]))
import ilce_ata
from local_radar import render, storage, config
from shapely.geometry import Point, Polygon

binary=pathlib.Path(sys.argv[1]).resolve()
count=0
def call(op,value):
    global count
    count+=1
    return json.loads(subprocess.check_output([str(binary),op],input=json.dumps(value,ensure_ascii=False),encoding="utf-8"))

for p,d in [("İstanbul","Prince Islands"),("Çanakkale","Imbros"),("Kilis","Kilis (Merkez)"),("Kütahya","Gedizmerkez"),("Kırıkkale","Karakeceli"),("İzmir","Konak District")]:
    assert call("district-key",[p,d])==ilce_ata.ilce_anahtar(p,d)
outer=[(37,37),(37,37.1),(37.1,37.1),(37.1,37),(37,37)]
hole=[(37.04,37.04),(37.04,37.06),(37.06,37.06),(37.06,37.04),(37.04,37.04)]
districts=[{"province":"Test İl","district":"Test İlçe","polygons":[{"outer":outer,"holes":[hole]}]}]
shape=Polygon([ilce_ata._xy(lon,lat) for lat,lon in outer],[[ilce_ata._xy(lon,lat) for lat,lon in hole]])
for lat,lon in [(37.01,37.01),(37.05,37.05),(37.0,37.05),(36.999,37.05),(36.995,37.05),(36.98,37.05)]:
    actual=call("district-assign",[[lat,lon],districts])
    distance=shape.distance(Point(*ilce_ata._xy(lon,lat)))
    cat="ic" if distance==0 else "yakin" if distance<=250 else "orta" if distance<=1000 else "uzak"
    assert actual["category"]==cat and math.isclose(actual["distance_m"],distance,abs_tol=1e-6),(actual,distance)
today=datetime.date.today().strftime("%d.%m.%Y")
pool={"A":{"Harita Linki":"A","İlçe":"Eski","Grup":"Kafe","İlk Görülme":"01.01.2026"},"B":{"Harita Linki":"B","İlçe":"Nizip","Grup":"Kafe","Son Görülme":"01.01.2000"}}
rows=[{"Harita Linki":"A","İlçe":"Nizip","Grup":"Kafe"},{"Harita Linki":"C","İlçe":"Nizip","Grup":"Kafe"}]
with tempfile.TemporaryDirectory() as d:
    orig=config.HAVUZ
    config.HAVUZ=str(pathlib.Path(d)/"pool.json")
    try:
        pathlib.Path(config.HAVUZ).write_text(json.dumps(pool),encoding="utf-8")
        p,n,u,m=storage.havuz_birlestir([dict(r) for r in rows],{"ilce":"Nizip"},True)
        assert call("pool-merge",{"pool":pool,"records":rows,"district":"Nizip","today":today,"full_scan":True})=={"pool":p,"new":n,"updated":u,"missing":m}
    finally:
        config.HAVUZ=orig

records=[
    {"Yer":"Şampiyon Kokoreç </script>","Bölüm":"Kebap & Et","Grup":"Kebap","Tür":"Kokoreççi","Puan":4.6,"Yorum Sayısı":95,"Güvenilir Skor":4.45,"İlçe":"Nizip","Harita Linki":"!1s0x1:0x2","Enlem":37.01,"Boylam":37.79,"İlk Görülme":today},
    {"Yer":"Balık Evi","Bölüm":"Restoran","Grup":"Restoran","Tür":"Balık restoranı","Puan":4.5,"Yorum Sayısı":40,"Güvenilir Skor":4.4,"Harita Linki":"!1s0x1:0x3"},
    {"Yer":"Kasap","Bölüm":"Alışveriş","Grup":"Market, Fırın, Kasap","Tür":"Kasap","Puan":4.0,"Yorum Sayısı":10,"Güvenilir Skor":4.0,"Harita Linki":"!1s0x1:0x4"},
    {"Yer":"Kale","Bölüm":"Gezilecek yerler","Grup":"Gezi ve doğa","Puan":0.0,"Yorum Sayısı":0,"Güvenilir Skor":0.0,"_puansiz":True,"Harita Linki":"!1s0x1:0x5"}
]
for food,shopping in [(True,True),(False,True),(False,False)]:
    expected=render.rehber_verisi_hazirla(records,food,shopping)
    actual=call("guide-data",{"records":records,"today":today,"food_only":food,"shopping":shopping})
    assert actual==expected,(actual,expected)
    html=call("guide-html",{"guide":actual,"title":"Nizip <script>","date":today})
    assert "&lt;script&gt;" in html
    data=html.split("const V=",1)[1]
    assert json.JSONDecoder().raw_decode(data)[0]==expected
    assert "</script>" not in data[:data.index(",O=V.O")]

# Separate safety regressions; not legacy parity claims.
valid={**records[0],"Puan":4.7,"Yorum Sayısı":20}
invalid={**valid,"Puan":9.8,"Yorum Sayısı":99999}
cleaned=call("guide-data",{"records":[invalid,valid],"today":today})
assert len(cleaned["I"])==1 and cleaned["I"][0]["p"]=="4,7" and cleaned["I"][0]["y"]==20
payload={"O":{"Yemek":["Kafe & Kahve"]},"I":[{"n":"Test","p":"<img src=x onerror=alert(1)>","y":"<svg>","l":"javascript:alert(1)","e":91.0,"b":181.0}]}
html=call("guide-html",{"guide":payload,"title":"Test","date":today})
safe=json.JSONDecoder().raw_decode(html.split("const V=",1)[1])[0]["I"][0]
assert safe["p"]=="0,0" and safe["y"]==0 and safe["u"]==1
assert safe["l"]=="" and safe["e"] is None and safe["b"] is None
assert call("popular-html",{"guide":{"I":[{"n":str(i),"p":"9,8","y":1000,"l":"https://example.invalid","S":"Kafe & Kahve"} for i in range(6)]},"filename":"guide.html","date":today}) is None

# LR-25: missing, empty and explicit unrated observations cannot beat rated ones.
for rating in [None,"",9.8]:
    bad={**valid,"Puan":rating,"Yorum Sayısı":99999}
    for pair in [[bad,valid],[valid,bad]]:
        result=call("guide-data",{"records":pair,"today":today})["I"]
        assert len(result)==1 and result[0]["p"]=="4,7" and result[0]["y"]==20
    alone=call("guide-data",{"records":[bad],"today":today})["I"]
    assert len(alone)==1 and alone[0]["u"]==1
# Rated observation wins even if its review count is zero.
rated={**valid,"Yorum Sayısı":0}
bad={**valid,"Puan":None,"Yorum Sayısı":99999}
assert call("guide-data",{"records":[bad,rated],"today":today})["I"][0]["p"]=="4,7"

for rating in [None,"",9.8]:
    compact_valid={"n":"Test","p":"4,7","y":20,"u":0,"l":"!1s0x1:0x2"}
    compact_bad={**compact_valid,"p":rating,"y":99999}
    html=call("guide-html",{"guide":{"O":{},"I":[compact_bad,compact_valid]},"title":"Test","date":today})
    compact=json.JSONDecoder().raw_decode(html.split("const V=",1)[1])[0]["I"]
    assert len(compact)==1 and compact[0]["p"]=="4,7" and compact[0]["y"]==20

print(f"{count} guide/pool/district parity cases passed")
