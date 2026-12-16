"""Fake localhost WebDriver protocol, no real browser or remote network."""
import copy
import json
import pathlib
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
ROOT=pathlib.Path(__file__).resolve().parents[2]
binary=pathlib.Path(sys.argv[1]).resolve()
sample=json.loads((ROOT/"rust/examples/offline_request.json").read_text(encoding="utf-8"))
cards=sample["request"]["cards"]
events=[]
blocked=False
ready=True
class Driver(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def reply(self,value):
        data=json.dumps({"value":value}).encode()
        self.send_response(200);self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(data)));self.end_headers();self.wfile.write(data)
    def do_GET(self):
        events.append(self.path)
        self.reply({"ready":ready,"message":"test driver"} if self.path=="/status" else {"error":"unexpected command"})
    def do_POST(self):
        data=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        events.append(self.path)
        if self.path=="/session": self.reply({"sessionId":"test-123","capabilities":{}})
        elif self.path.endswith("/url"): self.reply(None)
        elif self.path.endswith("/execute/sync"):
            script=data["script"]
            if "return {blocked:" in script: self.reply({"blocked":blocked})
            elif "const SECICILER" in script: self.reply(cards)
            else: self.reply(None)
        else: self.reply({"error":"unexpected command"})
    def do_DELETE(self):
        events.append(self.path);self.reply(None)
server=ThreadingHTTPServer(("127.0.0.1",0),Driver)
thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
try:
    with tempfile.TemporaryDirectory() as folder:
        p=pathlib.Path(folder)
        bundle=copy.deepcopy(sample)
        bundle["output_dir"]=str(p/"output")
        bundle["request"].pop("cards")
        request={"endpoint":f"http://127.0.0.1:{server.server_port}/","browser":"MicrosoftEdge","workspace":str(p/"capture"),
                 "searches":[{"id":"one","url":"https://www.google.com/maps/search/restoran?hl=tr"}],"bundle":bundle}
        def call():
            return subprocess.run([str(binary),"native-capture"],input=json.dumps(request),encoding="utf-8",capture_output=True,timeout=60)
        assert call().returncode!=0 and not events
        status=json.loads(subprocess.check_output([str(binary),"driver-status"],input=json.dumps(request["endpoint"]),encoding="utf-8"))
        assert status=={"ready":True,"message":"test driver"} and events==["/status"]
        request["allow_live"]=True
        ready=False
        result=call()
        assert result.returncode!=0 and "/session" not in events
        assert json.loads((p/"capture/progress.json").read_text())=={"completed":0,"total":1,"cards":0}
        request["resume"]=True
        ready=True
        blocked=True
        result=call()
        assert result.returncode!=0 and not (p/"output").exists()
        assert events[-1]=="/session/test-123"
        state=json.loads((p/"capture/native-resume.json").read_text())
        assert state["completed"]==[]
        blocked=False
        marker=p/"capture/STOP"
        marker.touch()
        request["resume"]=True
        before=len(events)
        assert call().returncode!=0 and len(events)==before and marker.exists()
        def resume(payload):
            return subprocess.run([str(binary),"native-resume"],input=json.dumps(payload),encoding="utf-8",capture_output=True,timeout=60)
        wrong=copy.deepcopy(request)
        wrong["searches"][0]["id"]="changed"
        assert resume(wrong).returncode!=0 and marker.exists() and len(events)==before
        lock=p/"capture/.native.lock"
        lock.touch()
        assert resume(request).returncode!=0 and marker.exists() and len(events)==before
        lock.unlink()
        request["resume"]=False
        result=resume(request)
        assert not marker.exists()
        assert result.returncode==0,result.stderr
        assert json.loads(result.stdout)["records"]==2
        assert (p/"output/places.xlsx").exists()
        assert events[-1]=="/session/test-123"
        assert json.loads((p/"capture/native-resume.json").read_text())["completed"]==["one"]
        assert json.loads((p/"capture/progress.json").read_text())=={"completed":1,"total":1,"cards":2}
        before=len(events)
        assert call().returncode!=0 and len(events)==before
finally:
    server.shutdown();server.server_close()
print("Native localhost WebDriver protocol, challenge stop, resume and export passed")
