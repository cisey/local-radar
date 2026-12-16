"""Offline legacy adaptive-density decision parity and explicit safer review."""
import json
import math
import pathlib
import subprocess
import sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[2]))
from local_radar import geo, scraper, config
binary=pathlib.Path(sys.argv[1]).resolve()
areas=[(37.01,37.79,2.0,None)]
tile=geo.kok_kareleri(areas,geo.kok_seviye(areas))[0]
cell=geo.tile_hucre(*tile)
inside=f"!3d{cell[0]:.8f}!4d{cell[1]:.8f}"
outside="!3d42.00!4d44.00"
children=[c for c in geo.kare_bol(tile) if geo._kare_alanla_kesisir(c,areas)]
assert children
cases=[
    ([inside]*99,True,False,1,[]),
    ([inside]*100,True,False,1,[]),
    ([inside]*70+[outside]*30,True,False,1,[]),
    ([inside]*69+[outside]*31,True,False,1,[]),
    (["unknown"]*100,True,False,1,[]),
    ([inside]*100,False,False,1,[]),
    ([inside]*100,True,True,1,[]),
    ([inside]*100,True,False,config.MAKS_YIGIN,[]),
    ([inside]*100,True,False,1,children),
    ([inside]*100,True,False,config.MAKS_YIGIN-1,[]),
]
for links,enabled,fixed,count,existing in cases:
    req={"areas":areas,"tile":tile,"links":links,"subdivision_enabled":enabled,"fixed_grid":fixed,"task_count":count,"existing":existing}
    r=json.loads(subprocess.check_output([str(binary),"adaptive-review"],input=json.dumps(req),encoding="utf-8"))
    cards=[{"link":s} for s in links]
    saturated=scraper.doygun_mu(cards,cell)
    expected=[c for c in children if c not in existing] if saturated and enabled and not fixed and tile[0]+2<=geo.ZOOM_MAKS and count<config.MAKS_YIGIN else []
    assert r["legacy_saturated"]==saturated
    assert math.isclose(r["outside_ratio"],geo._dis_orani(cards,cell),abs_tol=1e-12)
    assert r["legacy_children"]==[list(c) for c in expected]
    safe=expected if any(geo.koordinat(s)[0] is not None for s in links) and count+len(expected)<=config.MAKS_YIGIN else []
    assert r["recommended_children"]==[list(c) for c in safe]
bad={**req,"tile":[22,0,0]}
assert subprocess.run([str(binary),"adaptive-review"],input=json.dumps(bad),encoding="utf-8",capture_output=True).returncode!=0
print(f"{len(cases)} legacy adaptive decision cases and conservative guard checks passed")
