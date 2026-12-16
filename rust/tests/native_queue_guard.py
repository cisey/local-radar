"""Native queue denies live work without queue-level consent."""
import json
import pathlib
import subprocess
import sys
import tempfile
ROOT=pathlib.Path(__file__).resolve().parents[2]
binary=pathlib.Path(sys.argv[1]).resolve()
req=json.loads((ROOT/"rust/examples/native_request.json").read_text(encoding="utf-8"))
with tempfile.TemporaryDirectory() as d:
    p=pathlib.Path(d)
    req["workspace"]=str(p/"capture")
    req["bundle"]["output_dir"]=str(p/"out")
    req["allow_live"]=True
    req["endpoint"]="http://127.0.0.1:1/"
    path=p/"request.json"
    path.write_text(json.dumps(req),encoding="utf-8")
    queue={"jobs":[{"id":"native","kind":"native","request":str(path)}],"state_file":str(p/"state.json")}
    state=json.loads(subprocess.check_output([str(binary),"queue-run"],input=json.dumps(queue),encoding="utf-8"))
    assert state["entries"][0]["status"]=="failed"
    assert "queue allow_live" in state["entries"][0]["message"]
    assert not (p/"capture").exists()
print("Native queue authorization guard passed")
