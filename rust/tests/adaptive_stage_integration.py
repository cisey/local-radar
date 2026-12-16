"""Offline adaptive plan with explicit synthetic per-search checkpoint evidence."""
import json
import pathlib
import subprocess
import sys
import tempfile
binary=pathlib.Path(sys.argv[1]).resolve()
def call(op,data):
    return json.loads(subprocess.check_output([str(binary),op],input=json.dumps(data),encoding="utf-8"))
def fail(op,data):
    assert subprocess.run([str(binary),op],input=json.dumps(data),encoding="utf-8",capture_output=True).returncode!=0
seed={"areas":[[37.01,37.79,2.0,None]],"keywords":["restoran","kafe"]}
plan=call("adaptive-seed",seed)
assert len(plan["tasks"])==len(plan["searches"]) and len(plan["tasks"])>1
assert len({x["id"] for x in plan["searches"]})==len(plan["searches"])
fail("adaptive-seed",{**seed,"keywords":["restoran"," Restoran "]})
with tempfile.TemporaryDirectory() as tmp:
    p=pathlib.Path(tmp)
    checkpoint=p/"native-resume.json"
    state={"version":1,"searches":plan["searches"],"completed":[s["id"] for s in plan["searches"]],"cards":{},"observations":{}}
    for i,t in enumerate(plan["tasks"]):
        lat,lon,*_=call("adaptive-review",{"areas":seed["areas"],"tile":t["tile"],"links":[],"task_count":0})["cell"]
        links=[]
        for j in range(100 if i==0 else 1):
            link=f"https://www.google.com/maps/place/Fake{i}-{j}/data=!3d{lat:.8f}!4d{lon:.8f}"
            state["cards"][link]={"link":link,"ad":"Synthetic","metin":"","yildiz":""}
            links.append(link)
        state["observations"][t["search"]["id"]]=links
    checkpoint.write_text(json.dumps(state),encoding="utf-8")
    req={"seed":seed,"workspace":str(p)}
    before=checkpoint.read_bytes()
    out=call("adaptive-next",req)
    assert out["candidate_count"]>0 and not out["over_stage_limit"]
    assert len(out["searches"])==out["candidate_count"]
    assert out["decisions"][0]["review"]["observed"]==100
    assert all(d["review"]["observed"]==1 and not d["review"]["recommended_children"] for d in out["decisions"][1:])
    assert checkpoint.read_bytes()==before
    assert not (p/".native.lock").exists()
    state.pop("observations")
    checkpoint.write_text(json.dumps(state),encoding="utf-8")
    fail("adaptive-next",req)
    fail("adaptive-next",{**req,"seed":{**seed,"keywords":["changed"]}})
print("Adaptive seed and next plan: per-search evidence only, no aggregate fallback, no execution passed")
