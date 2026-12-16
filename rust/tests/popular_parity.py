"""Compare complete HTML against legacy rendering on synthetic datasets."""
import datetime
import json
import pathlib
import subprocess
import sys
import random
ROOT=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from local_radar import classify,render
binary=pathlib.Path(sys.argv[1]).resolve()
rng=random.Random(20261216)
today=datetime.date.today().strftime("%d.%m.%Y")
cases=0
for size in [0,4,5,11,12,25,60,120]:
    for city in ["Nizip","İstanbul","Antalya"]:
        items=[]
        for i in range(size):
            name=("Starbucks" if i%9==0 else "Kebap Beyran" if i%7==0 else f"Örnek <&> {i}")+f" - Şube {i}"
            items.append({"n":name,"t":"Lahmacun · Baklava","p":str(rng.choice([3.3,3.8,3.9,4.0,4.4,4.7,4.9])).replace(".",","),"y":rng.randint(0,3000),"u":int(i%13==0),"S":classify.POPULER_KATEGORILER[i%len(classify.POPULER_KATEGORILER)],"l":f"https://example.invalid/{i}"})
        guide={"I":items}
        expected=render.populer_sayfa(guide,"guide.html",city,"Test")
        actual=json.loads(subprocess.check_output([str(binary),"popular-html"],input=json.dumps({"guide":guide,"filename":"guide.html","city":city,"date":today,"parent":"Test"}),encoding="utf-8"))
        if actual != expected:
            if actual is None or expected is None:
                raise AssertionError((size,city,"one result is None"))
            index=next((i for i,(a,b) in enumerate(zip(actual,expected)) if a!=b),min(len(actual),len(expected)))
            raise AssertionError((size,city,index,len(actual),len(expected),repr(actual[max(0,index-50):index+100]),repr(expected[max(0,index-50):index+100])))
        cases+=1
print(f"{cases} complete popular HTML parity cases passed")
