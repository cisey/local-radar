"""Fake local WebDriver only; no real Google requests."""
import json
import pathlib
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
binary=pathlib.Path(sys.argv[1]).resolve()
events=[]
state={"url":"","blocked":False,"redirect":False}
class Driver(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def reply(self,value):
        data=json.dumps({"value":value}).encode()
        self.send_response(200);self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(data)));self.end_headers();self.wfile.write(data)
    def do_GET(self):
        events.append(self.path)
        self.reply({"ready":True} if self.path=="/status" else state["url"])
    def do_POST(self):
        body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        events.append(self.path)
        if self.path=="/session": self.reply({"sessionId":"test-detail","capabilities":{}})
        elif self.path.endswith("/url"):
            state["url"]=body["url"] if not(state["redirect"] and "/Second/" in body["url"]) else "https://www.google.com/maps/place/Wrong/"
            self.reply(None)
        elif "return {blocked:" in body.get("script",""):
            self.reply({"blocked":state["blocked"]})
        elif "recognized:" in body.get("script",""):
            self.reply({"recognized":True,"Telefon":"Telefon: 555","Web":"https://example.invalid","Adres2":"Adres: örnek"})
        else: self.reply({"error":"unexpected command"})
    def do_DELETE(self):
        events.append(self.path);self.reply(None)
server=ThreadingHTTPServer(("127.0.0.1",0),Driver)
threading.Thread(target=server.serve_forever,daemon=True).start()
try:
    with tempfile.TemporaryDirectory() as tmp:
        p=pathlib.Path(tmp)
        links=["https://www.google.com/maps/place/First/","https://www.google.com/maps/place/Second/"]
        req={"endpoint":f"http://127.0.0.1:{server.server_port}/","browser":"chrome","workspace":str(p/"capture"),"links":links}
        def run(**changes):
            return subprocess.run([str(binary),"native-details"],input=json.dumps({**req,**changes}),encoding="utf-8",capture_output=True,timeout=30)
        assert run().returncode!=0 and not events
        assert run(allow_live=True,links=[links[0],links[0]+"?hl=tr"]).returncode!=0 and not events
        result=run(allow_live=True)
        assert result.returncode==0,result.stderr
        assert json.loads(result.stdout)["completed"]==2
        rows=json.loads((p/"capture/details.json").read_text(encoding="utf-8"))
        assert [r["link"] for r in rows]==links and rows[0]["Telefon"]=="Telefon: 555"
        assert json.loads((p/"capture/coverage.json").read_text())["coverage_complete"]
        before=len(events)
        assert run(allow_live=True).returncode!=0 and len(events)==before
        state["redirect"]=True
        result=run(allow_live=True,workspace=str(p/"partial"))
        assert result.returncode!=0 and "identity changed" in result.stderr
        partial=json.loads((p/"partial/details.json").read_text(encoding="utf-8"))
        assert len(partial)==1 and partial[0]["link"]==links[0]
        assert not json.loads((p/"partial/coverage.json").read_text())["coverage_complete"]
        state["blocked"]=True
        assert run(allow_live=True,workspace=str(p/"blocked")).returncode!=0
        assert json.loads((p/"blocked/details.json").read_text())==[]
        assert events[-1]=="/session/test-detail"
finally:
    server.shutdown();server.server_close()
print("Native details: explicit approval, same-page identity, partial data and challenge stop passed")
