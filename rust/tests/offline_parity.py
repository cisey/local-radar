"""Offline raw-card, parsing and export differential tests; no browser or publish."""
import json
import pathlib
import subprocess
import sys
import tempfile
import os
import csv
import io
import xml.etree.ElementTree as ET

ROOT=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from local_radar import text,pipeline,classify,storage,config
binary=pathlib.Path(sys.argv[1]).resolve()
count=0

def call(op,value):
    global count
    count+=1
    return json.loads(subprocess.check_output([str(binary),op],input=json.dumps(value,ensure_ascii=False),encoding="utf-8"))

for a,b in [("4,7 yıldız 1.234",""),("4.5 stars 200",""),("","4,5 (300)"),("","4.8 stars 100 reviews"),("","no rating"),("4,2 yıldız ..","4,4 (35)"),("","4,3 · 75 yorum")]:
    expected=text.puan_oy(a,b)
    assert call("rating-parse",[a,b])==(None if expected==(None,None) else list(expected)),(a,b)
# LR-29 safety cases are deliberately stricter than legacy parsing.
for rating in ["−4,8","－4,8","﹣4,8","−0,0"]:
    for stars,body in [(f"{rating} yıldız 123",""),("",f"{rating} (123)"),("",f"{rating} · 123 yorum")]:
        assert call("rating-parse",[stars,body]) is None
for reviews,expected in [("0",0),("1.234",1234),("1,234,567",1234567),("12,,3",None),("12.34",None),("1,234.567",None)]:
    for stars,body in [(f"4,8 yıldız {reviews}",""),("",f"4,8 ({reviews})"),("",f"4,8 · {reviews} yorum")]:
        assert call("rating-parse",[stars,body])==(None if expected is None else [4.8,expected])
for s in ["Kebapçı · Atatürk Cd. 12 · ₺100 · Açık","4,7 (200) · Kafe · Fatih Mah. · ₺","plain","Kafe · Paket · 444 1234",""]:
    assert call("card-info",s)==list(text.bilgi_ayikla(s)),s
cards=[
    {"ad":"Şampiyon Kokoreç","yildiz":"4,7 yıldız 123","metin":"Kokoreççi · Fatih Mah. · ₺100","link":"!3d37.01!4d37.79!1s0x1:0x2?x=1"},
    {"ad":"Şampiyon Kokoreç","yildiz":"4,8 yıldız 150","metin":"Kokoreççi · Fatih Mah. · ₺100","link":"!3d37.01!4d37.79!1s0x1:0x2"},
    {"ad":"ATM","metin":"Banka · Fatih Mah.","link":"!1s0x1:0x3"},
    {"ad":"Kapalı Kafe","metin":"Kalıcı olarak kapalı","link":"!1s0x1:0x4"},
    {"ad":"Uzak Kafe","yildiz":"4,9 yıldız 200","metin":"Kafe · Atatürk Cd. 2","link":"!3d40.00!4d37.79"},
    {"ad":"Düşük Kebap","yildiz":"3,5 yıldız 3","metin":"Kebapçı · Nizip Mah.","link":"!1s0x1:0x5"},
    {"ad":"Test <&>","yildiz":"4.3 stars 89","metin":"Restoran · Cadde 2","link":"!3d37.02!4d37.79!1s0x1:0x6"},
]
areas=[(37.01,37.79,5,None)]
thresholds={"Kebap & Et":{"puan":4.0,"oy":10,"puansiz":False}}
with tempfile.TemporaryDirectory() as d:
    original=os.getcwd()
    os.chdir(d)
    try:
        settings={"alanlar":areas,"merkez":(37.01,37.79),"yaricap":5,"ilce":"Nizip","bolumler":classify.BOLUMLER,"kategori_esikleri":thresholds}
        expected,n=pipeline.kayitlari_hazirla(cards,settings,4.0,10,False)
        actual=call("prepare",{"cards":cards,"areas":areas,"district":"Nizip","sections":classify.BOLUMLER,"min_rating":4.0,"min_reviews":10,"thresholds":thresholds})
        assert actual=={"records":expected,"unrated":n},(expected,actual)
        audited=call("prepare-audit",{"cards":cards,"areas":areas,"district":"Nizip","sections":classify.BOLUMLER,"min_rating":4.0,"min_reviews":10,"thresholds":thresholds})
        assert audited["prepared"]==actual
        with open(config.DOSYA_ELENENLER,encoding="utf-8-sig",newline="") as f:
            previous=list(csv.DictReader(f))
        def normalized(row):
            return {"Yer":row["Yer"],"Puan":float(row["Puan"]) if row["Puan"] not in ("",None) else None,
                    "Yorum":int(row["Yorum"]) if row["Yorum"] not in ("",None) else None,"Neden elendi":row["Neden elendi"]}
        assert [normalized(x) for x in audited["excluded"]]==[normalized(x) for x in previous],(audited["excluded"],previous)
        storage.json_yaz(expected,"out.json")
        assert call("export-json",expected)==json.loads(pathlib.Path("out.json").read_text(encoding="utf-8"))
        storage.csv_yaz(expected,"out.csv")
        old=list(csv.reader(io.StringIO(pathlib.Path("out.csv").read_text(encoding="utf-8-sig"))))
        new=list(csv.reader(io.StringIO(call("export-csv",expected).removeprefix("\ufeff"))))
        assert old==new,(old,new)
        storage.kml_yaz(expected,"out.kml")
        old=ET.fromstring(pathlib.Path("out.kml").read_text(encoding="utf-8"))
        new=ET.fromstring(call("export-kml",expected))
        assert ET.tostring(old)==ET.tostring(new)
    finally:
        os.chdir(original)
print(f"{count} offline pipeline/export cases passed")
