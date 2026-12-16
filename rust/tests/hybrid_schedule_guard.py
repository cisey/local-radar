"""Exercise actual scheduled Python guard with a local scanner double, no browser/network."""
import importlib.util
import pathlib
import tempfile
import json
import sys

ROOT=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
spec=importlib.util.spec_from_file_location("capture_bridge",ROOT/"rust/bridge/capture.py")
bridge=importlib.util.module_from_spec(spec)
spec.loader.exec_module(bridge)
from local_radar import scraper
from local_radar.geo import arama_sayisi_tahmini

config={"areas":[[37.01,37.79,4.0,None]],"categories":["kafe","aile restoranı","çay + kahve"],"fixed_grid":True,"split":False,"cell_km":0.5,"_resume":False}
count=arama_sayisi_tahmini(config["areas"],len(config["categories"]),config["cell_km"])
assert count>100
assert bridge.scheduled_count(config,count)==count
from urllib.parse import quote, unquote_plus
actual_urls=bridge.planned_urls(config)
# Convert only the keyword segment from legacy plus encoding to native percent encoding.
approved_urls=[]
for u in actual_urls:
    parts=u.split("/")
    parts[5]=quote(unquote_plus(parts[5]),safe="")
    approved_urls.append("/".join(parts))
assert len(bridge.approved_plan(config,count,approved_urls))==count
bad=approved_urls.copy()
bad[-1]=bad[0]
try:
    bridge.approved_plan(config,count,bad)
except ValueError:
    pass
else:
    raise AssertionError("same count but duplicate target accepted")
for change in ({"split":True},{"fixed_grid":False},{"categories":["kafe","kafe"]},{"cell_km":0.01}):
    try:
        bridge.scheduled_count({**config,**change},count)
    except ValueError:
        pass
    else:
        raise AssertionError(change)
try:
    bridge.scheduled_count(config,count+1)
except ValueError:
    pass
else:
    raise AssertionError("wrong reviewed search count accepted")

original=(scraper.tara,scraper.arama_yap,scraper.engel_var_mi)
calls=[]
card={"link":"https://www.google.com/maps/place/example"}
def search(page,url,cell,stop):
    calls.append(url)
    return [card]
scraper.arama_yap=search
scraper.engel_var_mi=lambda page:False
def scan(n, wrong=False):
    def run(settings,progress,stop,**kwargs):
        assert settings["sabit_izgara"] and not settings["bolme"]
        for i in range(n):
            try:
                target=actual_urls[0 if wrong and i==n-1 else i % count]
                scraper.arama_yap(None,target,None,stop)
            except RuntimeError:
                break
        return {"one":card}
    return run
try:
    with tempfile.TemporaryDirectory() as tmp:
        p=pathlib.Path(tmp)
        scraper.tara=scan(count)
        assert bridge.capture(config,p,count,approved_urls)==[card]
        assert len(calls)==count
        for n,wrong in ((count-1,False),(count+1,False),(count,True)):
            calls.clear()
            scraper.tara=scan(n,wrong)
            try:
                bridge.capture(config,p,count,approved_urls)
            except RuntimeError:
                assert (p/"partial.json").is_file()
                assert len(calls)<=count
                if wrong:
                    assert len(calls)==count-1
            else:
                raise AssertionError(f"partial/overbudget accepted: {n}")
        # A successful empty result is distinct from incomplete/blocked scans.
        empty=p/"empty"
        empty.mkdir()
        def empty_scan(settings,progress,stop,**kwargs):
            for url in actual_urls:
                assert scraper.arama_yap(None,url,None,stop)==[]
            return {}
        scraper.tara=empty_scan
        scraper.arama_yap=lambda *args:[]
        assert bridge.capture(config,empty,count,approved_urls)==[]
        assert json.loads((empty/"capture-status.json").read_text(encoding="utf-8"))=={"status":"completed_empty","planned":count,"completed":count}
        assert not (empty/"capture.json").exists() and not (empty/"partial.json").exists()
finally:
    scraper.tara,scraper.arama_yap,scraper.engel_var_mi=original
print("Scheduled hybrid preflight and execution budget guard passed (local scanner double only)")
