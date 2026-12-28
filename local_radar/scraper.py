# -*- coding: utf-8 -*-
"""Local Radar — Playwright tabanlı Google Haritalar tarayıcı, seçiciler ve defter yönetimi."""
import collections
import json
import random
import threading
import time
import urllib.parse

from . import config, scan_state
from .geo import (
    ZOOM_MAKS,
    _dis_orani,
    _kare_alanla_kesisir,
    arama_sayisi_tahmini,
    kare_bol,
    kok_kareleri,
    kok_seviye,
    sabit_izgara_hucreleri,
    tile_hucre,
)
from .text import fold

# ==================== DAYANIKLI JS SEÇİCİLER ====================
JS_KARTLAR = """() => {
  const SECICILER = [
    'a.hfpxzc',
    'a[href*="/maps/place/"]',
    'div[role="feed"] a[aria-label]',
    'div[role="article"] a[href]',
  ];
  let linkler = [];
  let kullanilan = '';
  for (const s of SECICILER) {
    const n = document.querySelectorAll(s);
    if (n.length > 0) { linkler = n; kullanilan = s; break; }
  }
  if (!linkler.length) return [];
  if (!window.__gezi_log) {
    console.log('[gezi] Çalışan kart seçici:', kullanilan, '(', linkler.length, 'kart)');
    window.__gezi_log = true;
  }
  return Array.from(linkler).map(a => {
    const kart = a.closest('div[role="article"]')
              || a.closest('div[jsaction]')
              || a.parentElement;
    const y = kart ? (kart.querySelector('span[role="img"]')
                   || kart.querySelector('[aria-label*="yıldız"]')
                   || kart.querySelector('[aria-label*="stars"]')) : null;
    return {
      link: a.href,
      ad: a.getAttribute('aria-label') || a.textContent?.trim() || '',
      metin: kart ? kart.innerText : '',
      yildiz: y ? (y.getAttribute('aria-label') || '') : ''
    };
  }).filter(x => x.link && x.link.includes('/maps/place/'));
}"""

JS_SAYI = """() => {
  for (const s of ['a.hfpxzc', 'a[href*="/maps/place/"]', 'div[role="article"] a[href]']) {
    const n = document.querySelectorAll(s).length;
    if (n > 0) return n;
  }
  return 0;
}"""

JS_KAYDIR = """() => {
  const FEED = ['div[role="feed"]', 'div[aria-label*="Sonuçlar"]',
                'div[aria-label*="Results"]', 'div[jsaction*="scroll"]'];
  for (const s of FEED) {
    const f = document.querySelector(s);
    if (f && f.scrollHeight > f.clientHeight) { f.scrollBy(0, f.scrollHeight); return; }
  }
  const enBuyuk = [...document.querySelectorAll('div')]
    .filter(d => d.scrollHeight > d.clientHeight + 200)
    .sort((a, b) => b.scrollHeight - a.scrollHeight)[0];
  if (enBuyuk) enBuyuk.scrollBy(0, enBuyuk.scrollHeight);
}"""

JS_SON = """() => {
  const FEED = ['div[role="feed"]', 'div[aria-label*="Sonuçlar"]',
                'div[aria-label*="Results"]'];
  for (const s of FEED) {
    const f = document.querySelector(s);
    if (f) return f.innerText.slice(-400);
  }
  const enBuyuk = [...document.querySelectorAll('div')]
    .filter(d => d.scrollHeight > d.clientHeight + 200)
    .sort((a, b) => b.scrollHeight - a.scrollHeight)[0];
  return enBuyuk ? enBuyuk.innerText.slice(-400) : '';
}"""

ENGEL_IPUCU = (
    "unusual traffic", "olağan dışı trafik", "robot olmadığınız",
    "not a robot", "before you continue", "recaptcha", "captcha",
)


def detay_topla(sayfa, link):
    sayfa.goto(link, wait_until="domcontentloaded")
    sayfa.wait_for_selector("h1", timeout=10000)
    time.sleep(1.5)

    def metin(secici, nitelik="aria-label"):
        try:
            el = sayfa.query_selector(secici)
            return (el.get_attribute(nitelik) or "").strip() if el else ""
        except Exception:
            return ""
    return {
        "Telefon": metin('button[data-item-id^="phone"]'),
        "Web": metin('a[data-item-id="authority"]', "href"),
        "Adres2": metin('button[data-item-id="address"]'),
    }


def engel_var_mi(page):
    try:
        govde = page.evaluate("() => document.body ? document.body.innerText.slice(0, 3000) : ''") or ""
        metin = ((page.title() or "") + " " + govde).lower()
        if any(ip in metin for ip in ENGEL_IPUCU):
            return True
        dom_bos = page.evaluate("""() => {
            return document.querySelectorAll('a[href*="/maps/"], div[role="feed"]').length === 0
                   && document.body && document.body.innerText.length < 100;
        }""")
        return bool(dom_bos)
    except Exception:
        return False


def _calisan_secici_kaydet(rapor):
    try:
        kayit = {
            "tarih": time.strftime("%Y-%m-%d %H:%M"),
            "feed": rapor.get("feed"),
            "kart": rapor.get("kart"),
            "yildiz": rapor.get("yildiz"),
        }
        config._atomik_json(config.SECICI_DOSYASI, kayit, indent=2)
    except Exception:
        pass


def google_yapisi_saglikli_mi(sayfa):
    try:
        rapor = sayfa.evaluate("""() => {
            const FEED = ['div[role="feed"]', 'div[aria-label*="Sonuçlar"]',
                          'div[aria-label*="Results"]', 'div[jsaction*="scroll"]'];
            const KART = ['a.hfpxzc', 'a[href*="/maps/place/"]',
                          'div[role="feed"] a[aria-label]', 'div[role="article"] a[href]'];
            const YILDIZ = ['span[role="img"]', '[aria-label*="yıldız"]', '[aria-label*="stars"]'];

            const rapor = {feed: null, kart: null, yildiz: null, toplam_kart: 0};
            for (const s of FEED) {
                const el = document.querySelector(s);
                if (el) { rapor.feed = s; break; }
            }
            for (const s of KART) {
                const n = document.querySelectorAll(s).length;
                if (n > 0) { rapor.kart = s; rapor.toplam_kart = n; break; }
            }
            for (const s of YILDIZ) {
                if (document.querySelector(s)) { rapor.yildiz = s; break; }
            }
            return rapor;
        }""")
    except Exception as e:
        config.LOG(f"   Health check failed: {e}")
        return None

    if not rapor.get("kart"):
        config.LOG("⚠️  WARNING: Google Maps card selector not found!")
        config.LOG(f"   Feed selector: {rapor.get('feed')}")
        config.LOG(f"   Star selector: {rapor.get('yildiz')}")
        try:
            zaman = int(time.time())
            sayfa.screenshot(path=f"{config.DOSYA_TANI}_{zaman}.png")
            with open(f"{config.DOSYA_TANI}_{zaman}.html", "w", encoding="utf-8") as f:
                f.write(sayfa.content())
            config.LOG(f"   Diagnostic files saved: {config.DOSYA_TANI}_{zaman}.png / {config.DOSYA_TANI}_{zaman}.html")
        except Exception:
            pass
        return rapor

    _calisan_secici_kaydet(rapor)
    return rapor


def kaydir_ve_topla(page, durdur=lambda: False, hucre=None, on_batch=None):
    toplanan, hareketsiz = {}, 0

    def collect():
        fresh = []
        for card in page.evaluate(JS_KARTLAR):
            key = scan_state.observation(card)
            if key not in toplanan:
                fresh.append(card)
                toplanan[key] = card
        if fresh and on_batch:
            on_batch(fresh)
        return fresh

    if not config.HIZLI_KAYDIRMA:
        for _ in range(40):
            if durdur():
                break
            collect()
            onceki = len(toplanan)
            page.evaluate(JS_KAYDIR)
            time.sleep(1.5)
            collect()
            hareketsiz = hareketsiz + 1 if len(toplanan) == onceki else 0
            if hareketsiz >= 3:
                break
        return toplanan.values()

    try:
        feed_ok = page.evaluate("""() => {
            const FEED = ['div[role="feed"]', 'div[aria-label*="Sonuçlar"]',
                          'div[aria-label*="Results"]', 'div[jsaction*="scroll"]'];
            for (const s of FEED) if (document.querySelector(s)) return true;
            return [...document.querySelectorAll('div')]
                     .some(d => d.scrollHeight > d.clientHeight + 200);
        }""")
        if not feed_ok:
            config.LOG("   ⚠️  No scrollable feed found.")
    except Exception:
        pass

    for _ in range(80):
        if durdur():
            break
        yeniler = collect()
        hareketsiz = 0 if yeniler else hareketsiz + 1
        if hareketsiz >= 2:
            break
        try:
            son = fold(page.evaluate(JS_SON) or "")
        except Exception:
            son = ""
        if any(x in son for x in config.SON_ISARETLERI):
            break
        if hucre and len(yeniler) >= 8 and len(toplanan) >= 20 and _dis_orani(yeniler, hucre) >= config.ALAN_DISI_ORAN:
            break
        onceki_dom = page.evaluate(JS_SAYI)
        page.evaluate(JS_KAYDIR)
        for _ in range(10):
            time.sleep(0.3)
            if page.evaluate(JS_SAYI) > onceki_dom:
                break
    return toplanan.values()


def cerez_gec(page):
    for yazi in ("Tümünü kabul et", "Accept all", "Kabul et"):
        try:
            el = page.query_selector(f'button:has-text("{yazi}")')
            if el:
                el.click(timeout=2000)
                time.sleep(0.5)
                return
        except Exception:
            pass


def doygun_mu(kartlar, hucre):
    if len(kartlar) < config.DOLU_ESIK:
        return False
    return _dis_orani(kartlar, hucre) <= 0.3


def arama_yap(sayfa, url, hucre, durdur, on_batch=None):
    sayfa.goto(url, wait_until="domcontentloaded")
    if "consent" in (getattr(sayfa, "url", "") or ""):
        cerez_gec(sayfa)

    sayfa.wait_for_selector(
        'div[role="feed"], div[aria-label*="Sonuçlar"], div[aria-label*="Results"], '
        'a[href*="/maps/place/"]',
        timeout=10000,
    )

    if config.HIZLI_KAYDIRMA:
        try:
            sayfa.wait_for_selector(
                'a.hfpxzc, a[href*="/maps/place/"], div[role="article"] a[href]',
                timeout=4000,
            )
        except Exception:
            pass
    else:
        time.sleep(2)

    rapor = google_yapisi_saglikli_mi(sayfa)
    if not rapor:
        raise RuntimeError("Search health check failed.")
    cards = list(kaydir_ve_topla(sayfa, durdur, hucre, on_batch)) if rapor.get("kart") else []
    if not cards and not durdur():
        # A missing selector or unexpected page is not a confirmed empty feed.
        lines = {fold(line.strip().rstrip(".")) for line in (sayfa.evaluate(JS_SON) or "").splitlines()}
        if engel_var_mi(sayfa) or not lines.intersection({"sonuc bulunamadi", "no results found"}):
            raise RuntimeError("Empty search could not be confirmed.")
    return cards


def _hucre_anahtari(kat, yer, alanli):
    # Include the fixed cell's actual geometry, not only its ordinal.
    return json.dumps([kat, bool(alanli), yer], ensure_ascii=False, separators=(",", ":"))


def _kelime_verimi_guncelle(verim, tekil):
    kayit = config._json_oku(config.VERIM_DOSYASI, {})
    bugun = time.strftime("%Y-%m-%d")
    for kat, v in verim.items():
        e = kayit.setdefault(kat, {"arama": 0, "tekil": 0, "son": bugun})
        e["arama"] += v[0]
        e["tekil"] += tekil.get(kat, 0)
        e["son"] = bugun
    config._json_yaz(config.VERIM_DOSYASI, kayit)


def _verimsiz_kelimeler(kategoriler):
    kayit = config._json_oku(config.VERIM_DOSYASI, {})
    cikar = []
    for k in kategoriler:
        e = kayit.get(k)
        if e and e["arama"] >= config.YOKLAMA_ESIK_ARAMA and e["tekil"] == 0:
            cikar.append(k)
    return cikar


def tarama_oturumu(ayar, devam, filters=None):
    kategoriler = list(dict.fromkeys(ayar["kategoriler"]))
    if config.VERIMSIZ_ATLA:
        atlanan = set(_verimsiz_kelimeler(kategoriler))
        kategoriler = [k for k in kategoriler if k not in atlanan]
    return scan_state.journal(ayar, kategoriler, devam, filters)


def tara(ayar, ilerleme=lambda i, n, m: print(f"[{i}/{n}] {m}"), durdur=lambda: False,
         ekranda_goster=None, devam=False, *, oturum=None):
    if oturum is None:
        with tarama_oturumu(ayar, devam) as session:
            return tara(ayar, ilerleme, durdur, ekranda_goster, devam, oturum=session)
    if ekranda_goster is None:
        ekranda_goster = config.EKRANDA_GOSTER

    tum, bitenler, verim = oturum.cards, oturum.done, {}
    kategoriler = oturum.keywords
    if bitenler or tum:
        config.LOG(f"Restored {len(bitenler)} completed searches and {len(tum)} cards.")

    kilit = threading.Lock()
    alanlar = ayar.get("alanlar")
    bolme = bool(ayar.get("bolme", True))
    sabit_izgara = bool(ayar.get("sabit_izgara", config.SABIT_IZGARA))
    try:
        hucre_km = float(ayar.get("hucre_km", config.HUCRE_KM) or config.HUCRE_KM)
    except (TypeError, ValueError):
        hucre_km = config.HUCRE_KM
    if hucre_km <= 0:
        hucre_km = config.HUCRE_KM

    gorevler = collections.deque()
    gorunen_gorev = set()
    if alanlar and sabit_izgara:
        hucreler = sabit_izgara_hucreleri(alanlar, hucre_km)
        kesin = arama_sayisi_tahmini(alanlar, len(kategoriler), hucre_km)
        config.LOG(f"Fixed grid enabled: {len(hucreler)} cells to scan (exact search count: {kesin}).")
        for i, hucre in enumerate(hucreler):
            hedef = ("sabit", i, hucre)
            for k in kategoriler:
                gorevler.append((k, hedef))
                gorunen_gorev.add((k, hedef))
    elif alanlar:
        t0 = kok_seviye(alanlar)
        kokler = kok_kareleri(alanlar, t0)
        config.LOG(f"Area will be scanned with {len(kokler)} root tiles (overlapping neighborhoods scanned once).")
        for tid in kokler:
            for k in kategoriler:
                gorevler.append((k, tid))
                gorunen_gorev.add((k, tid))
    else:
        for b in dict.fromkeys(ayar["bolgeler"]):
            for k in kategoriler:
                gorevler.append((k, b))

    durum = {"i": 0, "aktif": 0, "bolunen": 0, "hata": None, "eksik": 0}

    def bol(kat, tid):
        for ch in kare_bol(tid):
            if (kat, ch) not in gorunen_gorev and _kare_alanla_kesisir(ch, alanlar):
                gorunen_gorev.add((kat, ch))
                gorevler.append((kat, ch))
        durum["bolunen"] += 1

    # Reconstruct the dynamic frontier before opening a browser. A completed
    # dense parent may still have unfinished children, even several levels down.
    bekleyen = collections.deque()
    restored = 0
    while gorevler:
        kat, hedef = gorevler.popleft()
        key = _hucre_anahtari(kat, hedef, bool(alanlar))
        if key not in bitenler:
            bekleyen.append((kat, hedef))
            continue
        restored += 1
        if bitenler[key]:
            bol(kat, hedef)
    gorevler = bekleyen
    if restored != len(bitenler) or (oturum.cached and gorevler):
        raise RuntimeError("Checkpoint does not match the search plan.")
    if not gorevler and not bitenler:
        raise RuntimeError("No search cells. Existing results preserved.")
    if not gorevler or durdur():
        oturum.complete = not gorevler
        return tum

    def isci(no):
        from playwright.sync_api import sync_playwright
        ust_uste_hata = 0
        with sync_playwright() as p:
            try:
                tarayici = p.chromium.launch(channel="msedge", headless=not ekranda_goster)
            except Exception:
                tarayici = p.chromium.launch(headless=not ekranda_goster)
            try:
                baglam = tarayici.new_context(locale="tr-TR", viewport={"width": 1400, "height": 1000})
                if config.HIZLI_YUKLEME:
                    def engelle(rota):
                        try:
                            if rota.request.resource_type in ("image", "media", "font"):
                                rota.abort()
                            else:
                                rota.continue_()
                        except Exception:
                            pass
                    try:
                        baglam.route("**/*", engelle)
                    except Exception:
                        pass
                sayfa = baglam.new_page()
                if config.PARALEL > 1:
                    time.sleep(random.uniform(0, 2.0))
                sayfa.goto("https://www.google.com/maps?hl=tr", wait_until="domcontentloaded")
                cerez_gec(sayfa)

                if config.PARALEL > 1:
                    time.sleep(1)
                    if engel_var_mi(sayfa):
                        config.LOG(f"   ⚠️  Worker {no+1}: Google block detected on homepage!")
                        with kilit:
                            durum["hata"] = ("Google is blocking requests (CAPTCHA). "
                                             "Reduce parallel count to 1 and try again.")
                        return

                while True:
                    if durdur() or durum["hata"]:
                        break
                    with kilit:
                        if not gorevler:
                            bitti = durum["aktif"] == 0
                            gorev = None
                        else:
                            gorev = gorevler.popleft()
                            durum["aktif"] += 1
                    if gorev is None:
                        if bitti:
                            break
                        time.sleep(0.5)
                        continue
                    kat, hedef = gorev
                    try:
                        if alanlar and hedef[0] == "sabit":
                            yer = hedef[2]
                        else:
                            yer = tile_hucre(*hedef) if alanlar else hedef
                        anahtar = _hucre_anahtari(kat, hedef, bool(alanlar))
                        with kilit:
                            durum["i"] += 1
                            sira, kalan, top_tum = durum["i"], len(gorevler), len(tum)
                        if alanlar:
                            sorgu = kat
                            url = ("https://www.google.com/maps/search/" + urllib.parse.quote_plus(kat)
                                   + f"/@{yer[0]},{yer[1]},{yer[3]}z?hl=tr")
                        else:
                            sorgu = f"{kat} {yer}"
                            url = "https://www.google.com/maps/search/" + sorgu.replace(" ", "+") + "?hl=tr"
                        ilerleme(sira, sira + kalan, f"Searching: {sorgu}  (total {top_tum} places)")
                        started = time.monotonic()
                        label = f"search={sira} worker={no+1} target={anahtar}"
                        config.LOG(f"SEARCH_START {label}")
                        yeni = 0

                        def save_partial(batch):
                            nonlocal yeni
                            with kilit:
                                try:
                                    yeni += oturum.record(kat, batch)
                                except Exception:
                                    durum["hata"] = "Cannot save scan progress. Check the local storage."
                                    raise

                        try:
                            kartlar = arama_yap(sayfa, url, yer if alanlar else None, durdur, save_partial)
                            ust_uste_hata = 0
                        except Exception as exc:
                            with kilit:
                                if durum["hata"]:
                                    return
                                durum["eksik"] += 1
                            ust_uste_hata += 1
                            config.LOG(f"SEARCH_INCOMPLETE {label} seconds={time.monotonic()-started:.2f} "
                                       f"error={type(exc).__name__}. Resume to retry.")
                            if not bitenler and ust_uste_hata == 1 and not engel_var_mi(sayfa):
                                try:
                                    sayfa.screenshot(path=f"{config.DOSYA_TANI}.png")
                                    with open(f"{config.DOSYA_TANI}.html", "w", encoding="utf-8") as _f:
                                        _f.write(sayfa.content())
                                    config.LOG(
                                        f"WARNING: First search returned no results. Google structure may have changed. "
                                        f"{config.DOSYA_TANI}.png and {config.DOSYA_TANI}.html saved."
                                    )
                                except Exception:
                                    pass
                            if ust_uste_hata >= 3 and engel_var_mi(sayfa):
                                try:
                                    sayfa.screenshot(path=config.DOSYA_TARAMA_HATA)
                                except Exception:
                                    pass
                                with kilit:
                                    durum["hata"] = ("Google appears to be blocking requests (CAPTCHA). Data saved; "
                                                     "wait a bit and resume with 'Resume incomplete scan'.")
                            continue
                        if durdur():
                            save_partial(kartlar)
                            config.LOG(f"SEARCH_PAUSED {label} seconds={time.monotonic()-started:.2f} "
                                       f"found={len(kartlar)} new={yeni}")
                            break
                        doygun = bool(alanlar) and not sabit_izgara and bolme and doygun_mu(kartlar, yer)
                        with kilit:
                            split = doygun and hedef[0] + 2 <= ZOOM_MAKS and len(gorevler) < config.MAKS_YIGIN
                            yeni += oturum.record(kat, kartlar, anahtar, split)
                            if split:
                                bol(kat, hedef)
                            v = verim.setdefault(kat, [0, 0, 0, 0])
                            v[0] += 1
                            v[1] += len(kartlar)
                            v[2] += yeni
                            v[3] = max(v[3], len(kartlar))
                        config.LOG(f"SEARCH_COMPLETE {label} seconds={time.monotonic()-started:.2f} "
                                   f"found={len(kartlar)} new={yeni} split={str(split).lower()}")
                        time.sleep(random.uniform(0.7, 1.5) if config.HIZLI_KAYDIRMA else 2)
                    finally:
                        with kilit:
                            durum["aktif"] -= 1
            finally:
                try:
                    tarayici.close()
                except Exception:
                    pass

    def guarded_worker(no):
        try:
            isci(no)
        except Exception as exc:
            with kilit:
                durum["hata"] = f"Scan worker failed ({type(exc).__name__}): {exc}"

    n_isci = max(1, min(int(config.PARALEL), len(gorevler)))
    if n_isci == 1:
        guarded_worker(0)
    else:
        config.LOG(f"{n_isci} browsers running in parallel (Google block risk slightly higher).")
        workers = [threading.Thread(target=guarded_worker, args=(i,), daemon=True) for i in range(n_isci)]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join()

    if durum["hata"]:
        raise RuntimeError(durum["hata"])
    if durum["eksik"]:
        raise RuntimeError(f"{durum['eksik']} incomplete searches. Resume to retry.")
    if durdur() or gorevler or durum["i"] + restored != len(bitenler):
        return tum
    oturum.complete = True
    if durum["bolunen"]:
        config.LOG(f"{durum['bolunen']} dense cells automatically split.")

    tekil = {}
    for k in tum.values():
        b = k.get("_b", [])
        if len(b) == 1:
            tekil[b[0]] = tekil.get(b[0], 0) + 1
    satirlar = [
        f"{k:<22} search:{v[0]:>3}  found:{v[1]:>5}  new:{v[2]:>5}  max cards:{v[3]:>4}  "
        f"unique to this keyword:{tekil.get(k, 0):>4}"
        for k, v in verim.items()
    ]
    gereksiz = [k for k, v in verim.items() if v[0] >= config.YOKLAMA_ESIK_ARAMA and tekil.get(k, 0) == 0]
    if gereksiz:
        satirlar.append("")
        satirlar.append("Keywords that found nothing unique in this scan (can be removed): " + ", ".join(gereksiz))
    try:
        with open(config.DOSYA_VERIM_RAPOR, "w", encoding="utf-8") as f:
            f.write("\n".join(satirlar))
    except Exception:
        pass
    _kelime_verimi_guncelle(verim, tekil)

    return tum
