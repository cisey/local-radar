"""Offline queue failure, persistence, and restart safety."""
import json
import pathlib
import subprocess
import sys
import tempfile
import copy
ROOT=pathlib.Path(__file__).resolve().parents[2]
binary=pathlib.Path(sys.argv[1]).resolve()
example=json.loads((ROOT/"rust/examples/offline_request.json").read_text(encoding="utf-8"))
with tempfile.TemporaryDirectory() as tmp:
    p=pathlib.Path(tmp)
    raw=p/"raw.json"
    raw.write_text(json.dumps(example["request"]["cards"]),encoding="utf-8")
    jobs=[]
    for name in ["ok","bad"]:
        bundle=copy.deepcopy(example)
        bundle["output_dir"]=str(p/name)
        request=p/f"{name}.json"
        request.write_text(json.dumps({"raw_path":str(raw if name=="ok" else p/"missing.json"),"bundle":bundle}),encoding="utf-8")
        jobs.append({"id":name,"request":str(request)})
    state=p/"state.json"
    payload={"jobs":jobs,"state_file":str(state)}
    def run():
        return json.loads(subprocess.check_output([str(binary),"queue-run"],input=json.dumps(payload),encoding="utf-8"))
    a=run()
    assert [e["status"] for e in a["entries"]]==["done","failed"],a
    before=(p/"ok"/"places.json").read_bytes()
    (p/"missing.json").write_bytes(raw.read_bytes())
    assert run()==a
    payload["retry_failed"]=True
    b=run()
    assert [e["status"] for e in b["entries"]]==["done","done"],b
    assert (p/"ok"/"places.json").read_bytes()==before
    assert json.loads(state.read_text(encoding="utf-8"))==b
    lock=pathlib.Path(str(state)+".lock")
    lock.write_text("busy")
    failure=subprocess.run([str(binary),"queue-run"],input=json.dumps(payload),encoding="utf-8",capture_output=True)
    assert failure.returncode!=0 and lock.exists()
    # Missing request file (not just missing raw data) must be recorded as a
    # failed job, and the next offline import must still run.
    later=copy.deepcopy(example)
    later["output_dir"]=str(p/"later")
    later_path=p/"later.json"
    later_path.write_text(json.dumps({"raw_path":str(raw),"bundle":later}),encoding="utf-8")
    payload={"jobs":[{"id":"missing","request":str(p/"absent-request.json")},{"id":"later","request":str(later_path)}],"state_file":str(p/"missing-state.json")}
    result=run()
    assert [e["status"] for e in result["entries"]]==["failed","done"],result
    assert result["entries"][0]["message"]
    assert (p/"later/places.json").is_file()
    assert json.loads((p/"missing-state.json").read_text(encoding="utf-8"))==result
    # Capture request read failures must stop the rest of the queue.
    payload={"jobs":[{"id":"missing-native","kind":"native","request":str(p/"absent-native.json")},{"id":"later","request":str(later_path)}],"state_file":str(p/"missing-native-state.json")}
    result=run()
    assert [e["status"] for e in result["entries"]]==["failed"],result
    # A CLI caller cannot overwrite its own input via state or sidecar aliases.
    original=later_path.read_bytes()
    for state_path,stop_path in [(later_path,None),(p/"safe-state.json",later_path),(p/"safe-state.json",p/"safe-state.json"),(p/"safe-state.json",p/"safe-state.json.lock")]:
        request={"jobs":[{"id":"alias","request":str(later_path)}],"state_file":str(state_path),"stop_file":str(stop_path) if stop_path else None}
        failure=subprocess.run([str(binary),"queue-run"],input=json.dumps(request),encoding="utf-8",capture_output=True)
        assert failure.returncode!=0
        assert later_path.read_bytes()==original
    assert not (p/"safe-state.json").exists()
print("Offline queue resume, lock, missing-request and path collision checks passed")
