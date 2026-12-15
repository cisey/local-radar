"""Offline comparison against Python classification and threshold code."""
import json
import pathlib
import random
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from local_radar import classify

binary = pathlib.Path(sys.argv[1]).resolve()
def call(op, value):
    return json.loads(subprocess.check_output(
        [str(binary), op, json.dumps(value, ensure_ascii=False)], encoding="utf-8"))

count = 0
for _, _, keywords in classify._HAM_KURALLAR:
    for keyword in keywords:
        word = keyword.removeprefix("=")
        for args in [(word, "", ""), ("Örnek", word, ""), (word + " x", "Açık", "")]:
            assert call("classify", args) == list(classify.siniflandir(*args)), args
            count += 1
for args in [("Bilinmeyen", "", ""), ("Bilinmeyen", "", "₺"), ("Kale Cam", "Kebapçı", ""), ("Bilinmeyen", "Açık kahve", "₺")]:
    assert call("classify", args) == list(classify.siniflandir(*args)), args
    count += 1

rng = random.Random(20261216)
for _ in range(200):
    rating, reviews, minimum, unrated = rng.randint(0, 50) / 10, rng.randint(0, 10000), rng.randint(0, 500), rng.choice([False, False, True])
    w = max(minimum, 10)
    expected = 0.0 if unrated else round((reviews / (reviews + w)) * rating + (w / (reviews + w)) * 4.0, 3)
    assert call("score", [rating, reviews, minimum, unrated]) == expected
    count += 1

for _ in range(30):
    records = []
    for i in range(15):
        section, group, _ = rng.choice(classify._HAM_KURALLAR)
        records.append({"Yer": rng.choice(["İzmir", "Ankara", "Çeşme", "Ankara"]), "Bölüm": section, "Grup": group,
                        "Puan": rng.randint(0, 50) / 10, "Yorum Sayısı": rng.randint(0, 100),
                        "Güvenilir Skor": rng.randint(0, 5000) / 1000, "_puansiz": rng.choice([True, False]), "id": i})
    thresholds = {key: {"puan": rng.choice([0, 4.0]), "oy": rng.choice([0, 50]), "puansiz": rng.choice([True, False])}
                  for key in classify.VARSAYILAN_ESIKLER}
    fallback = {"puan": 3.5, "oy": 10, "puansiz": False}
    expected = classify.esik_uygula(records, fallback["puan"], fallback["oy"], thresholds)
    assert call("filter", {"records": records, "fallback": fallback, "thresholds": thresholds}) == expected
    count += 1
print(f"{count} domain parity cases passed")
