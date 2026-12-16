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

config={"areas":[[37.01,37.79,4.0,None]],"categories":["kafe","restoran","pastane"],"fixed_grid":True,"split":False,"cell_km":0.5,"_resume":False}
count=arama_sayisi_tahmini(config["areas"],len(config["categories"]),config["cell_km"])
assert count>100
assert bridge.scheduled_count(config,count)==count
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
def scan(n):
    def run(settings,progress,stop,**kwargs):
        assert settings["sabit_izgara"] and not settings["bolme"]
        for i in range(n):
            try:
                scraper.arama_yap(None,f"local-{i}",None,stop)
            except RuntimeError:
                break
        return {"one":card}
    return run
try:
    with tempfile.TemporaryDirectory() as tmp:
        p=pathlib.Path(tmp)
        scraper.tara=scan(count)
        assert bridge.capture(config,p,count)==[card]
        assert len(calls)==count
        for n in (count-1,count+1):
            calls.clear()
            scraper.tara=scan(n)
            try:
                bridge.capture(config,p,count)
            except RuntimeError:
                assert (p/"partial.json").is_file()
                assert len(calls)<=count
            else:
                raise AssertionError(f"partial/overbudget accepted: {n}")
finally:
    scraper.tara,scraper.arama_yap,scraper.engel_var_mi=original
print("Scheduled hybrid preflight and execution budget guard passed (local scanner double only)")
