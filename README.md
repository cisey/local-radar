# 📡 Local Radar

**Dil / Language:** [Türkçe](#tr) | [English](#en)

---

<a id="tr"></a>

## Türkçe

Local Radar, seçtiğiniz ilçe veya mahalle için **Google Haritalar’dan mekân verisi toplayan** bir masaüstü aracıdır. Mekân adı, kategori, puan, yorum sayısı, adres ve koordinat gibi bilgileri derler; kayıtları filtreler, yinelenenleri birleştirir ve dışa aktarır. Etkileşimli HTML rehberi bu çıktılardan biridir.

### 🌐 Canlı rehberler

**Lezzet Atlası:** [https://cisey.github.io/yemek/](https://cisey.github.io/yemek/) · [GitHub deposu](https://github.com/cisey/yemek)

Atlas; Türkiye haritasından il ve ilçe seçimi, konuma göre yemek mekânı bulma, il geneli birleştirilmiş listeler ve “Neler yenir?” sayfaları sunar. Türkiye genelinde arama, Gizli Cevherler, yöresel lezzetler, yürüyerek gezilebilecek kümeler, yol üstü molalar, Lezzet DNA’sı ve mahalle keşfi gibi araçlar da bulunur.

### ✨ Özellikler

- Yerleri ada, ilçeye, mahalleye, kategoriye, puana ve yorum sayısına göre süzme; mekân kartından Google Haritalar’a geçiş.
- İlçe ve mahalle sınırlarıyla eşleştirme, yinelenen kayıtları birleştirme ve eksik mekânı elle ekleme.
- Çok ilçeli taramaları `pool.json` dosyasında birleştirme, yarım kalan taramaya devam etme ve daha önce taranan hücreleri atlama.
- Leaflet ve OpenStreetMap ile kümelenen işaretçiler, mobilde açılır filtreler ve tarayıcıda hatırlanan açık/koyu tema.
- Türkçe ve İngilizce masaüstü arayüzü; dil seçimi sağ üstten değiştirilir ve hatırlanır.

### 🧠 Veri nasıl işlenir?

1. OpenStreetMap/Nominatim ve idari sınırlar kullanılarak tarama alanı belirlenir ve hücrelere bölünür.
2. Playwright, Google Haritalar arama sonuçlarını okur. Bulunabilen ad, puan, yorum sayısı, tür, fiyat, adres ve koordinatlar ayrıştırılır.
3. Tarama moduna göre kayıtlar filtrelenir (örneğin yemek modunda yemek dışı yerler). Kalıcı olarak kapalı, kapsam dışı veya seçili yorum eşiğinin altındaki yerler elenir.
4. Mekânlar kurallarla kategorilere ayrılır; mahalle eşleştirmesinde sınır verileri ve adres kullanılır. Aynı mekâna ait kayıtlar Google Place ID veya ad ve koordinatla birleştirilir.
5. Temizlenen veriler tablo, harita verisi veya HTML rehberi olarak dışa aktarılır.

### 🚀 Kurulum ve ilk kullanım

**Gerekenler:** Python 3.10+, Playwright (Chromium veya Edge), Excel çıktısı için Openpyxl, ilçe sınırı eşleştirmesi için Shapely.

```bash
git clone https://github.com/cisey/local-radar.git
cd local-radar
pip install -r requirements.txt
playwright install chromium
python local_radar_gui.py
```

Windows’ta bağımlılıkları kurduktan sonra **`local_radar_window.pyw`** dosyasına çift tıklayarak arayüzü CMD açmadan çalıştırabilirsiniz. `.pyw` dosyası Python ile ilişkilendirilmiş olmalıdır (Windows Python kurulumunda `pythonw.exe`). Hata ayrıntıları `output/launcher.log` dosyasına yazılır. İlk kurulum veya tanılama için `run.bat` kullanılabilir; bu dosya konsol açar. Gece Taraması’nın konsolu değişmez. Modülleri başka Python betiklerinden kullanacaksanız isteğe bağlı olarak `pip install -e .` çalıştırabilirsiniz.

İl ve ilçe seçin, tarama modunu belirleyin ve **Başlat**’a tıklayın:

| Mod | Ne yapar? |
| --- | --- |
| Hızlı | Yemek ve gezilecek yerleri tek geçişte arar. |
| Normal | Yemek ve gezilecek yerleri arar; yoğun alanlarda hücreleri küçültür. |
| Sadece yemek | Restoran, kafe, fırın, tatlıcı gibi yemekle ilgili yerleri arar. |
| Kapsamlı | Daha geniş kategori grubunu tarar; uzun sürebilir. |
| Sabit ızgara | Arama hücrelerinin büyüklüğünü kilometre olarak belirlemenizi sağlar. |

### 🌙 Gece Taraması ve yayın

`gece_ilceler.txt` dosyasına her satıra bir ilçe yazın. `İl/İlçe` zorunludur. İsteğe bağlı `:km` tarama yarıçapını, `@enlem,boylam` tarama merkezini değiştirir.

```text
Hatay/Antakya
Gaziantep/Nizip:15
İzmir/Konak
```

`python gece_tarama.py` komutunu çalıştırıp **1**’i seçin. Gece Taraması ilçeleri sırayla işler, yerel HTML önizlemesini `output/` altında oluşturur ve yapılandırılmış yayın deposundaki `data/iller/<İl>.json` dosyalarını günceller. İlçeler birleştirilerek il geneli kayıtlar hazırlanır. Yayın deposundaki GitHub Actions akışı, bu JSON dosyalarından web rehberlerini derler. Yarım kalan tarama devam ettirilebilir; taranan hücreler varsayılan olarak 60 gün atlanır. İsteğe bağlı Telegram bildirimi ayarlanabilir.

| Tuş | İşlem |
| --- | --- |
| 1 | Gece Taraması’nı başlat |
| 2 | Birleştirilmiş il verilerini ve şablonları güncelle, yükle |
| 3 | İl geneli birleştirilmiş JSON verilerini yeniden oluştur, yükle |
| 4 | HTML şablonlarını eşitle, yerel önizleme oluştur, yükle |
| 5 | “Neler yenir?” şablonunu eşitle ve yerel önizleme oluştur |
| 6 | Eksik il ve ilçeleri listele |
| 7 | Kurulum ve bağlantı testleri |
| 8 | İlçe eşleştirme raporu oluştur; yayın deposunu değiştirme |
| 9 | Rehberleri gerçek ilçe eşleştirmesiyle yeniden oluştur; önizlemeden sonra onay iste |
| 0 | Çık |

**Yemek Atlası yayın hedefi:** Eski `cisey/LocalRadar` ve `cisey/lezzet-atlasi` ayarları `cisey/yemek` hedefine taşınır; başka kullanıcıların özel hedefleri değiştirilmez. Kardeş klasör düzeninde (`D:\Github\local-radar` ve `D:\Github\yemek`) yeni depo yolu otomatik seçilir. Başka bir konum için kişisel `ayarlar.json` dosyanıza `depo_klasoru` ekleyin.

```json
{
  "github_depo": "https://github.com/cisey/yemek.git",
  "site_adresi": "https://cisey.github.io/yemek",
  "depo_klasoru": "D:/Github/yemek"
}
```

Bu üç alanı mevcut ayarlarla birleştirin; diğer kişisel ayarları silmeyin. `python gece_tarama.py --yayin-hedefi` yalnızca hedefi, yerel yolu, origin adreslerini ve dalı kontrol eder (veri yüklemez). Yanlış origin, yanlış dal, kaydedilmemiş düzenleme veya gönderilmemiş commit varsa yayın durur. İl verileri `yemek/data/iller/` ve ilçe dizini `yemek/data/ilce_listesi.json` altında güncellenir. Ham taramalar, kişisel havuz, log ve önizlemeler Local Radar'da kalır. Kaynakların yeniden yayımlama izinlerini kontrol etmeden veri göndermeyin.

### 🏨 Konaklama denetimi (çevrimdışı pilot)

Yemek ve Gezi işleyişinden bağımsız **Konaklama denetimi** modu yalnızca yerel anlık görüntüyle çalışır; ağ isteği, tarama, Google sorgusu veya yayın yapmaz. Girdi dosyaları Git'e eklenmeyen `output/konaklama-pilot-input/data/` altındadır (`osm/41.json`, `osm/54.json`, `provinces.json`, `quality-index.json`, `reviews/41.json`, `favorite-retirements.json`). Girdi dosyalarının kendi SHA-256 bütünlüğü denetlenir; bağımsız sabitlenmiş güvenilir manifest olmadığı için kaynak revizyonu unknown_unverified olarak raporlanır. Kaynağın beyan ettiği OpenStreetMap **ODbL 1.0** atfı korunur.

```bash
python konaklama_denetim.py --dry-run
python konaklama_denetim.py --dry-run --json
```

Masaüstü arayüzde **🏨 Konaklama denetimi** düğmesi kompakt bir pencere açar. Pencere; özet, öncelik sıralı tesis kuyruğu ve seçili kayıt için OpenStreetMap, izinli site ve (yalnız normal öneride) Google Haritalar düğmelerini gösterir. Bağlantılar yalnız bireysel kullanıcı tıklamasında açılır.

- **Girdi doğrulama (fail-closed):** şema, il/OSM kimliği, kalite dizini kaynak SHA-256 eşleşmesi, kayıt adedi/tutarlılık ve ODbL lisansı denetlenir; bozuk/eksik dosyada rapor üretilmez.
- **Durum ayrımı:** `normal_oneri`, `inceleme`, `yurt`, `kapsam_disi`. Yurt ayrı tutulur; açıkça konaklama olmayan, polis/askeri/kısıtlı tesisler ve incelemede `not_lodging` çıkan kayıtlar `kapsam_disi` olur. Kamp, karavan, öğretmenevi ve misafirhane türleri sırf tür nedeniyle kapsam dışı bırakılmaz: kaynak tür/konum güven düzeyi ve kalite bayraklarına göre aday (`normal_oneri`) veya manuel inceleme (`inceleme`) olur. Kamu kurumu/öğretmenevi veya kamu misafirhanesi (üniversite, belediye, TÜVASAŞ vb.) olanlar, bayraklı/yinelenen veya konumu belirsiz kayıtlarla birlikte manuel incelemeye ayrılır ve Google Haritalar bağlantısı almaz; temiz sivil misafirhane, kamp ve karavan adayları yalnız tıklamalı Google bağlantısı taşır. Hiçbiri doğrulanmış veya rota uygun sayılmaz; ham OSM kimliği, `duplicate_reasons`, `flags`, ilçe ve konum durumları korunur.
- **Kalite/öncelik:** mevcut duplicate nedenleri/bayraklar, isim-ilçe çelişkisi, eksik kurumsal telefon/site/adres ve koordinat kaynak durumu P1–P3 önceliğine işlenir. Eksik değer **bilinmiyor** kabul edilir; otomatik silme, birleştirme, konum veya kategori doğrulaması yoktur. Askeri/polis için yeni araştırma yapılmaz.
- **Doğrulama sınırı:** aktiflik veya konaklama girişi doğrulanmış sayılmaz; tüm kayıtlarda `route_eligible=false`. Şüpheli/istisna kayıtlarına Google Haritalar bağlantısı verilmez; Google bağlantısı yalnız ad+tür+ilçe+il ile üretilir (yorum/puan/Place ID/fiyat yoktur).
- **Çıktılar:** her çalıştırma `output/konaklama-denetim/<tarih-saat>_<rastgele>/` altında benzersiz klasör oluşturur: `ozet.md`, `tesisler.json`, `tesisler.csv`, `manuel_inceleme_kuyrugu.csv`. CSV UTF-8 (BOM) yazılır, formül enjeksiyonuna karşı kaçışlanır; URL'ler yalnız biçim denetiminden geçen http/https ise bağlantı olarak yazılır; DNS çözümlemesi, yönlendirme ve erişim güvenliği doğrulanmaz. Hiçbir çıktı veya anlık görüntü Git'e eklenmez.

**İleride izinli kaynak adayları planı (henüz uygulanmadı):** OpenStreetMap/ODbL anlık görüntüsü; Kültür ve Turizm Bakanlığı ile TÜRSAB'ın izin/şartlarına uygun resmi tesis listeleri; belediye/valilik resmi açık verileri; işletmelerin kendi resmi siteleri. Google Haritalar kazıması, Places API, toplu sorgu, ücretli kaynak veya kişisel veri toplama planlanmaz; yeni kaynak eklenmeden önce lisans/izin ve çevrimdışı doğrulama kuralları gözden geçirilmelidir.

### 🧭 Gerçek ilçe eşleştirmesi

Google Haritalar arama alanı komşu ilçeye taşabilir. `ilce_ata.py` mekân koordinatlarını geoBoundaries idari sınırlarıyla karşılaştırır. Eşleştirme, sınır yakınındaki noktalar için tolerans kullanır; her ilçe poligonuna çok uzak kalan kayıtlar ayrılır. Arama merkezinin koordinatı ilçe sınırının dışındaysa merkez sınır verisinden alınır.

- **8** yalnızca rapor üretir. **9**, `output/duzeltilmis/` altında önizleme oluşturur ve yayınlamadan önce onay ister.
- Yeniden oluşturulduğunda 20 mekânın altına düşecek rehberler değiştirilmez.

### ⚙️ Kişisel ayarlar

`ayarlar.ornek.json` dosyasını `ayarlar.json` adıyla kopyalayın. Yayın deposu, site adresi, varsayılan il, durma saati, tarama penceresi sayısı, ilçe eşleştirme ve yeniden tarama aralığı buradan ayarlanır. Ham ilçe taramaları `tarama_json/` klasöründe tutulur.

`tekrar_onleme_gun` daha önce taranan hücrelerin kaç gün atlanacağını belirler. `gercek_ilce_ata` koordinatla ilçe eşleştirmesini açıp kapatır. Paralel pencere sayısını düşük tutun. `ayarlar.json`, `gece_ilceler.txt`, `pool.json`, yerel çıktılar ve erişim bilgilerini Git’e eklemeyin.

Yeni bir arayüz dili eklemek için `local_radar_gui.py` içindeki `METINLER` sözlüğünde mevcut bir dil bölümünü örnek alın ve yeni dili arayüzün dil listesine ekleyin.

### 📤 Çıktı biçimleri

| Biçim | Kullanım |
| --- | --- |
| HTML | Harita, filtre ve sıralama içeren, tarayıcıda açılan rehber |
| CSV | Elektronik tablo veya başka araçlarda işlenebilen düz tablo |
| XLSX | Biçimlendirilmiş Excel tablosu ve tıklanabilir bağlantılar |
| JSON | Uygulamalarda kullanılabilen yapılandırılmış mekân kayıtları |
| KML | Google Earth ve diğer uyumlu harita araçları için konum verisi |

Çıktılar `output/` altındaki tarihli klasörlere kaydedilir. `local_radar/config.py` içinde `HEPSI_URET = True` seçilirse birikmiş yerel havuzdan `local_radar_all.*` birleşik çıktıları da üretilir.

### 📂 Proje yapısı

| Dosya veya klasör | Görevi |
| --- | --- |
| `local_radar_gui.py`, `local_radar_window.pyw`, `run.bat` | Masaüstü arayüzü, konsolsuz Windows başlatıcı ve tanılama |
| `local_radar/scraper.py`, `local_radar/pipeline.py` | Tarama, filtreleme ve çıktı süreci |
| `local_radar/geo.py`, `ilce_ata.py` | Koordinatlar, tarama ızgarası ve ilçe eşleştirmesi |
| `local_radar/storage.py`, `local_radar/render.py`, `templates/` | Yerel veri havuzu, dosya çıktıları ve rehber şablonları |
| `local_radar/config.py`, `text.py`, `classify.py` | Ayarlar, metin işleme ve sınıflandırma (çekirdek paket) |
| `local_radar_core.py`, `gece_tarama.py` | Eski kullanımla uyumlu giriş noktası ve toplu tarama |
| `konaklama_denetim.py` | Bağımsız çevrimdışı konaklama denetimi CLI/modülü (ağ isteği/yayın yok) |
| `requirements.txt`, `pyproject.toml`, `test_local_radar.py`, `test_konaklama_denetim.py` | Bağımlılıklar, paket ayarları ve testler |

### 📸 Ekran görüntüsü

![Local Radar v2.0.1 Türkçe masaüstü arayüzü](docs/assets/local-radar-desktop-tr-v2.0.1.png)

*Windows v2.0.1 güncel kaynak arayüzü (dd48499). Örnek il/ilçe seçimi; tarama yapılmadı. Daha önce yayımlanan paketlerin görünümü farklı olabilir.*

![Local Radar çevrimdışı eşleştirme (İngilizce örnek)](docs/assets/local-radar-matching-v2.0.1.png)

*Altı kurgusal adayla çevrimdışı örnek; kimlik veya konum doğrulaması değildir.*

### 📄 Kullanım ve lisans

Local Radar Google ile bağlantılı değildir. Google Haritalar’ın ve diğer veri kaynaklarının kullanım koşullarına uyun. Sonuçların eksiksiz veya güncel olduğu garanti edilmez. Projenin kodu [MIT lisansı](LICENSE) ile yayımlanır; bu lisans üçüncü taraf verilerinin kullanım koşullarını değiştirmez.

Kullanılan araçlar ve kaynaklar: Playwright, OpenStreetMap/Nominatim/Overpass, Leaflet ve MarkerCluster, [geoBoundaries (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/), Shapely ve Openpyxl.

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

The **live guide** is at [https://cisey.github.io/yemek/](https://cisey.github.io/yemek/). Legacy `cisey/LocalRadar` and `cisey/lezzet-atlasi` publishing settings migrate to `cisey/yemek`; unrelated custom destinations are preserved. The default checkout for this destination is the sibling `yemek` directory. Set `depo_klasoru` in personal `ayarlar.json` to override this location (e.g. `D:/Github/yemek`), preserving the other settings.

Run `python gece_tarama.py --yayin-hedefi` for a local, non-publishing check. Publishing stops for mismatched fetch/push remotes, incorrect branch/tracking, uncommitted edits or unpushed commits. Province JSON and the district index go into the publishing checkout; raw scans, caches, personal pools and previews remain local. Publish only data you are authorized to redistribute.

### 🏨 Lodging audit (offline pilot)

The independent **Lodging audit** mode leaves the Food and Attractions flows unchanged and runs only against the local snapshot; it makes no network requests, scans, Google queries, or publishing. Input files live under the git-ignored `output/konaklama-pilot-input/data/` (`osm/41.json`, `osm/54.json`, `provinces.json`, `quality-index.json`, `reviews/41.json`, `favorite-retirements.json`). Input SHA-256 consistency is checked, but no independently pinned trusted manifest is available; the snapshot revision is reported as unknown_unverified. The source-declared OpenStreetMap **ODbL 1.0** attribution is preserved.

```bash
python konaklama_denetim.py --dry-run
python konaklama_denetim.py --dry-run --json
```

In the desktop GUI, the **🏨 Lodging audit** button opens a compact window with a summary, a priority-sorted facility queue, and OpenStreetMap, allowed-website, and (only for normal suggestions) Google Maps buttons for the selected record. Links open only on an individual user click.

- **Fail-closed validation:** schema, province/OSM IDs, quality-index source SHA-256 match, record counts/consistency, and ODbL license are verified; corrupt or missing input produces no report.
- **Buckets:** `normal_oneri`, `inceleme`, `yurt`, `kapsam_disi`. Student dorms stay separate; clearly non-lodging records, police/military/restricted facilities, and records reviewed as `not_lodging` go to `kapsam_disi`. Camping, caravan, teacher guesthouses, and guesthouses are not excluded by type alone: source type/location confidence and quality flags decide between unverified candidate (`normal_oneri`) and manual review (`inceleme`). Public-institution/teacher guesthouses and public guesthouses (university, municipality, TÜVASAŞ, etc.), plus flagged, duplicate, or location-uncertain records, go to manual review with no Google Maps link; clean civilian guesthouses, camps, and caravans are candidates with a click-only Google link. None is treated as verified or route-eligible; raw OSM ID, `duplicate_reasons`, `flags`, district, and location statuses are preserved.
- **Quality/priority:** duplicate reasons/flags, name–district conflicts, missing corporate phone/website/address, and coordinate source status map to P1–P3 priority. Missing values remain **unknown**; there is no automatic delete, merge, or location/category verification. No new military/police research is performed.
- **Verification boundary:** activity or lodging entry is never treated as verified; every record has `route_eligible=false`. Suspicious/exception records get no Google Maps link; Google links use only name+type+district+province (no reviews/ratings/Place ID/pricing).
- **Outputs:** each run creates a unique folder under `output/konaklama-denetim/<timestamp>_<random>/` containing `ozet.md`, `tesisler.json`, `tesisler.csv`, and `manuel_inceleme_kuyrugu.csv`. CSV is UTF-8 (BOM) with formula-injection neutralization; URLs become links only after HTTP(S) syntax checks; DNS resolution, redirects, and safe access are not verified. Outputs and snapshots are never staged in Git.

**Future allowed source candidates plan (not implemented):** OpenStreetMap/ODbL snapshot; official facility lists from the Ministry of Culture and Tourism and TÜRSAB subject to their terms; official municipal/governorate open data; businesses' own official websites. Google Maps scraping, Places API, bulk queries, paid sources, and personal data collection are out of scope; license/permission and offline verification rules must be reviewed before adding any new source.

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

After installing dependencies on Windows, double-click **`local_radar_window.pyw`** to launch the GUI without a CMD window. The `.pyw` file must be associated with Python (`pythonw.exe`). Startup errors are logged in `output/launcher.log`. Use `run.bat` for setup or diagnostics; it opens a console. Night scanning retains its console.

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
├── konaklama_denetim.py     Offline lodging audit module/CLI (no network/publish)
├── ilce_ata.py              True district assignment from geoBoundaries polygons
├── ayarlar.ornek.json       Settings template (copy to ayarlar.json)
├── test_local_radar.py      Automated test suite
├── test_konaklama_denetim.py Lodging audit synthetic/security tests
├── pyproject.toml           Python package configuration
├── requirements.txt         Python dependencies
├── local_radar_window.pyw    Console-free Windows GUI launcher
├── run.bat                  Windows setup and diagnostic launcher
├── docs/assets/                  Current interface screenshots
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

### GUI (English interface)

![Local Radar v2.0.1 English desktop interface](docs/assets/local-radar-desktop-v2.0.1.png)

*Windows v2.0.1 current source interface (dd48499). Example province/district selected; no scan was run. Earlier release packages may look different.*

![Local Radar offline matching with fictional candidates](docs/assets/local-radar-matching-v2.0.1.png)

*Offline example with six fictional candidates; no identity or location verified.*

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

### Konaklama planı (çevrimdışı)

Masaüstündeki **Konaklama planı** düğmesi bütün tarama akışlarından ayrı çalışır.
Yalnız `Il,Ilce,Tesis_Turu,Eslesmeyen_Aday,Arama_Onerisi,Durum` başlıklı yerel ilçe-tür öncelik listesi seçilebilir.
Tesis bazlı eşleşme CSV dosyaları (eşleşen, kapsam dışı, yatırım ve diğer durumlar içerebilir) reddedilir.
Aday sayısı kaynağın eşleşmeyen aday özetinden alınır; doğrulama yapılmaz.
Yinelenen kaynak satırları, bozuk dosyalar ve Local Radar'ın ortak il/ilçe listesinde yer almayan il/ilçe çiftleri reddedilir. İl/ilçe/tür bazında gruplanır;
yurt ve hassas tesis türleri kapsam dışıdır, bilinmeyen türler manuel incelemeye ayrılır.
Aday sayısı, doğrulanmış tesis sayısı değildir.

İl/ilçe/tür/durum filtreleri ve Bekliyor/İnceleniyor/İncelendi/Atlandı durumları
vardır. Durum yalnız plan grubuna aittir, tesis doğrulaması veya rota uygunluğu değildir.
Her içe aktarma önce grup, eşleşmeyen aday, kapsam dışı ve belirsiz tür sayılarının önizlemesini gösterir; kayıt onay ister. Grup üye kimlikleri özetten
doğrulanamadığı için tüm grup durumları sıfırlanır; aynı sayı aynı tesisler anlamına gelmez.
Yalnız il/ilçe/tür/sayı/durum, Git tarafından yok sayılan
`output/konaklama-plan/queue.json` dosyasına kaydedilir. Tesis adı, kimlik, belge,
adres, koordinat, puan veya URL kopyalanmaz. Dosya otomatik olarak gönderilmez ya da yayınlanmaz.
**Arama metnini kopyala** yalnız genel il/ilçe/tür ifadesini panoya alır; kullanıcı
isterse kendisi tarayıcıya yapıştırabilir. Kurumsal ve belirsiz kategorilerde bu seçenek metin üretmez.
Uygulama tarayıcı açmaz, ağ isteği veya toplu tarama yapmaz.

Aynı programda Konaklama planı düğmesi mevcut pencereyi öne getirir. Ayrı program
örneklerinde eski kuyruk sürümüyle kaydetme engellenir: yerel dosyanın SHA-256
parmak izi ve işletim sistemi dosya kilidi ile karşılaştırma yapılır, geçici dosya
atomik olarak değiştirilir. Çakışmada veri yazılmaz; kullanıcı güncel planı yeniden
yükleyebilir. Kilit, süreç kapanınca işletim sistemi tarafından bırakılır; yerel
kilit dosyası silinmemelidir. Eşzamanlı uygulama yazmaları bu kilidi kullanır.
Durum özeti hem grup hem aday sayısını gösterir; adayların tek tek doğrulandığı
anlamına gelmez.

### Yerel konaklama eşleştirme / Local accommodation matching


Local Radar'da **Yerel eşleştirme** düğmesi, iki ayrı izinli yerel dosyayı
karşılaştırır. UTF-8 CSV başlıkları veya JSON dizi kayıtları için
`name,province,district,category` (Türkçe: `Ad,Il,Ilce,Tesis_Turu`) alanları
zorunludur. Aday listesinde `Tesis_Adi_Ornek_Yazim` ve `Tesis_Turleri` de
kabul edilir. Çoklu/bilinmeyen türler elle incelenir. Kaynak ve kullanım
izni açıklamalarını girin. Puan, yorum, koordinat, telefon ve diğer ek
alanlar rapora alınmaz. Her dosya için 20 MiB / 30.000 satır sınırı vardır.


İl/ilçe/tür/durum filtresiyle tek tam ad önerisi, takma ad, benzer ad,
elle inceleme, eşleşme yok ve kapsam dışı ayrı gösterilir. Aynı adlı
veya tür çelişkili kayıtlar otomatik birleştirilmez; "eşleşme yok" kayıt
yokluğu ispatı değildir. Benzerlik, ortak ayırt edici kelimeye dayalı
sınırlı bir aday taramasıdır. Kimlik, faaliyet, ruhsat, koordinat veya
rota doğrulanmış sayılmaz. Sonuçlar isteğe bağlı olarak yalnızca
`output/konaklama-match/private-*/` altında CSV ve JSON biçiminde yazılır;
ihraç edilen rapor tesis adlarını içerdiğinden özeldir, Git'e eklemeyin.
Her rapor iki giriş dosyasının SHA256 özetini, etiketini ve satır sayısını
içerir. Hiçbir ağ isteği, gece taraması, Telegram, Git veya yayın yoktur.


English: select two separately authorized local UTF-8 CSV files or JSON
arrays with name, province, district and category. Provide source and
permission labels, confirm permission, then Compare. Filter by district
and status. Exact, alias and fuzzy results are candidate suggestions,
not verified identities, locations, operating status, permits or routing.
Private CSV/JSON exports keep names and source hashes, never ratings,
coordinates or contacts. No network, scraping, automatic publishing,
or changes to existing night scan. The optional CLI uses the same core:


```sh
python -m local_radar.konaklama_match candidates.csv reference.json --candidate-source "Authorized local candidate list" --reference-source "Authorized reference" --authorized-local-use
```

Overture Places: yerel minimalist CSV veya GeoJSON FeatureCollection
(`properties` içinde düz alanlar) kullanılabilir: `id,name,category,confidence,sources,licenses,release`
ve biliniyorsa `province,district`. İl/ilçe sütunu olmayan tek ilçelik
önceden filtrelenmiş projeksiyon için arayüzde referans il/ilçe seçin
(CLI: `--reference-province Sakarya --reference-district Sapanca --confirm-reference-prefiltered`).
Dosyanın önceden bu ilçeye filtrelendiğini ayrıca onaylayın. İl/ilçe sütunları
varsa tek ilçe kapsamı seçmek gerekmez. Bu kapsam kullanıcı beyanıdır,
geometrik doğrulama değildir; yalnız beyanlı ilçedeki ad önerileri de
elle inceleme kalır; başka
ilçedeki adaylar incelenmemiş olarak işaretlenir. GERS ID, kaynak,
lisans, tarihli sürüm ve kaynak confidence değeri kayıt önerisinde ayrı
gösterilir; bunların doğruluğu uygulama tarafından onaylanmaz. Çok geniş
Overture türleri manuel inceleme kategorisinde kalır. Koordinatlar, ham
geometri, puan ve yorumlar dışa aktarılmaz. Aynı kaynak kimliği veya
aynı referansa birden çok aday manuel incelemedir. Büyük eşleşme
bloklarında toplam öneri sayısı ve en fazla beş örnek kayıt gösterilir;
geniş fuzzy bloklar manuel incelemeye gider. Toplam fuzzy puanlaması
10.000 çağrı ve 15 milyon uzunluk-çarpımı iş birimi ile sınırlandırılır.
Bütçe aşılırsa sonuç eksik/elle inceleme olur; eşleşme yok sayılmaz.
Tekrarlı adayların fuzzy puanlaması yapılmaz. Uygulama veri indirmez.


Overture minimalist CSV/GeoJSON projection: use the same local comparison
with explicit source/permission labels and optional single-district
scope for prefiltered files lacking district columns. GERS source ID,
release, confidence and declared license/source information are separate
from matching similarity and remain unverified. Geometry is not carried
into the report; no downloads or publishing.
