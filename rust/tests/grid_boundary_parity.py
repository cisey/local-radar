"""Deterministic offline differential tests for scan grids and OSM geometry."""
import json
import math
import pathlib
import random
import subprocess
import sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[2]))
from local_radar import geo, config
binary=pathlib.Path(sys.argv[1]).resolve()
count=0

def equal(a,b):
    if isinstance(a,(list,tuple)) and isinstance(b,(list,tuple)):
        return len(a)==len(b) and all(equal(x,y) for x,y in zip(a,b))
    if isinstance(a,dict) and isinstance(b,dict):
        return a.keys()==b.keys() and all(equal(a[k],b[k]) for k in a)
    if isinstance(a,float) or isinstance(b,float):
        return math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-9)
    return a==b

def compare(op,args,expected):
    global count
    actual=json.loads(subprocess.check_output([str(binary),op,json.dumps(args,ensure_ascii=False)],encoding="utf-8"))
    assert equal(actual,expected),(op,args,actual,expected)
    count+=1

rng=random.Random(20261216)
for lat,lon,r in [(37.01,37.79,1.2),(40.7,29.8,8.0),(36.0,30.0,2.0)]+[(rng.uniform(36,42),rng.uniform(26,44),rng.uniform(0.5,12)) for _ in range(18)]:
    areas=[(lat,lon,r,None),(lat+0.01,lon+0.01,r/2,None)]
    for active in [True,False]:
        compare("staggered-grid",[lat,lon,r,active],geo.izgara_noktalari(lat,lon,r,active))
        compare("expand-grid",[areas,active],geo.izgara_genislet(areas,active))
    root=geo.kok_seviye(areas)
    compare("root-zoom",areas,root)
    tiles=geo.kok_kareleri(areas,root)
    compare("root-tiles",[areas,root],tiles)
    if tiles: compare("split-tile",tiles[0],geo.kare_bol(tiles[0]))
    for width in [1.0,2.5]:
        compare("fixed-grid",[areas,width],geo.sabit_izgara_hucreleri(areas,width))
        compare("estimate-searches",[areas,7,width],geo.arama_sayisi_tahmini(areas,7,width))
compare("fixed-grid",[[],1],[])
compare("estimate-searches",[[],3,1],0)

def way(points,role="outer"):
    return {"type":"way","role":role,"geometry":[{"lat":a,"lon":b} for a,b in points]}
def relation(name,members):
    return {"type":"relation","tags":{"name":name,"admin_level":"10"},"members":members}
fixture={"elements":[
    relation("Büyük", [way([(37,37),(37,37.04)]),way([(37.04,37.04),(37,37.04)]),way([(37.04,37),(37.04,37.04)]),way([(37.04,37),(37,37)])]),
    relation("Küçük", [way([(37.01,37.01),(37.01,37.02),(37.02,37.02),(37.02,37.01),(37.01,37.01)])]),
    relation("Açık", [way([(37,37),(37,37.1)])]),
    {"type":"node","tags":{"name":"Yakın","place":"suburb"},"lat":37.05,"lon":37.05},
    {"type":"node","tags":{"name":"Elenecek","place":"city"},"lat":37.0,"lon":37.0},
]}
boundaries=geo.sinirlari_isle(fixture)
compare("boundaries",fixture,boundaries)
config.SINIRLAR=boundaries
for lat,lon in [(37.015,37.015),(37.03,37.03),(37.05,37.05),(38,38),(37,37),(37.04,37.04)]+[(rng.uniform(36.99,37.06),rng.uniform(36.99,37.06)) for _ in range(30)]:
    compare("neighborhood",[lat,lon,boundaries],geo._sinirdan_mahalle(lat,lon))
print(f"{count} grid/boundary parity cases passed")
