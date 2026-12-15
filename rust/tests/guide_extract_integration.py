"""Check existing HTML -> JSON extraction; never run embedded JavaScript."""
import json
import pathlib
import subprocess
import sys
import tempfile
ROOT=pathlib.Path(__file__).resolve().parents[2]
binary=pathlib.Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory() as d:
    path=pathlib.Path(d)/"old.html"
    guide={"O":{"Yemek":["Döner & Kebap"]},"I":[{"n":"Örnek </script>","p":"4,5","y":100,"l":"https://example.invalid"}]}
    html="<html><script>const V="+json.dumps(guide,ensure_ascii=False).replace("</","<\\/")+"; throw new Error('never execute');</script></html>"
    path.write_text(html,encoding="utf-8-sig")
    before=path.read_bytes()
    actual=json.loads(subprocess.check_output([str(binary),"guide-extract","--file",str(path)],encoding="utf-8"))
    assert actual==guide
    assert path.read_bytes()==before
    for bad in ["<html>no data</html>","const V={","const V={\"O\":{},\"I\":[1]}"]:
        result=subprocess.run([str(binary),"guide-extract"],input=bad,encoding="utf-8",capture_output=True)
        assert result.returncode!=0
print("Legacy HTML extraction and malformed input tests passed")
