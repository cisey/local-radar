"""Measure equal in-process classification work, excluding I/O/startup.

The Rust executable is a release build. Both sides are warmed up; all
classification results are compared before the report is accepted.
This measures classification only, not browser or full application speed.
"""
import argparse
import json
import pathlib
import platform
import random
import statistics
import subprocess
import sys
import time
ROOT=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from local_radar import classify
p=argparse.ArgumentParser()
p.add_argument("binary",type=pathlib.Path)
p.add_argument("--output",type=pathlib.Path,required=True)
p.add_argument("--samples",type=int,default=20000)
p.add_argument("--repeats",type=int,default=5)
a=p.parse_args()
if not 1<=a.samples<=100000 or not 1<=a.repeats<=20:
    p.error("unsupported sample/repeat count")
rng=random.Random(20261216)
keywords=[w.removeprefix("=") for _,_,ws in classify._HAM_KURALLAR for w in ws]
samples=[[f"Örnek {rng.choice(keywords)} {i}",rng.choice(keywords),rng.choice(["","₺100"])] for i in range(a.samples)]
def run():
    return [classify.siniflandir(*sample) for sample in samples]
run()
python_ms=[]
for _ in range(a.repeats):
    start=time.perf_counter()
    expected=run()
    python_ms.append((time.perf_counter()-start)*1000)
rust=json.loads(subprocess.check_output([str(a.binary.resolve()),"benchmark-classify"],input=json.dumps({"samples":samples,"repeats":a.repeats},ensure_ascii=False),encoding="utf-8"))
assert rust["outputs"]==[list(x) for x in expected],"classification mismatch"
pm=statistics.median(python_ms)
rm=statistics.median(rust["elapsed_ms"])
report={"scope":"synthetic in-process classification only; excludes startup, serialization, browser and full pipeline",
        "seed":20261216,"samples":a.samples,"repeats":a.repeats,"platform":platform.platform(),
        "python_version":platform.python_version(),"rust_binary":a.binary.name,
        "python_ms":python_ms,"rust_ms":rust["elapsed_ms"],
        "python_median_ms":pm,"rust_median_ms":rm,"speedup":pm/rm if rm else None,
        "matching_outputs":len(expected)}
a.output.parent.mkdir(parents=True,exist_ok=True)
a.output.write_text(json.dumps(report,indent=2),encoding="utf-8")
print(json.dumps(report,indent=2))
