"""Fixture-only hybrid queue tests: no real browser is opened."""
import copy
import json
import pathlib
import subprocess
import sys
import tempfile

ROOT=pathlib.Path(__file__).resolve().parents[2]
binary=pathlib.Path(sys.argv[1]).resolve()
example=json.loads((ROOT/"rust/examples/offline_request.json").read_text(encoding="utf-8"))
with tempfile.TemporaryDirectory() as tmp:
    p=pathlib.Path(tmp)
    fixture=p/"fixture.json"
    fixture.write_text(json.dumps(example["request"]["cards"]),encoding="utf-8")
    config=p/"settings.json"
    config.write_text("{}",encoding="utf-8")
    jobs=[]
    for name in ["first","bad","last"]:
        req={"python":sys.executable,"bridge_script":str(ROOT/"rust/bridge/capture.py"),
             "capture_config":str(config),"workspace":str(p/(name+"-capture")),
             "fixture":str(p/"missing.json" if name=="bad" else fixture),
             "bundle":copy.deepcopy(example)}
        req["bundle"]["output_dir"]=str(p/name)
        path=p/(name+".json")
        path.write_text(json.dumps(req),encoding="utf-8")
        jobs.append({"id":name,"request":str(path),"kind":"capture"})
    stop=p/"STOP-QUEUE"
    payload={"jobs":jobs,"state_file":str(p/"state.json"),"stop_file":str(stop)}
    def run():
        return json.loads(subprocess.check_output([str(binary),"queue-run"],input=json.dumps(payload),encoding="utf-8"))
    stop.touch()
    assert run()["entries"]==[]
    stop.unlink()
    a=run()
    assert [e["status"] for e in a["entries"]]==["done","failed"],a
    assert not (p/"last").exists()
    original=(p/"first"/"places.json").read_bytes()
    (p/"missing.json").write_bytes(fixture.read_bytes())
    payload["retry_failed"]=True
    b=run()
    assert [e["status"] for e in b["entries"]]==["done","done","done"],b
    assert (p/"first"/"places.json").read_bytes()==original
    # No browser launch without independent queue permission.
    req=json.loads((p/"first.json").read_text())
    req.pop("fixture")
    req["allow_live"]=True
    req["workspace"]=str(p/"unauthorized-workspace")
    req["bundle"]["output_dir"]=str(p/"unauthorized-out")
    path=p/"unauthorized.json"
    path.write_text(json.dumps(req),encoding="utf-8")
    payload={"jobs":[{"id":"live","request":str(path),"kind":"capture"}],"state_file":str(p/"state2.json")}
    assert run()["entries"][0]["status"]=="failed"
    assert not (p/"unauthorized-workspace").exists()
print("Capture queue pause, retry, stop-on-error and live authorization passed")
