# 📡 Local Radar

**Dil / Language:** [Türkçe](#tr) | [English](#en)

---

<a id="tr"></a>

## Türkçe

Local Radar, seçtiğiniz ilçe veya mahalle için **Google Haritalar’dan mekân verisi toplayan** bir masaüstü aracıdır. Mekân adı, kategori, puan, yorum sayısı, adres ve koordinat gibi alanları derler; kayıtları filtreler, yinelenenleri birleştirir ve farklı biçimlerde dışa aktarır. Etkileşimli HTML rehberi, bu verilerden üretilebilen çıktılardan biridir. Arayüzün dilini sağ üst köşeden Türkçe veya İngilizce olarak değiştirebilirsiniz.

### 🌐 Canlı rehberler

**Lezzet Atlası:** [https://cisey.github.io/yemek/](https://cisey.github.io/yemek/) · [GitHub deposu](https://github.com/cisey/yemek)

İl ve ilçe rehberleri, yakındaki yemek mekânları, “Neler yenir?”, Gizli Cevherler ve yol üstü mola önerileri tarayıcıdan açılır.

### ✨ Özellikler

- Leaflet ve OpenStreetMap ile etkileşimli harita, mobil uyumlu filtreler ve açık/koyu tema.
- Ad, mahalle, kategori, puan ve yorum sayısıyla arama; mekân kartından Google Haritalar’a geçiş.
- Konum ve ilçe sınırlarıyla eşleştirme, yinelenen kayıtları birleştirme ve elle mekân ekleme.
- Yarım kalan taramayı sürdürme, tamamlanmış bölgeleri atlama ve ilçe listesini sırayla işleyen Gece Taraması.
- HTML, CSV, XLSX, JSON ve KML çıktıları.

### 🚀 Kurulum ve ilk kullanım

Python 3.10+, Playwright, Openpyxl ve Shapely gerekir. Windows’ta kurulumdan sonra `run.bat` dosyasıyla da açabilirsiniz.

```bash
git clone https://github.com/cisey/local-radar.git
cd local-radar
pip install -r requirements.txt
playwright install chromium
python local_radar_gui.py
```

İl ve ilçe seçin, tarama modunu belirleyin ve **Başlat**’a tıklayın. Üretilen rehberler `output/` klasörüne kaydedilir.

### 🌙 Gece Taraması ve yayın

`gece_ilceler.txt` dosyasına her satıra bir ilçe yazın (örnek: `Hatay/Antakya`). Ardından `python gece_tarama.py` komutunu çalıştırıp **1**’i seçin. Menüden il verilerini birleştirme, şablonları eşitleme ve ilçe eşleştirme raporu alma işlemleri de yapılabilir. **8** yalnızca rapor verir; **9** önce yerel önizleme hazırlar ve yüklemeden önce onay ister.

Kişisel ayarlar için `ayarlar.ornek.json` dosyasını `ayarlar.json` adıyla kopyalayın. Bu dosyayı ve erişim bilgilerinizi Git’e eklemeyin.

**Canlı site adresi, yükleme hedefini kendiliğinden değiştirmez.** `gece_tarama.py` içindeki eski geçiş kuralı `cisey/LocalRadar` hedefini hâlâ eski `cisey/lezzet-atlasi` deposuna yönlendirir. Yeni depoya yüklemeden önce `ayarlar.json` içindeki `github_depo` ve `site_adresi` değerleriyle, mevcut yayın klasörünün Git adresini (alma ve gönderme) ve dal takibini kontrol edin.

### 📸 Ekran görüntüsü

![Local Radar masaüstü arayüzü](screenshot-gui.png)

### 📄 Kullanım ve lisans

Google Haritalar’ın ve diğer veri kaynaklarının kullanım koşullarına uyun. Local Radar, Google ile bağlantılı değildir. Proje [MIT lisansı](LICENSE) ile yayımlanır; bu lisans üçüncü taraf verilerinin kullanım koşullarını değiştirmez.

[↑ Dil seçimine dön](#-local-radar)

---

<a id="en"></a>

## English

Local Radar is a desktop tool for **collecting place data from Google Maps** for a selected district or neighborhood. It gathers fields such as place name, category, rating, review count, address, and coordinates, then filters, deduplicates, and exports the records. An interactive HTML guide is one of the available outputs.

**Available in Turkish and English** — switch language from the top-right dropdown.

### 🌐 Live Guides

Guides for all **81 Turkish provinces and 600+ districts**, built with this tool, are published here:

👉 **[https://cisey.github.io/yemek/](https://cisey.github.io/yemek/)** (repo: [cisey/yemek](https://github.com/cisey/yemek))

- 🗺️ Pick a province or district from an interactive Turkey map
- 📍 "Find my location" lists the best places near you, sortable by food type
- 📚 Every province has a merged **"All Districts"** guide and a **"What to eat?"** page
- 🧭 Nationwide discovery tools: Search, Hidden Gems, Signature Dishes, Walkable Clusters, Road-Trip Stops, Culinary DNA, and Neighborhood explorers

### ✨ Features

- 🗺️ **Interactive clustered map** — Leaflet + MarkerCluster + OpenStreetMap, no API key needed
- 🌗 **Dark & Light themes** — One-tap theme toggle (`☀️` / `🌙`), remembered in the browser
- 📱 **Mobile-first** — Responsive layout with collapsible filter drawer and tap-friendly cards
- 🌍 **Multi-language GUI** — Turkish and English desktop interface
- 🩹 **Self-healing scraper** — Resilient CSS selectors with multi-fallback and diagnostic snapshots
- 🧩 **Smart grid** — Auto-splits dense areas to get around Google's ~120 result limit
- 🔎 **Live filters** — Instant Turkish-aware search, district/neighborhood dropdowns, sort, min rating/review
- 🏷️ **Category tabs** — One-tap filtering by section (including Kebap, Pide, Kokoreç, Fish, Cafes, Desserts, Butcher)
- 📌 **Google Maps integration** — Click any place or map pin to open directly in Google Maps
- 💾 **Multiple export formats** — HTML, CSV, XLSX, JSON, KML (atomic writes prevent file corruption)
- 🔀 **Pool merging** — Multi-district scans accumulate into `pool.json`
- ▶️ **Resume support** — Interrupted scans continue where they stopped
- ➕ **Manual add** — Insert places Google missed
- 🌙 **Night Scan** — Queue dozens of districts and let them run unattended (see below)
- ⚡ **Skip scanned areas** — Cells already scanned in the last 60 days are not opened again

### 🧠 What It Does

1. **Location lookup** — Nominatim (OpenStreetMap) + administrative polygons resolve the district to coordinates
2. **Grid generation** — Slippy-map tiles divide the area into searchable cells
3. **Search** — Playwright navigates to each Google Maps search URL and scrolls the feed
4. **Extraction** — Parses name, rating, review count, category, price, address, and coordinates
5. **Filtering** — Removes permanently closed, out-of-area, non-food (in food mode), and low-review places
6. **Categorization** — Rule-based classifier with 200+ Turkish keywords
7. **Neighborhood detection** — OpenStreetMap boundaries (Overpass) + address parsing + Nominatim fallback
8. **Deduplication** — Google Place ID and name + coordinates merged automatically
9. **Export** — CSV, XLSX, JSON, KML, and standalone HTML rendered from clean templates (`templates/`)

### Lezzet Atlası publishing destination

The **live guide** is now at [https://cisey.github.io/yemek/](https://cisey.github.io/yemek/). This does not change where a Local Radar installation sends its results. The current legacy migration in `gece_tarama.py` still maps `cisey/LocalRadar` to the old `cisey/lezzet-atlasi` repository. Do not assume an existing installation has switched to `cisey/yemek`.

Before uploading to the new repository, verify `github_depo` and `site_adresi` in your own `ayarlar.json`, as well as the Git remote (fetch and push) and branch tracking of any existing publishing checkout.

### 🌙 Night Scan (batch mode)

Night Scan scans a whole list of districts one after another, overnight, with no one at the keyboard.

**1. Write your list** in `gece_ilceler.txt` (git-ignored personal file), one district per line:

```text
Hatay/Antakya
Gaziantep/Nizip:15
İzmir/Konak
```

`Province/District` is required. An optional `:km` sets the scan radius, and `@lat,lon` overrides the center.

**2. Run it** and choose **1**:

```bash
python gece_tarama.py
```

**What it does for each district**

- Scans the area, builds a local HTML preview under `output/`, and updates the province's **Schema v2 JSON** (`data/iller/<Province>.json`) in your GitHub Pages repo
- Rebuilds the province's merged **"All Districts"** dataset (the same place appears once) and pushes both district + merged updates in a single commit
- GitHub Actions (`site_derle.py` → `deploy-pages.yml`) automatically compiles all HTML guides, "What to eat?" pages, discovery pages, and SEO/sitemap and publishes them to GitHub Pages
- Resumes an interrupted district where it stopped
- Skips search cells scanned in the last 60 days (`TEKRAR_ONLEME_GUN`)
- If Google blocks the session, waits and retries instead of crashing
- Optionally sends Telegram notifications if configured in `ayarlar.json`

**Menu**

| Key | Action |
|-----|--------|
| 1 | Start the night scan |
| 2 | Run all updates (merged province JSONs + template sync) and upload |
| 3 | Rebuild every province's merged **"All Districts"** JSON dataset and upload |
| 4 | Sync HTML templates (`templates/`) to the Pages repo, build local preview HTMLs, and upload |
| 5 | Sync `populer.html` template and build local **"What to eat?"** (`populer/`) previews from `data/iller/*.json` |
| 6 | List provinces/districts that are still missing |
| 7 | Setup and tests (GitHub login, Telegram message, chat id) |
| 8 | **District assignment report** (read-only from `data/iller/*.json`; writes `ilce_rapor.txt`) |
| 9 | **Rebuild district guides** with true district assignment (local HTML preview first, pushes JSON after confirmation) |
| 0 | Exit |

The menu returns after every action, so you can run several steps in a row.

### 🧭 True district assignment

Google Maps results are searched in circles, so a district guide can also pick up places that really belong to a neighboring district. Local Radar fixes this by assigning every place to its real province and district from its **coordinates**, using administrative boundary polygons (`ilce_ata.py`, boundaries from geoBoundaries).

- Places within 250 m of a border go to the nearest district; places more than 1 km outside every district (foreign or bad coordinates) are quarantined and left out.
- Province "All Districts" guides and "What to eat?" pages use the real province/district.
- Menu **8** only reports; menu **9** rebuilds the district guides into `output/duzeltilmis` for review and uploads them only after you answer `e`.
- Guides that would end up with fewer than 20 places are left untouched.
- If the place found for a district name lies outside that district's border, the scan center is taken from the border instead.

### ⚙️ Personal settings (`ayarlar.json`)

Your own settings live in `ayarlar.json` (git-ignored). Copy `ayarlar.ornek.json` to `ayarlar.json` and edit: GitHub repo, site address, optional Analytics code, default province, stop time, parallel windows, `gercek_ilce_ata` (true district assignment, default on) and `tekrar_onleme_gun` (days to skip already-scanned cells; use `0` to force a rescan, then set it back to `60`).

Raw per-district scan files are kept in the `tarama_json/` folder to keep the main folder tidy.

**Tips**

- Keep `PARALEL_SAYISI = 1` unless your PC has plenty of RAM; two windows can overload weaker machines or trigger CAPTCHAs faster.
- Keep tokens (`telegram_ayar.json`, GitHub credentials) **out of the repo**. They are listed in `.gitignore`.

### 🌍 Languages

Local Radar GUI supports **Turkish** and **English**.

| Language | Description |
|----------|-------------|
| 🇹🇷 Türkçe | Şehir, ilçe, mahalle, kategori gibi alanlar Türkçe etiketlerle görünür. |
| 🇬🇧 English | All labels, buttons, and messages in English. |

**Switch language:** Use the dropdown in the top-right corner. The interface updates instantly, and your choice is saved.

**Adding a new language:**

1. Open `local_radar_gui.py`
2. Find the `METINLER` dictionary
3. Copy the `"en"` block and translate all values to your language
4. Rename the key (e.g. `"de"` for German) and add it to the language dropdown `values`

### 🚀 Quick Start

### Requirements

- Python 3.10 or newer
- Windows, Linux, or macOS
- Playwright (`playwright>=1.40`, Chromium or Edge)
- Openpyxl (`openpyxl>=3.1`, for Excel output)
- Shapely (`shapely>=2.0`, for coordinate-to-district polygon assignment)

### Installation

Open your terminal and run:

```bash
git clone https://github.com/cisey/local-radar.git
cd local-radar
pip install -r requirements.txt
playwright install chromium
python local_radar_gui.py
```

*(Optional editable package install for importing `local_radar` from external scripts: `pip install -e .`)*

### Quick Launch (Windows)

Double-click **`run.bat`** to launch the GUI without opening a terminal.

### First Scan

1. Open the GUI and select your language from the top-right dropdown
2. Type a City (e.g. Gaziantep) and a District (e.g. Şahinbey)
3. Choose a scan mode:
   - **Fast** — Food + Attractions (single pass)
   - **Normal** — Food + Attractions, smart-grid enabled (recommended)
   - **Food only** — Restaurants, kebap, kokoreç, cafes, bakeries, desserts, butcher
   - **Comprehensive** — Everything (may take hours)
   - **Fixed grid** — Custom cell size in km
4. Click **Start**

### 📂 Project Structure

```text
local-radar/
├── local_radar/             Modular core package (v2.0)
│   ├── __init__.py          Package exports
│   ├── config.py            Constants, runtime flags, and atomic I/O helpers
│   ├── text.py              Turkish text normalization, parsing, chain detection
│   ├── classify.py          Search keywords, categorization rules, thresholds, deduplication
│   ├── geo.py               Slippy-tile grid, Nominatim, Overpass neighborhood boundaries
│   ├── storage.py           Pool, manual places, CSV / JSON / KML / XLSX exporters
│   ├── render.py            Clean template renderer (guides & "What to eat?" pages)
│   ├── scraper.py           Resilient JS selectors, Playwright runner, scan ledger
│   └── pipeline.py          End-to-end scan, filter, merge, and export orchestration
├── templates/
│   ├── rehber.html          Standalone interactive guide HTML template
│   └── populer.html         "What to eat?" HTML template
├── local_radar_core.py      Backward-compatible facade forwarding live state to local_radar/
├── local_radar_gui.py       Tkinter desktop GUI (TR/EN)
├── gece_tarama.py           Night Scan batch runner and CLI maintenance menu
├── ilce_ata.py              True district assignment from geoBoundaries polygons
├── ayarlar.ornek.json       Settings template (copy to ayarlar.json)
├── test_local_radar.py      Automated test suite
├── pyproject.toml           Python package configuration
├── requirements.txt         Python dependencies
├── run.bat                  Windows quick launcher
├── screenshot-gui.png       GUI screenshot
├── LICENSE                  MIT License
└── .gitignore               Excludes personal settings, pools, caches, and outputs
```

Personal files (`ayarlar.json`, `gece_ilceler.txt`, `pool.json`, caches, and `output/`) are **not** committed to Git.

### 📤 Output Formats

| Format | Purpose |
|--------|---------|
| **HTML** | Standalone interactive guide with map, collapsible filters, category tabs, sort options |
| **CSV** | Raw data for spreadsheet analysis |
| **XLSX** | Formatted Excel with color-coded ratings and clickable links |
| **JSON** | Structured place records for programmatic use |
| **KML** | Opens in Google Earth, Google My Maps, and GIS tools |

Scans are stored in timestamped directories under `output/` (e.g. `output/20260508_1355_Karkamis/Karkamis.html`). Setting `HEPSI_URET = True` in `local_radar/config.py` also builds a combined `local_radar_all.*` across your entire local `pool.json`.

### 📸 Screenshots

### GUI (English)

![Local Radar GUI](screenshot-gui.png)

### ⚠️ Disclaimer

This tool scrapes publicly available data from Google Maps. Use it responsibly:

- **Personal & educational use** — respect Google's Terms of Service
- **Rate limiting** — do not run aggressive parallel scans
- **No warranty** — Google may change its DOM at any time
- **Not affiliated with Google**

### 📄 License

MIT License — see the [LICENSE](LICENSE) file for details.

### 🙏 Acknowledgments

- **Playwright** — browser automation
- **OpenStreetMap / Nominatim / Overpass** — map & neighborhood boundary data
- **Leaflet & Leaflet.markercluster** — interactive maps
- **geoBoundaries** (William & Mary geoLab) — district boundary polygons, licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- **Shapely** — spatial indexing and point-in-polygon matching
- **Openpyxl** — Excel output

Made with ❤️ for travelers and foodies.

[↑ Back to language selection](#-local-radar)
