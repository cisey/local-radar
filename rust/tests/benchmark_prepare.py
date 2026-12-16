"""Measure raw-card preparation, using identical synthetic cards and full output parity.

Python's existing diagnostic CSV/cache bookkeeping stays part of its measured
function; Rust has no equivalent diagnostic write. Not browser or export speed.
"""
import argparse
import json
import os
import pathlib
import platform
import statistics
import subprocess
import sys
import tempfile
import time
ROOT=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from local_radar import pipeline,classify,config

p=argparse.ArgumentParser()
p.add_argument("binary",type=pathlib.Path)
p.add_argument("--output",type=pathlib.Path,required=True)
p.add_argument("--samples",type=int,default=10000)
p.add_argument("--repeats",type=int,default=5)
a=p.parse_args()
if not 1<=a.samples<=100000 or not 1<=a.repeats<=20:p.error("invalid sample/repeat count")
binary=a.binary.resolve()
output=a.output.resolve()
kinds=["Kokoreççi","Kafe","Restoran","Kebapçı","Banka","Market"]
cards=[]
for i in range(a.samples):
    kind=kinds[i%len(kinds)]
    name=f"{kind} Örnek {i//2}"
    stars=f"4,{i%10} yıldız {100+i%900}" if i%11 else ""
    body=f"{kind} · Atatürk Cd. 12 · ₺100"
    if i%19==0:body="Kalıcı olarak kapalı"
    lat="40.00" if i%23==0 else "37.01"
    link=f"https://www.google.com/maps/place/example/data=!3d{lat}!4d37.79!1s0x1:0x{i+1:x}"
    cards.append({"ad":name,"yildiz":stars,"metin":body,"link":link})
areas=[(37.01,37.79,5,None)]
thresholds={"Kebap & Et":{"puan":4.0,"oy":10,"puansiz":False}}
settings={"alanlar":areas,"merkez":(37.01,37.79),"yaricap":5,"ilce":"Nizip","bolumler":classify.BOLUMLER,"kategori_esikleri":thresholds}
request={"cards":cards,"areas":areas,"district":"Nizip","sections":classify.BOLUMLER,"min_rating":4.0,"min_reviews":10,"thresholds":thresholds}
old=os.getcwd()
python_ms=[]
with tempfile.TemporaryDirectory() as d:
    os.chdir(d)
    try:
        config.LOG=lambda *args,**kwargs:None
        pipeline.kayitlari_hazirla(cards,settings,4.0,10,False)
        for _ in range(a.repeats):
            start=time.perf_counter()
            rows,unrated=pipeline.kayitlari_hazirla(cards,settings,4.0,10,False)
            python_ms.append((time.perf_counter()-start)*1000)
    finally:
        os.chdir(old)
rust=json.loads(subprocess.check_output([str(binary),"benchmark-prepare"],input=json.dumps({"request":request,"repeats":a.repeats},ensure_ascii=False),encoding="utf-8"))
expected={"records":rows,"unrated":unrated}
if rust["output"]!=expected:
    actual=rust["output"]
    mismatch=next(((i,x,y) for i,(x,y) in enumerate(zip(actual["records"],rows)) if x!=y),None)
    raise AssertionError((len(actual["records"]),len(rows),actual["unrated"],unrated,mismatch))
pm=statistics.median(python_ms);rm=statistics.median(rust["elapsed_ms"])
report={"scope":"offline preparation including Python diagnostic bookkeeping, excluding browser, exports and Rust input deserialization",
        "samples":a.samples,"repeats":a.repeats,"platform":platform.platform(),"matching_records":len(rows),"unrated":unrated,
        "python_ms":python_ms,"rust_ms":rust["elapsed_ms"],"python_median_ms":pm,"rust_median_ms":rm,"speedup":pm/rm if rm else None}
output.parent.mkdir(parents=True,exist_ok=True)
output.write_text(json.dumps(report,indent=2),encoding="utf-8")
print(json.dumps(report,indent=2))
