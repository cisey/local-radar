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
    base=pathlib.Path(tmp)
    p=base/"seed-capture"
    p.mkdir()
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
    # Explicit synthetic completed follow-up. Original filters are reused.
    sample=json.loads((pathlib.Path(__file__).resolve().parents[1]/"examples/offline_request.json").read_text(encoding="utf-8"))
    sample["output_dir"]=str(base/"first-output")
    sample["request"].pop("cards",None)
    first={"endpoint":"http://127.0.0.1:1/","browser":"chrome","workspace":str(p),"searches":plan["searches"],"bundle":sample}
    session=base/"adaptive-session.json"
    session.write_text(json.dumps({"seed":seed,"workspace":str(p)}),encoding="utf-8")
    (base/"native-request.json").write_text(json.dumps(first),encoding="utf-8")
    child=base/"follow-capture"
    child.mkdir()
    child_request=base/"follow-request.json"
    follow={**first,"workspace":str(child),"searches":out["searches"]}
    child_request.write_text(json.dumps(follow),encoding="utf-8")
    duplicate=next(iter(state["cards"]))
    new_link="https://www.google.com/maps/place/New/data=!3d37.010000!4d37.790000"
    child_cards={duplicate:{**state["cards"][duplicate],"ad":"Changed synthetic"},new_link:{"link":new_link,"ad":"Synthetic new","metin":"","yildiz":""}}
    child_state={"version":1,"searches":out["searches"],"completed":[s["id"] for s in out["searches"]],"cards":child_cards,"observations":{s["id"]:[duplicate,new_link] for s in out["searches"]}}
    child_checkpoint=child/"native-resume.json"
    child_checkpoint.write_text(json.dumps(child_state),encoding="utf-8")
    merge={"session":str(session),"followup_request":str(child_request),"output":str(base/"merged")}
    child_before=child_checkpoint.read_bytes()
    summary=call("adaptive-merge",merge)
    coverage=json.loads((base/"merged/adaptive-coverage.json").read_text(encoding="utf-8"))
    assert "adaptive-coverage.json" in summary["files"]
    assert coverage["seed_cards"]==len(state["cards"])
    assert coverage["followup_cards"]==2 and coverage["exact_link_duplicates"]==1
    assert coverage["unique_raw_cards"]==len(state["cards"])+1
    assert coverage["conflicting_duplicate_links"]==[duplicate]
    assert coverage["both_plans_completed"] and not coverage["exhaustive_inventory"]
    assert checkpoint.read_bytes()==before and child_checkpoint.read_bytes()==child_before
    fail("adaptive-merge",merge)
    fail("adaptive-merge",{**merge,"output":str(p/"inside")})
    child_state["completed"]=[]
    child_checkpoint.write_text(json.dumps(child_state),encoding="utf-8")
    fail("adaptive-merge",{**merge,"output":str(base/"partial")})
    assert not (base/"partial").exists()
    child_checkpoint.write_bytes(child_before)
    # Mutate a separate copy: follow, out and child_state share the original
    # search list. A negative fixture must not contaminate later positive tests.
    wrong_follow=json.loads(json.dumps(follow))
    wrong_follow["searches"][0]["id"]="wrong"
    child_request.write_text(json.dumps(wrong_follow),encoding="utf-8")
    fail("adaptive-merge",{**merge,"output":str(base/"wrong")})
    assert not (base/"wrong").exists()
    assert out["searches"]==json.loads(child_before)["searches"]
    child_request.write_text(json.dumps(follow),encoding="utf-8")
    # Reconstruct the original two stages from their checkpoints; no network.
    chain={"seed":seed,"workspaces":[str(p),str(child)]}
    chain_out=call("adaptive-chain",chain)
    assert chain_out["completed_searches"]==len(plan["searches"])+len(out["searches"])
    assert chain_out["unique_raw_links"]==len(state["cards"])+1
    assert chain_out["stop_reason"]=="no_recommended_children"
    assert not chain_out["exhaustive_inventory"]
    assert chain_out["next"]["searches"]==[]
    assert checkpoint.read_bytes()==before and child_checkpoint.read_bytes()==child_before
    fail("adaptive-chain",{"seed":seed,"workspaces":[str(child),str(p)]})
    fail("adaptive-chain",{"seed":seed,"workspaces":[str(p),str(p)]})
    fail("adaptive-chain",{"seed":seed,"workspaces":[str(p),str(child),str(child)]})
    fail("adaptive-chain",{"seed":seed,"workspaces":[]})
    # A corrupted completed checkpoint must also fail chain validation.
    bad_state=json.loads(child_before)
    bad_state["searches"][0]["id"]="wrong"
    child_checkpoint.write_text(json.dumps(bad_state),encoding="utf-8")
    fail("adaptive-chain",chain)
    child_checkpoint.write_bytes(child_before)
    child_state=json.loads(child_before)
    # Third stage: saturate only one second-stage cell. The chain must derive
    # its children from that cell, not from the seed aggregate.
    cell=out["tasks"][0]["tile"]
    lat,lon,*_=call("adaptive-review",{"areas":seed["areas"],"tile":cell,"links":[],"task_count":0})["cell"]
    links=[]
    for j in range(100):
        link=f"https://www.google.com/maps/place/Child-{j}/data=!3d{lat:.8f}!4d{lon:.8f}"
        child_state["cards"][link]={"link":link,"ad":"Child","metin":"","yildiz":""}
        links.append(link)
    child_state["completed"]=[s["id"] for s in out["searches"]]
    child_state["observations"][out["searches"][0]["id"]]+=links
    child_checkpoint.write_text(json.dumps(child_state),encoding="utf-8")
    third=call("adaptive-chain",chain)
    assert third["next"]["candidate_count"]>0 and third["stop_reason"] is None
    assert all(s["id"] not in {x["id"] for x in plan["searches"]+out["searches"]} for s in third["next"]["searches"])
    third_dir=base/"third-capture";third_dir.mkdir()
    third_state={"version":1,"searches":third["next"]["searches"],"completed":[s["id"] for s in third["next"]["searches"]],"cards":{new_link:child_cards[new_link]},"observations":{s["id"]:[new_link] for s in third["next"]["searches"]}}
    (third_dir/"native-resume.json").write_text(json.dumps(third_state),encoding="utf-8")
    verified=call("adaptive-chain",{"seed":seed,"workspaces":[str(p),str(child),str(third_dir)]})
    assert len(verified["stages"])==3 and verified["stop_reason"]=="no_recommended_children"
    # Exercise real CLI export through all three validated snapshots.
    chain_merge={"session":str(session),"followups":[str(child),str(third_dir)],"output":str(base/"chain-merged")}
    snapshots=[x.read_bytes() for x in [checkpoint,child_checkpoint,third_dir/"native-resume.json"]]
    merged=call("adaptive-chain-merge",chain_merge)
    assert "adaptive-coverage.json" in merged["files"]
    merged_coverage=json.loads((base/"chain-merged/adaptive-coverage.json").read_text(encoding="utf-8"))
    assert merged_coverage["stages"]==verified["stages"]
    assert merged_coverage["completed_searches"]==verified["completed_searches"]
    assert merged_coverage["unique_raw_cards"]==len(state["cards"])+101
    assert merged_coverage["unique_raw_cards"]==verified["unique_raw_links"]
    assert merged_coverage["exact_link_duplicates"]==2
    assert merged_coverage["conflicting_duplicate_occurrences"]==1
    assert merged_coverage["conflicting_duplicate_links"]==[duplicate]
    assert merged_coverage["stop_reason"]=="no_recommended_children"
    assert not merged_coverage["next_plan_available"] and not merged_coverage["exhaustive_inventory"]
    assert all((base/"chain-merged"/name).is_file() for name in merged["files"])
    fail("adaptive-chain-merge",chain_merge)
    for label,paths in [("wrong-order",[str(third_dir),str(child)]),("repeated",[str(child),str(child)]),("root-repeat",[str(p)])]:
        dest=base/label
        fail("adaptive-chain-merge",{**chain_merge,"followups":paths,"output":str(dest)})
        assert not dest.exists()
    fail("adaptive-chain-merge",{**chain_merge,"output":str(child/"inside")})
    assert not (child/"inside").exists()
    assert [x.read_bytes() for x in [checkpoint,child_checkpoint,third_dir/"native-resume.json"]]==snapshots
    third_bad={**third_state,"completed":[]}
    third_path=third_dir/"native-resume.json"
    third_path.write_text(json.dumps(third_bad),encoding="utf-8")
    fail("adaptive-chain-merge",{**chain_merge,"output":str(base/"incomplete")})
    assert not (base/"incomplete").exists()
    third_path.write_bytes(snapshots[2])
    # A valid prefix is useful, but the coverage report must disclose continuation.
    prefix=call("adaptive-chain-merge",{**chain_merge,"followups":[str(child)],"output":str(base/"prefix")})
    prefix_coverage=json.loads((pathlib.Path(prefix["output_dir"])/"adaptive-coverage.json").read_text(encoding="utf-8"))
    assert len(prefix_coverage["stages"])==2 and prefix_coverage["next_plan_available"]
    assert prefix_coverage["stop_reason"] is None and not prefix_coverage["exhaustive_inventory"]
    state.pop("observations")
    checkpoint.write_text(json.dumps(state),encoding="utf-8")
    fail("adaptive-next",req)
    fail("adaptive-next",{**req,"seed":{**seed,"keywords":["changed"]}})
print("Adaptive seed and next plan: per-search evidence only, no aggregate fallback, no execution passed")
