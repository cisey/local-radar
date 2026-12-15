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
print("Offline queue resume and lock checks passed")
