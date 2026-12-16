"""Real Chromium DOM test against intercepted, synthetic local HTML.

No requests to Google or any other external page are allowed; the URL is
only used to exercise the existing hostname/path checks.
"""
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
scripts={n:(ROOT/"src"/"browser"/f"{n}.js").read_text(encoding="utf-8") for n in ["cards","scroll","check","details"]}
html="""<!doctype html><html><head><title>Yerel örnek</title></head><body>
<div role="feed" style="height:100px;width:400px;overflow:auto">
<div role="article"><a class="hfpxzc" href="/maps/place/fake" aria-label="Örnek Kafe">Kafe</a>
<span role="img" aria-label="4,7 yıldız 123"></span><p>Kafe · Cadde 12</p></div>
<div role="article"><a class="hfpxzc" href="/maps/place/other">Örnek Restoran</a>
<span aria-label="4.5 stars 67"></span></div><div style="height:600px"></div>
</div></body></html>"""
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True)
    context=browser.new_context(service_workers="block")
    page=context.new_page()
    served=[]
    def intercept(route):
        if route.request.url=="https://www.google.com/maps/search/local-fixture":
            served.append(route.request.url)
            route.fulfill(status=200,content_type="text/html; charset=utf-8",body=html)
        else:
            route.abort()
    context.route("**/*",intercept)
    page.goto("https://www.google.com/maps/search/local-fixture")
    def run(name):
        return page.evaluate("() => {"+scripts[name]+"}")
    assert run("check")=={"blocked":False}
    rows=run("cards")
    assert [r["ad"] for r in rows]==["Örnek Kafe","Örnek Restoran"]
    assert [r["yildiz"] for r in rows]==["4,7 yıldız 123","4.5 stars 67"]
    assert "Cadde 12" in rows[0]["metin"]
    assert rows[0]["link"]=="https://www.google.com/maps/place/fake"
    run("scroll")
    assert page.locator('[role="feed"]').evaluate("el=>el.scrollTop")>0
    page.evaluate("document.body.innerText='Before you continue'")
    assert run("check")=={"blocked":True}
    assert run("cards")==[]
    assert len(served)==1
    # Exercise the detail selector itself in the actual Chromium engine.
    page.set_content("""<h1>Örnek Mekân</h1>
      <button hidden data-item-id="phone:old" aria-label="Eski telefon">Old</button>
      <button data-item-id="phone:current" aria-label="Telefon: 555">Telefon</button>
      <a data-item-id="authority" href="https://example.invalid">Web</a>
      <button data-item-id="address" aria-label="Adres: Örnek Cd.">Adres</button>""")
    assert run("details")=={"recognized":True,"Telefon":"Telefon: 555","Web":"https://example.invalid","Adres2":"Adres: Örnek Cd."}
    page.evaluate("document.querySelector('[data-item-id=authority]').remove()")
    assert run("details")["Web"]==""
    page.locator("h1").evaluate("el=>el.hidden=true")
    assert not run("details")["recognized"]
    page.set_content("<h1>Örnek</h1><p>Alanlar yüklenmedi</p>")
    assert not run("details")["recognized"]
    context.close()
    browser.close()
print("Real Chromium DOM: card selectors, scroll, consent detection and empty state passed (synthetic fixture only)")
