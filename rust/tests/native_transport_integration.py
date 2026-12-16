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
        captured=json.loads((p/"capture/native-resume.json").read_text())
        assert captured["completed"]==["one"]
        assert set(captured["observations"]["one"])==set(captured["cards"])
        assert json.loads((p/"capture/progress.json").read_text())=={"completed":1,"total":1,"cards":2}
        before=len(events)
        assert call().returncode!=0 and len(events)==before
        # Recovery is offline, and reports partial coverage truthfully.
        checkpoint=p/"capture/native-resume.json"
        state=json.loads(checkpoint.read_text())
        second={"id":"two","url":"https://www.google.com/maps/search/kafe?hl=tr"}
        state["searches"].append(second)
        checkpoint.write_text(json.dumps(state),encoding="utf-8")
        request["searches"].append(second)
        original=p/"original.json"
        original.write_text(json.dumps(request),encoding="utf-8")
        saved=checkpoint.read_bytes()
        recovery={"original_request":str(original),"output":str(p/"recovery")}
        def recover():
            return subprocess.run([str(binary),"native-recover"],input=json.dumps(recovery),encoding="utf-8",capture_output=True)
        result=recover()
        assert result.returncode==0,result.stderr
        summary=json.loads(result.stdout)
        assert summary["completed"]==1 and summary["total"]==2 and not summary["coverage_complete"]
        assert json.loads((p/"recovery/coverage.json").read_text())["missing_search_ids"]==["two"]
        assert len(json.loads((p/"recovery/raw.json").read_text()))==2
        assert recover().returncode!=0
        assert checkpoint.read_bytes()==saved and len(events)==before
        recovery["output"]=str(p/"capture/inside")
        assert recover().returncode!=0
        # 250 explicitly approved searches, 249 already completed in a local
        # checkpoint. Exercise actual resume for the remaining search only.
        # This is not a real browser run or a claim of 250 live requests.
        large=copy.deepcopy(request)
        large["workspace"]=str(p/"large-capture")
        large["bundle"]["output_dir"]=str(p/"large-output")
        large["searches"]=[{"id":f"large-{i}","url":f"https://www.google.com/maps/search/test-{i}?hl=tr"} for i in range(250)]
        large["resume"]=True
        large_dir=p/"large-capture"
        large_dir.mkdir()
        large_state=copy.deepcopy(captured)
        large_state["searches"]=large["searches"]
        large_state["completed"]=[s["id"] for s in large["searches"][:-1]]
        large_state["observations"]={sid:list(captured["cards"]) for sid in large_state["completed"]}
        large_checkpoint=large_dir/"native-resume.json"
        large_checkpoint.write_text(json.dumps(large_state),encoding="utf-8")
        large_saved=large_checkpoint.read_bytes()
        # Tampered plan and duplicate IDs must not start the driver.
        bad=copy.deepcopy(large)
        bad["searches"][-1]["id"]=bad["searches"][0]["id"]
        before=len(events)
        assert resume(bad).returncode!=0 and len(events)==before
        assert large_checkpoint.read_bytes()==large_saved
        result=resume(large)
        assert result.returncode==0,result.stderr
        assert json.loads(result.stdout)["records"]==2
        calls=events[before:]
        assert calls.count("/session")==1
        assert calls.count("/session/test-123/url")==1
        assert calls[-1]=="/session/test-123"
        after=json.loads(large_checkpoint.read_text(encoding="utf-8"))
        assert after["completed"]==[s["id"] for s in large["searches"]]
        assert len(after["observations"])==250
        assert json.loads((large_dir/"progress.json").read_text(encoding="utf-8"))=={"completed":250,"total":250,"cards":2}
        assert (p/"large-output/places.xlsx").is_file()
finally:
    server.shutdown();server.server_close()
print("Native localhost WebDriver protocol, challenge stop, resume and export passed")
