"""Validate relocated optional Python source without importing a browser."""
import ast
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

package = Path(sys.argv[1]).resolve()
source = package / "python-source"
expected = {
    "ilce_ata.py", "requirements.txt", "rust/bridge/capture.py",
    "rust/tests/district_compare_local.py",
    *("local_radar/" + x + ".py" for x in (
        "__init__", "classify", "config", "geo", "pipeline", "render",
        "scraper", "storage", "text")),
}
files = {p.relative_to(source).as_posix() for p in source.rglob("*") if p.is_file()}
assert files == expected
for relative in files:
    p = source / relative
    if p.suffix == ".py":
        ast.parse(p.read_text(encoding="utf-8-sig"), filename=relative)
sample = json.loads((package / "offline_request.json").read_text(encoding="utf-8-sig"))
cards = sample["request"]["cards"]
assert cards
def source_hashes():
    return {x:hashlib.sha256((source / x).read_bytes()).hexdigest() for x in expected}
before = source_hashes()
with tempfile.TemporaryDirectory() as tmp:
    p = Path(tmp)
    config, fixture, work = p / "config.json", p / "fixture.json", p / "capture"
    config.write_text("{}", encoding="utf-8")
    fixture.write_text(json.dumps(cards, ensure_ascii=False), encoding="utf-8")
    call = [sys.executable, "-I", "-B", "-X", "utf8", str(source / "rust/bridge/capture.py"),
            "--config", str(config), "--fixture", str(fixture), "--workspace", str(work)]
    subprocess.check_call(call, cwd=p, timeout=60)
    assert json.loads((work / "capture.json").read_text(encoding="utf-8")) == cards
    assert subprocess.run(call, cwd=p, capture_output=True, timeout=60).returncode != 0
    assert json.loads((work / "capture.json").read_text(encoding="utf-8")) == cards
assert before == source_hashes()
assert {p.relative_to(source).as_posix() for p in source.rglob("*") if p.is_file()} == expected
print("Relocated Python source and offline fixture bridge verified; no real browser test")
