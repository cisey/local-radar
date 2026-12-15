"""Offline Python/Rust parity for place identity, categories and coordinates."""
import json
import math
import pathlib
import random
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from local_radar import classify, geo

binary = pathlib.Path(sys.argv[1]).resolve()
count = 0
def compare(op, args, expected):
    global count
    actual = json.loads(subprocess.check_output(
        [str(binary), op, json.dumps(args, ensure_ascii=False)], encoding="utf-8"))
    if op == "distance":
        assert math.isclose(actual, expected, rel_tol=1e-10, abs_tol=1e-8), (args, expected, actual)
    else:
        assert actual == expected, (op, args, expected, actual)
    count += 1

for _, keywords in classify._YEMEK_ALT_KURAL:
    for keyword in keywords:
        for section in ["Restoran", "Alışveriş", "Diğer"]:
            compare("food-alt", [keyword, "", section], classify.yemek_alt({"Yer": keyword, "Tür": "", "Bölüm": section}))
for name, kind in [("Balık Evi","Restoran"), ("Balık Evi","Mobilya"), ("Deniz Ürünleri",""), ("Şampiyon Kokoreç","Kokoreççi"), ("Kahveci","Kafe")]:
    compare("food-alt", [name, kind, "Restoran"], classify.yemek_alt({"Yer":name,"Tür":kind,"Bölüm":"Restoran"}))
for kind in ["Evcil hayvan", "Mutfak ekipmanları", "İşletme yönetimi", "Kahve mağazası", "Şarküteri", "Organizasyon", ""]:
    compare("non-food", kind, classify.yemek_disi_mi(kind))
links = ["", "https://example.invalid/@37.01,37.79,15z", "!1s0x1:0x2", "!19sChIJabc-def",
         "!1s0x1:0x3!19sChIJabc", "!1s0xA:0xB", "!3d37.01!4d37.79", "!3d-10.50!4d-29.90", "!3d37!4d37.0", "!3d1.0!4d2.0!3d3.0!4d4.0"]
for link in links:
    compare("place-id", link, classify._yer_kimligi(link))
    coords = geo.koordinat(link)
    compare("coords", link, None if coords == (None, None) else list(coords))
rng = random.Random(20261216)
for _ in range(30):
    rows = [{"id": i, "l": rng.choice(links), "y": rng.choice([None, 0, 10, 20, 100])} for i in range(20)]
    compare("dedup", [rows, "y", "l"], classify._tekrarsiz(rows, "y", "l"))
for _ in range(100):
    a = [rng.uniform(-85, 85), rng.uniform(-180, 180)]
    b = [rng.uniform(-85, 85), rng.uniform(-180, 180)]
    compare("distance", [a, b], geo.mesafe_km(a,b))
    radius = rng.uniform(0.1, 50)
    compare("zoom", [radius, a[0]], geo.zoom_sec(radius,a[0]))
print(f"{count} places/geo parity cases passed")
