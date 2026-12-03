# -*- coding: utf-8 -*-
"""Local Radar — Playwright tabanlı Google Haritalar tarayıcı, seçiciler ve defter yönetimi."""
import collections
import json
import os
import random
import threading
import time
import urllib.parse

from . import config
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


def kaydir_ve_topla(page, durdur=lambda: False, hucre=None):
    toplanan, hareketsiz = {}, 0
    if not config.HIZLI_KAYDIRMA:
        for _ in range(40):
            if durdur():
                break
            for k in page.evaluate(JS_KARTLAR):
                toplanan[k["link"]] = k
            onceki = len(toplanan)
            page.evaluate(JS_KAYDIR)
            time.sleep(1.5)
            for k in page.evaluate(JS_KARTLAR):
                toplanan[k["link"]] = k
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
        yeniler = []
        for k in page.evaluate(JS_KARTLAR):
            if k["link"] not in toplanan:
                toplanan[k["link"]] = k
                yeniler.append(k)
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


def arama_yap(sayfa, url, hucre, durdur):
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
    if rapor and not rapor.get("kart"):
        config.LOG("   ⚠️  No cards found in this search (Google structure may have changed).")
        return []

    return list(kaydir_ve_topla(sayfa, durdur, hucre))


def _hucre_anahtari(kat, yer, alanli):
    if alanli and isinstance(yer, tuple) and yer and yer[0] == "sabit":
        return f"{kat}|s{yer[1]}"
    if alanli:
        return f"{kat}|k{yer[0]}/{yer[1]}/{yer[2]}"
    return f"{kat}|{yer}"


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


def tara(ayar, ilerleme=lambda i, n, m: print(f"[{i}/{n}] {m}"), durdur=lambda: False,
         ekranda_goster=None, devam=False):
    from playwright.sync_api import sync_playwright

    if ekranda_goster is None:
        ekranda_goster = config.EKRANDA_GOSTER

    config.json_eskileri_tasi()
    ara_yolu = f"{config.DOSYA_ARA_KAYIT_PREFIX}{ayar['dosya']}.json"
    tum, bitenler, verim = {}, set(), {}
    if devam and os.path.exists(ara_yolu):
        veri = config._json_oku(ara_yolu, {})
        tum, bitenler = veri.get("tum", {}), set(veri.get("biten", []))
        if tum:
            config.LOG(f"Resume file found: {len(bitenler)} searches will be skipped, {len(tum)} places ready.")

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
    kategoriler = list(ayar["kategoriler"])
    if config.VERIMSIZ_ATLA:
        atlanan = _verimsiz_kelimeler(kategoriler)
        if atlanan:
            kategoriler = [k for k in kategoriler if k not in atlanan]
            config.LOG(f"{len(atlanan)} inefficient keywords skipped: {', '.join(atlanan)}")

    defter = config._json_oku(config.DEFTER, {})
    bugun = time.strftime("%Y-%m-%d")
    havuz_kartlari = config._json_oku(config.HAM_HAVUZ, {})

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
        for b in ayar["bolgeler"]:
            for k in kategoriler:
                gorevler.append((k, b))

    durum = {"i": 0, "aktif": 0, "atlanan": 0, "bolunen": 0, "hata": None}

    def kaydet():
        config._json_yaz(ara_yolu, {"tum": tum, "biten": sorted(bitenler)})

    def bol(kat, tid):
        with kilit:
            if (not sabit_izgara) and bolme and alanlar and tid[0] + 2 <= ZOOM_MAKS and len(gorevler) < config.MAKS_YIGIN:
                for ch in kare_bol(tid):
                    if (kat, ch) not in gorunen_gorev and _kare_alanla_kesisir(ch, alanlar):
                        gorunen_gorev.add((kat, ch))
                        gorevler.append((kat, ch))
                durum["bolunen"] += 1

    def isci(no):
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
                    if alanlar and isinstance(hedef, tuple) and hedef and hedef[0] == "sabit":
                        yer = hedef[2]
                    else:
                        yer = tile_hucre(*hedef) if alanlar else hedef
                    try:
                        anahtar = _hucre_anahtari(kat, hedef, bool(alanlar))
                        with kilit:
                            eski = defter.get(anahtar)
                            zaten_bitti = anahtar in bitenler
                        if zaten_bitti:
                            continue
                        if eski and eski.get("bitti"):
                            if devam or (config.TEKRAR_ONLEME_GUN > 0 and config._gun_farki(eski.get("t", "")) <= config.TEKRAR_ONLEME_GUN):
                                with kilit:
                                    durum["atlanan"] += 1
                                    bitenler.add(anahtar)
                                continue
                        if config.TEKRAR_ONLEME_GUN > 0 and eski and config._gun_farki(eski.get("t", "")) <= config.TEKRAR_ONLEME_GUN:
                            with kilit:
                                durum["atlanan"] += 1
                            if eski.get("d") and alanlar and not sabit_izgara:
                                bol(kat, hedef)
                            continue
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
                        try:
                            kartlar = arama_yap(sayfa, url, yer if alanlar else None, durdur)
                            ust_uste_hata = 0
                        except Exception:
                            ust_uste_hata += 1
                            config.LOG("   (search failed, skipping)")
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
                        doygun = bool(alanlar) and (not sabit_izgara) and doygun_mu(kartlar, yer)
                        with kilit:
                            yeni = 0
                            for k in kartlar:
                                c = tum.get(k["link"])
                                if c is None:
                                    k["_b"] = [kat]
                                    tum[k["link"]] = k
                                    yeni += 1
                                elif kat not in c.setdefault("_b", []):
                                    c["_b"].append(kat)
                            v = verim.setdefault(kat, [0, 0, 0, 0])
                            v[0] += 1
                            v[1] += len(kartlar)
                            v[2] += yeni
                            v[3] = max(v[3], len(kartlar))
                            bitenler.add(anahtar)
                            defter[anahtar] = {"t": bugun, "d": doygun, "bitti": True}
                            if len(bitenler) % config.ARA_KAYIT_SIKLIGI == 0:
                                kaydet()
                        config.LOG(f"   -> {len(kartlar)} places, {yeni} new" + ("  [dense: splitting]" if doygun else ""))
                        if doygun:
                            bol(kat, hedef)
                        time.sleep(random.uniform(0.7, 1.5) if config.HIZLI_KAYDIRMA else 2)
                    finally:
                        with kilit:
                            durum["aktif"] -= 1
            finally:
                try:
                    tarayici.close()
                except Exception:
                    pass

    n_isci = max(1, int(config.PARALEL))
    try:
        if n_isci == 1:
            isci(0)
        else:
            config.LOG(f"{n_isci} browsers running in parallel (Google block risk slightly higher).")
            diziler = [threading.Thread(target=isci, args=(i,), daemon=True) for i in range(n_isci)]
            for t in diziler:
                t.start()
            for t in diziler:
                t.join()
    finally:
        with kilit:
            kaydet()
        config._json_yaz(config.DEFTER, defter)

    if durum["atlanan"]:
        config.LOG(f"{durum['atlanan']} cells skipped (previously scanned).")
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

    if durum["hata"]:
        raise RuntimeError(durum["hata"])

    for link, k in tum.items():
        havuz_kartlari[link] = {
            "link": k["link"], "ad": k["ad"], "metin": k["metin"], "yildiz": k["yildiz"], "_g": bugun
        }
    havuz_kartlari = {l: c for l, c in havuz_kartlari.items() if config._gun_farki(c.get("_g", "")) <= 180}
    config._json_yaz(config.HAM_HAVUZ, havuz_kartlari)
    if config.TEKRAR_ONLEME_GUN > 0:
        for link, c in havuz_kartlari.items():
            if link not in tum and config._gun_farki(c.get("_g", "")) <= config.TEKRAR_ONLEME_GUN:
                tum[link] = c

    if not durdur() and os.path.exists(ara_yolu):
        try:
            os.remove(ara_yolu)
        except Exception:
            pass
    return tum
