"""Train or compare Rust PGO on synthetic, deterministic, offline workloads."""
import argparse
import hashlib
import json
import pathlib
import platform
import random
import statistics
import subprocess

parser=argparse.ArgumentParser()
parser.add_argument("--train",type=pathlib.Path)
parser.add_argument("--baseline",type=pathlib.Path)
parser.add_argument("--optimized",type=pathlib.Path)
parser.add_argument("--output",type=pathlib.Path)
args=parser.parse_args()

def workloads(seed):
    rng=random.Random(seed)
    kinds=["Kokoreççi","Kafe","Restoran","Kebapçı","Banka","Market","Pastane","Balık restoranı","Dönerci","Çiğ köfteci"]
    classification=[[f"{rng.choice(kinds)} Örnek {i}",rng.choice(kinds),rng.choice(["","₺100"])] for i in range(20000)]
    cards=[]
    for i in range(10000):
        kind=rng.choice(kinds)
        cards.append({"ad":f"{kind} Örnek {i//2}","yildiz":f"4,{rng.randrange(10)} yıldız {rng.randrange(10,2000)}" if i%11 else "",
                      "metin":"Kalıcı olarak kapalı" if i%19==0 else f"{kind} · Atatürk Cd. 12 · ₺100",
                      "link":f"https://example.invalid/maps/place/sample/data=!3d{'40.00' if i%23==0 else '37.01'}!4d37.79!1s0x1:0x{i+1:x}"})
    request={"cards":cards,"areas":[[37.01,37.79,5,None]],"district":"Nizip",
             "sections":["Kebap & Et","Restoran","Hızlı Atıştırmalık","Tatlı & Pastane","Kafe & Kahvaltı","Alışveriş","Gezilecek yerler","Diğer"],
             "min_rating":4.0,"min_reviews":10,"thresholds":{"Kebap & Et":{"puan":4.0,"oy":10,"puansiz":False}}}
    return [("benchmark-classify",{"samples":classification,"repeats":5},"outputs"),
            ("benchmark-prepare",{"request":request,"repeats":5},"output")]

def run(binary,operation,payload):
    return json.loads(subprocess.check_output([str(binary.resolve()),operation],input=json.dumps(payload,ensure_ascii=False),encoding="utf-8",timeout=180))

if args.train:
    if args.baseline or args.optimized or args.output:parser.error("training and comparison are separate modes")
    for operation,payload,_ in workloads(20261216):
        run(args.train,operation,payload)
    print("PGO training finished (synthetic, offline)")
else:
    if not (args.baseline and args.optimized and args.output):parser.error("comparison requires baseline, optimized, output")
    report={"platform":platform.platform(),"training_seed":20261216,"evaluation_seed":20261217,
            "scope":"Rust release CLI in-process classification and preparation only",
            "baseline_bytes":args.baseline.stat().st_size,"optimized_bytes":args.optimized.stat().st_size,
            "workloads":{}}
    for operation,payload,key in workloads(20261217):
        times={"baseline":[],"optimized":[]}
        expected=None
        # Alternate execution order to reduce first-run and machine-load bias.
        for i in range(4):
            order=[("baseline",args.baseline),("optimized",args.optimized)]
            if i%2:order.reverse()
            for name,binary in order:
                result=run(binary,operation,payload)
                if expected is None:expected=result[key]
                assert result[key]==expected,(operation,name,"output mismatch")
                times[name].extend(result["elapsed_ms"])
        medians={name:statistics.median(values) for name,values in times.items()}
        report["workloads"][operation]={"times_ms":times,"medians_ms":medians,
             "speedup":medians["baseline"]/medians["optimized"],"output_equal":True,
             "output_sha256":hashlib.sha256(json.dumps(expected,ensure_ascii=False,sort_keys=True).encode()).hexdigest()}
    args.output.write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report,indent=2))
