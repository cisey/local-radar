"""Fixture-only transitional capture integration: never opens a browser."""
import copy
import json
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
binary = pathlib.Path(sys.argv[1]).resolve()
example = json.loads((ROOT / "rust/examples/offline_request.json").read_text(encoding="utf-8"))
with tempfile.TemporaryDirectory() as tmp:
    p = pathlib.Path(tmp)
    fixture = p / "fixture.json"
    fixture.write_text(json.dumps(example["request"]["cards"], ensure_ascii=False), encoding="utf-8")
    settings = p / "settings.json"
    settings.write_text("{}", encoding="utf-8")
    bundle = copy.deepcopy(example)
    bundle["output_dir"] = str(p / "out")
    bundle["request"].pop("cards")
    req = {"python": sys.executable, "bridge_script": str(ROOT / "rust/bridge/capture.py"),
           "capture_config": str(settings), "workspace": str(p / "capture"), "fixture": str(fixture),
           "bundle": bundle}
    args = [str(binary), "capture-bundle"]
    req["log_path"] = str(p / "capture.log")
    before = fixture.read_bytes()
    result = json.loads(subprocess.check_output(args, input=json.dumps(req), encoding="utf-8"))
    assert result["records"] == 2
    assert (p / "capture/capture.json").is_file()
    assert fixture.read_bytes() == before
    assert (p / "capture.log").is_file()
    req.pop("log_path")
    req["bundle"]["output_dir"] = str(p / "out-2")
    failure = subprocess.run(args, input=json.dumps(req), encoding="utf-8", capture_output=True)
    assert failure.returncode != 0 and not (p / "out-2").exists()
    req["workspace"] = str(p / "bad-mode")
    req["allow_live"] = True
    failure = subprocess.run(args, input=json.dumps(req), encoding="utf-8", capture_output=True)
    assert failure.returncode != 0 and not (p / "bad-mode").exists()
    req["allow_live"] = False
    req["workspace"] = str(p / "bad-fixture")
    fixture.write_text("[]", encoding="utf-8")
    failure = subprocess.run(args, input=json.dumps(req), encoding="utf-8", capture_output=True)
    assert failure.returncode != 0 and not (p / "out-2").exists()
print("Fixture capture -> Rust bundle and failure protections passed")
