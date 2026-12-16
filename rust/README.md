# Local Radar — Rust geçişi

Deneysel dal: rust-migration. Mevcut Python uygulaması ve Lezzet Atlası yayın hedefi değişmeden kalır.

**Güncel denetim:** [Sabit commit denetim talebi](AUDIT_REQUEST.md) · [Durum](STATUS.md) · [PC kabul testi](windows/PC-TEST.md).

## Çalıştırma (Rust stable)

```sh
cargo test --manifest-path rust/Cargo.toml
cargo test --manifest-path rust/Cargo.toml --doc
cargo clippy --manifest-path rust/Cargo.toml --all-targets -- -D warnings
cargo build --manifest-path rust/Cargo.toml --release
python rust/tests/parity.py rust/target/release/local-radar
```

Windows'ta ikili dosyanın sonuna .exe ekleyin. Python 3.10+ ve mevcut Python bağımlılıkları karşılaştırma için gereklidir. Bu aşama GUI veya tarayıcı taramasının yerine geçmez.

## Mimari plan ve kayıt

- Referans: [Google migrate-to-rust 1.0.1](https://github.com/google/skills/tree/main/skills/developers/migrate-to-rust)
- Başlangıç: main @ 9e1060acb63f55b2192964ff9ca3899102e90881.
- Kapsam: önce saf ve deterministik işlevler; ardından sınıflandırma, skor, coğrafya, depolama, render, tarama, gece kuyruğu ve GUI.
- Uygulama sınırları: mevcut JSON Schema v2, HTML şablonları, atomik kayıt, tarama devamı ve yayın hedefi korunacak. Gerçek ağ taraması ve Git push doğrulama testlerinde yapılmayacak.
- GUI ve tarayıcı kütüphanesi henüz seçilmedi; platform uyumluluğu, bakım ve ölçüm sonucuna göre karar verilecek.
- Güvenlik: Rust crate'lerinde unsafe yasak; bağımlılıklar ayrı incelenecek.
- Başarı ölçütleri: Python/Rust sabit girdi eşitliği, birim ve bütünleşme testleri, Clippy, temsili çevrimdışı benchmark, Windows GUI testi. Optimizasyon ve PGO ancak ölçümle gerekçelendirilirse.
- Başlangıç Python doğrulaması: `python -m pip install -r requirements.txt`, ardından `python test_local_radar.py` (depo kökünde). GUI: `python local_radar_gui.py`; bu aşamada GUI başlatılmaz.
- 2026-12-16: Kaynak ağacı ve mevcut testler incelendi. Dört metin işlevi taşındı; deterministik karşılaştırma betiği ve CI eklendi. Yerel ortamda Cargo yok; gerçek CI sonuçları görülene kadar testler doğrulanmamış kabul edilir. Performans, kapsam ve tam özellik eşitliği henüz ölçülmedi.

- 2026-12-16: İlk CI (49652467860): Linux birim/doc testleri, Clippy, release ve 460 A/B testi başarılı. Windows Python konsolunda UnicodeEncodeError; CI UTF-8 ortamına geçirildi. 21 sıralı ana sınıflandırma kuralı, güvenilir skor ve normalleştirilmiş kayıt eşik/sıralama motoru taşındı. Yeni domain A/B testleri eklendi. Ham/hatalı JSON tipleri için Python esnek dönüşüm eşitliği, yemek alt kategorileri ve deduplikasyon henüz kapsam dışı. Eski sıralamanın isim önceliği korunuyor. Yeni CI sonucu bekleniyor.

- 2026-12-16: CI 49652894564 Linux başarılı, Windows Python UTF-8 düzeltmesi başarılı (Rust işleri henüz devam ediyor). Yemek alt kategorileri (8 sıralı kural), balık ve yemek dışı tür denetimi, Google yer kimliği ve normalize kayıtların en çok yorumlu olanı koruyan tekilleştirme motoru, URL koordinat çıkarma, Haversine mesafesi ve zoom seçimi eklendi. Harita viewport koordinatları yer koordinatı olarak kullanılmaz. Antipod sayısal yuvarlama koruması bilinçli fark; bozuk tipli JSON, Unicode regex uç durumları, ilçe poligonları, grid ve ağ katmanı henüz tam eşitlik kapsamı dışında. Yeni çevrimdışı karşılaştırma testi eklendi; CI sonucu bekleniyor.

- 2026-12-16: CI 49652894564 ve 49653225634 Windows/Linux başarılı. Dairesel/staggered ve sabit slippy tile ızgaraları, root zoom/tile, dört parçaya bölme, arama sayısı tahmini, Overpass dış halka birleştirme, poligon alanı ve ray-casting, en küçük kapsayan mahalle ve 1.8 km düğüm fallback taşındı. Şebeke isteği yok. Python davranışı gereği iç halkalar (delikler) yok sayılır; bu özellik ayrıca ele alınmalı. 1 milyon aday hücre sınırı, geçersiz koordinat reddi ve taşma kontrolü bilinçli Rust güvenlik farklarıdır. Sabit grid varsayılanı 1 km; dinamik Python ayarı henüz bağlanmadı. İlçe atama (Shapely), adres tabanlı mahalle seçimi ve Overpass/Nominatim ağ/cache katmanı henüz taşınmadı. Yeni CI bekleniyor.

- 2026-12-16: CI 49654611657 iki platformda 12 unit + 1 doc test geçti; Clippy suspicious-assignment-formatting (inside=!inside) engel oldu. Düzeltildi. Ham kart puan/yorum/tür/adres/fiyat ayrıştırma, adres/önbellek mahalle seçimi, çevrimdışı kayıt hazırlama ve filtreleme, JSON/CSV/KML dışa aktarım içeriği ve atomik yazma yardımcı işlevi eklendi. CLI JSON için stdin destekler. Python ile sentetik uçtan uca karşılaştırma eklendi. JSON/CSV/KML şu an içerik olarak stdout'a döner; atomik yazıcı ayrı test edilir. Tam tarayıcı, GUI, gerçek ilçe, Excel, HTML, havuz ve manuel kayıtlar henüz taşınmadı. Unicode sayısal karakterler, Python round sınırları ve hatalı tipler henüz tam eşitlik kapsamında değil. Yeni CI bekleniyor.

- 2026-12-16: İlçe anahtarı ve önceden il ile eşleştirilmiş geçerli ADM2 poligonlarında mesafe/atama (delikler ve çoklu poligon destekli; 250/1000 m eşikleri), bellek içi havuz birleştirme (ilk tarih/ilçe korunur, eksik kayıtlar silinmez), mevcut O/I rehber verisi ve aynı HTML şablonuyla render eklendi. Sınır eşitliğinde giriş sırası kullanılır; gerçek ADM1/ADM2 indirme, GEOS buffer(0) onarımı, mekansal indeks, temsilci nokta, il eşleştirmesi ve cache henüz eksik. Tarih gün bazında deterministik; Python saat/DST uç durumları ayrı. Rehber SEO/banner yalnız güvenilir çağıran HTML'i kabul eder. Sentetik Shapely ve Python havuz/rehber A/B testi eklendi. CI doğrulaması bekleniyor.

## Çevrimdışı uçtan uca deneme

Sahte örnek kartlar ile, depo kökünde (PowerShell):

```powershell
Get-Content -Raw -Encoding UTF8 rust/examples/offline_request.json | cargo run --manifest-path rust/Cargo.toml --release -- bundle
```

Linux/macOS:

```sh
cargo run --manifest-path rust/Cargo.toml --release -- bundle < rust/examples/offline_request.json
```

Windows PowerShell 5.1 boru kodlaması için önce `$OutputEncoding = [System.Text.UTF8Encoding]::new($false)` kullanın. Sonuç: `rust/output/demo/` altında places.json/csv/xlsx/kml, guide.json/html ve summary.json. İkinci çalıştırmada mevcut klasörün üzerine yazılmaz; örnek JSON'daki output_dir değiştirilmeli. Bu komut tarayıcı açmaz, ağ isteği veya push yapmaz. Dosya içerikleri önce geçici klasörde hazırlanır; son klasöre aktarımda disk hatası yaşanırsa kısmi yeni çıktı kalabilir, mevcut klasörler değiştirilmez.

- 2026-12-16: rust_xlsxwriter 0.106 ile Excel başlıkları, renkli puanlar, sütun genişliği, sabit başlık, filtre ve HTTP(S) bağlantıları; tek komutla çevrimdışı dosya paketi üretimi ve örnek eklendi. XLSX açık kaynak kütüphane kullanır; ücretli hizmet yok. Openpyxl ile dosya içeriği ve mevcut klasör koruması CI'da denetlenir. Test sonucu bekleniyor.

- CI 49656807877 Windows ve Linux başarılı (ızgara/mahalle, ham kart hattı, JSON/CSV/KML eşitliği dahil). CI 49657097771 Linux unit/doc başarılı, Clippy possible-missing-else (iki bağımsız if aynı satırda) uyarısı düzeltilmiştir. Son birleşik derleme ve karşılaştırma henüz doğrulanmadı.

## Zorunlu ana dal onay kapısı

Kullanıcının açık talimatı: Rust sürümü kendi Windows bilgisayarında denenip açıkça onaylanmadan `main` dalına birleştirilmeyecek. Otomatik test başarısı onay değildir. Lezzet Atlası'na yayın yapılmayacak. Bkz. [AGENTS.md](../AGENTS.md).

- CI [49657384083](https://github.com/cisey/local-radar/actions/runs/49657384083): 12d60cc commit'i Windows ve Linux üzerinde başarılı (Excel/HTML/havuz/çevrimdışı ilçe ve bundle dahil). Gerçek PC testi değil.
- Yeni deneysel Windows ZIP, yalnız başarılı Windows CI işinin sonunda artifact olarak hazırlanır. EXE, sahte örnek JSON, Deneme.cmd, kullanım notu ve SHA256 bilgisi içerir. GitHub Releases veya main kullanılmaz. EXE'nin --file seçeneği UTF-8 BOM'lu JSON dahil dosyayı doğrudan okur. Paket tam masaüstü uygulaması değildir. Yeni CI sonucu bekleniyor.

## Eski taramayı yeniden işleme

`import-bundle --file request.json` komutu, `raw_*.json` liste formatını ve `scan_resume_*.json` içindeki `tum` haritasını okuyabilir. İstek yapısı: `{"raw_path":"eski.json","manual_path":"manual_places.json","bundle":{...}}`. bundle içeriği offline_request.json ile aynı, request.cards alanı kaldırılabilir. manual_path isteğe bağlıdır. Çıktı klasörü yeni olmalıdır. Eski ham ve manuel dosyalara hiçbir yazma yapılmaz; bozuk ham dosya işlem hatasıdır. Manuel kayıtlar eski ilçe filtresi ve Türkçe isim tekilleştirmesiyle eklenir, ardından eşikler yeniden uygulanır. Normalleştirilmiş Rust kaydı _puansiz=false içerir; hatalı/negatif sayı türlerinin Python ile tam eşitliği henüz yok. Yeni CI bekleniyor.

## Yerel Windows masaüstü ve çevrimdışı kuyruk

- Yeni isteğe bağlı `desktop` özelliği: egui/eframe 0.31.1 ve Windows dosya seçici rfd ile gerçek Rust masaüstü önizlemesi. Ham/devam JSON, manuel dosya, çıktı üst klasörü, koordinat/yarıçap, kategori ve eşikler, örnek deneme, rehber/Excel açma. İşlem ayrı iş parçacığında; canlı tarama ve tam eski arayüz eşitliği yok. Windows CI derleme ve Clippy yapar, grafik pencere testi PC'de yapılır. Ayrı artifact; mevcut komut satırı derlemesi GUI bağımlılıklarını derlemez.
- `queue-run --file queue.json`: {"jobs":[{"id":"nizip","request":"import-request.json"}],"state_file":"queue-state.json","retry_failed":false}. İstekler import-bundle formatındadır. Her işin önce/sonra durumu atomik kaydedilir; tamamlananlar atlanır, başarısız/yarım işler yalnız retry_failed=true ile tekrar denenir. İşlem çökmesinde .lock kalır; çalışan işlem olmadığı doğrulandıktan sonra kullanıcı silmeli. Yarım çıktı varsa yeni output_dir gerekir. Henüz gece canlı taraması, zamanlama, yükleme veya Telegram yoktur.
- PC üzerinde pencere ve gerçek ham dosya testi, ayrıca canlı tarama katmanı henüz yapılmadı. main onay kapısı geçerlidir.

## Geçici tarayıcı bağlantısı (hibrit, tam Rust değil)

`capture-bundle --file request.json` açıkça seçilen yerel Python yorumlayıcısını ve rust/bridge/capture.py betiğini ayrı işlem olarak çalıştırır. İstek: python, bridge_script, capture_config, workspace, fixture (test için) veya allow_live=true (gerçek tarama için), resume=false, manual_path isteğe bağlı, bundle (offline_request biçimi). Tamamlanan ham capture.json Rust tarafından işlenir. Canlı modda capture_config alanları: areas (lat,lon,km,zoom), categories (açıkça seçilen arama terimleri), split, fixed_grid, cell_km. Python/Playwright kurulumu canlı mod için gereklidir. Mevcut tarayıcı kodu değişmez; tek tarayıcı, ayrı çalışma klasörü ve görünür pencere. Erişim engeli veya arama hatası saptanırsa durdurulur; aşma mekanizması yoktur. STOP dosyasıyla durdurma talebi verilebilir. Yarım tarama için aynı config ile resume=true; .capture.lock kalırsa önce çalışan süreç olmadığından emin olun. Tamamlanan capture tekrar yazılmaz; import-bundle kullanılabilir. CI yalnız yerel sahte fixture ile işlem sınırını doğrular, gerçek tarama açmaz. Gerçek tarama, devam senaryoları, GUI bağlantısı ve platform davranışı kullanıcı PC'sinde henüz doğrulanmadı. Yayın ve main birleştirme yasak.
- CI 49658445942 (cdb12e0): Windows/Linux başarılı; eski ham/ara kayıt ve manuel içe aktarma doğrulandı. Yeni masaüstü/kuyruk ve hibrit bağlantı CI'ı bekleniyor.

- Popüler mekânlar/Neler yenir: 9 kategori, 24 lezzet etiketi, 26 zincir adı, mevcut Bayes+log yorum skoru, kategori/marka çeşitliliği sınırları, düşük puan bölümü, Türkçe yer ekleri ve mevcut HTML şablonu taşındı. popular-html komutu normalleştirilmiş O/I verisini kabul eder; bundle yeterli mekân varsa popular.html ekler. 24 tam HTML A/B senaryosu eklendi. HTML girdi dosyasından veri çıkarma ayrı adapter olarak henüz yok; JSON desteklenir. Yeni CI bekleniyor. Main onay kapısı korunur.

- CI 49658934720 ve 49659187335: Windows/Linux başarılı; offline queue ve yerel fixture capture -> Rust export doğrulandı. Gerçek ağ/tarayıcı ve Windows GUI pencere testi yapılmadı.
- Eski HTML rehberlerindeki const V= JSON verisini JavaScript çalıştırmadan okuyan guide-extract komutu eklendi: `local-radar.exe guide-extract --file eski-rehber.html`. JSON stdout'a yazılır, kaynak değişmez; bozuk veri hata verir. Rehber verisi popular-html ve guide-html komutlarında kullanılabilir.
- Ölçüm: rust-benchmark.yml, iki platformda aynı 20.000 sentetik sınıflandırma girdisi, ısınma + 5 tekrar, medyan süre ve bütün çıktıların eşitliği. Süreler yalnız bellek içi sınıflandırmadır; ağ, GUI, açılış, JSON I/O dahil değildir. Rapor CI artifact olarak üretilir; ölçüm sonuçları henüz yoktur. PGO kararı ölçümden sonra.

- CI 49659864517: iki platformda Clippy items-after-test-module; guide-extract işlevi test modülü öncesine taşındı. Tam karşılaştırmalı CI yeniden doğrulanacak. Masaüstü CI 49659864559 başarılı; [Windows artifact](https://github.com/cisey/local-radar/actions/runs/49659864559/artifacts/16937027384) (gerçek pencere testi değil).
- Ölçülen sınıflandırma (CI 49659864667, aynı 20.000 girdi, 5 tekrar medyanı): Windows Python 459.5866 ms / Rust 68.2174 ms = 6.74 kat; Linux Python 466.958021 ms / Rust 57.395581 ms = 8.14 kat. Her platformda 20.000 çıktı eşleşti. Bu, tüm tarama veya uygulama hızına genellenemez.

## Masaüstünden hibrit canlı tarama (deneysel)

Yeni 4. bölümde, capture-bundle biçiminde yerel JSON isteği seçilir. allow_live=true ve fixture olmaması gerekir; Python yorumlayıcısı, bridge_script, capture_config, workspace, bundle.output_dir ve varsa manual_path/log_path tam yerel yollar olmalıdır. Çalışma ve çıktı klasörleri yeni olmalı (resume için mevcut çalışma klasörü). Örnek ayar: rust/examples/live_capture_config.json. Python ve Playwright ayrıca gerekir. Kullanıcı açıkça onaylamadan başlamaz. Hata günlüğü yeni dosyaya yazılır; aktif işlemde pencere kapatma engellenir, durdurma düğmesi mevcut çalışma klasöründe STOP işaretini yazar. Durdurma işbirlikçidir; hemen sonlanmayabilir. Devam etmeden önce STOP işaretini kaldırıp aynı config ile resume=true kullanın. Gerçek tarayıcı ve grafik pencere kullanıcı PC'sinde denenmedi. Canlı tarama halen Python/Playwright, çıktılar Rust. Lezzet Atlası yayını yok. Yeni CI bekleniyor.

## Hibrit gece kuyruğu — deneysel

Mevcut queue-run komutu artık her iş için kind=import (varsayılan) veya kind=capture kabul eder. capture işi capture-bundle biçiminde istek dosyası kullanır. Gerçek tarama için hem iş isteğinde hem kuyrukta allow_live=true gerekir; CI yalnız fixture kullanır. Bir capture hatası/erişim engeli oluşunca kuyruk durur, sonraki iş başlatılmaz. stop_file varsa işler arasında durur; aktif taramayı durdurmak için çalışma klasöründeki STOP işareti kullanılır. Tamamlanmış ID tekrar çalışmaz. Mevcut ID'nin istek yolu/türü değiştirilemez. Başarısız/yarım işler için retry_failed=true ve uygun resume/çıktı ayarları açıkça düzenlenir. Canlı gece taraması ve PC üzerinde gerçek çalışma henüz doğrulanmadı; zamanlama ve yayın yok. Main onay kapısı korunuyor.

- Masaüstü: Python.exe ve rust-migration kaynak klasörü seçilerek, üstteki bölge/filtreler ve virgülle ayrılan arama kelimeleriyle yeni tarama isteği üretilebilir. Sabit ızgara hücre boyutu ayarlanabilir. Ayrı .request klasöründe config ve istek JSON'u tutulur; .capture ve çıktı klasörleri tarama başlamadan oluşturulmaz. Oluşturma ağ isteği yapmaz; onay kutusu ayrıca gerekir. Eski isteği elle seçme seçeneği korunur. Python/Playwright kurulumu hâlâ gerekli. Sentetik birim testi eklenmiştir; CI ve gerçek Windows testi bekleniyor.

- CI 49730566175 Linux tüm testler başarılı; Windows 22 unit + 1 doc test geçti, popular_parity.py (11, Nizip) HTML karşılaştırması başarısız. Şablonlar Python evrensel satır sonu davranışına eşitlendi ve ilk fark konumu/bağlamı tanısı eklendi. Kök neden henüz kesinleşmedi; yeni CI bekleniyor.

## Deneysel native WebDriver motoru

CI 49731114852 Windows/Linux tüm testler başarılı; masaüstü CI 49731114743 başarılı. Önceki Windows HTML satır sonu sorunu çözülmüş durumda. Yeni native-plan komutu {areas,keywords,cell_km} girdisinden en fazla 100 sabit ızgara araması üretir. native-capture komutu {endpoint,browser,workspace,searches,allow_live,resume,manual_path,bundle} biçimini kabul eder. Sadece kullanıcı tarafından ayrı başlatılmış yerel HTTP WebDriver (MicrosoftEdge veya chrome), görünür tek oturum ve açık allow_live=true ile çalışır. Python/Playwright çalışma zamanında gerekmez; tarayıcı ve uyumlu sürücü gerekir. Otomatik sürücü indirme veya engel aşma yoktur. Mevcut kart/scroll JS seçicileri port edilmiştir; sayfa engeli, onay ekranı, tanınmayan kart, ağ hatası veya STOP durumunda durur. Her başarılı arama atomik checkpoint'e yazılır; aynı plan ve resume=true ile tamamlananlar atlanır. Tamamlanan capture.json yeniden işlenebilir. Sabit ızgara dışında adaptif bölme, detay taraması, gerçek tarayıcı DOM testi, GUI ve gece kuyruğu bağlantısı henüz yoktur. CI yalnız localhost sahte WebDriver protokolü kullanır, gerçek tarama açmaz. Yeni CI bekleniyor. Main onay kapısı aynen geçerli.

- Native motor masaüstünde 5. bölümden yerel JSON istek seçilerek ve ayrıca kullanıcı onayıyla başlatılabilir; aktif tarama için STOP, ayrı çalışma klasörü ve tamamlanan arama checkpoint'i kullanır. Yerel sürücü önceden çalıştırılmalıdır. Örnek: rust/examples/native_request.json (allow_live=false varsayılan, yollar örnek; açıkça kontrol etmeden etkinleştirmeyin), rust/examples/native_plan.json. `native-plan --file native_plan.json` arama listesini JSON stdout'a verir; isteğin searches alanına eklenebilir. Gece kuyruğuna kind=native eklendi, hem istek hem kuyruk için açık allow_live=true gerekir; hata sonrası sonraki işe geçilmez. Gerçek tarayıcı/GUI testi yok, adaptif bölme ve detay tarama henüz eksik. Yeni CI bekleniyor.

- Native masaüstü artık üst bölge/filtre ayarları ve kendi Edge/Chrome, yerel sürücü adresi, kelime ve sabit hücre boyutu alanlarıyla JSON plan hazırlayabilir. Plan arayüzde görüntülenir; tarama ayrı onay gerektirir. Hazırlama sırasında sürücüye bağlantı kurulmaz. `driver-status` JSON dize olarak yerel endpoint kabul eder, 3 sn zaman aşımıyla yalnız `/status` sorgular; tarayıcı oturumu açmaz. Örnek native JSON dosyaları Windows paketine dahil edilir. Resmi sürücü kurulumu kullanıcıya aittir, otomatik indirme yok. Yeni CI ve gerçek PC testi bekleniyor.

- Native tarama başlamadan yerel sürücünün /status hazır yanıtı doğrulanır. Masaüstünde ayrı arka plan iş parçacığında sürücü durum düğmesi vardır. Başarılı aramaların checkpoint'i sonrası küçük progress.json güncellenir; GUI tamamlanan arama ve kart sayısını gösterir. Görsel ilerleme dosyası yardımcıdır, gerçek checkpoint yerine kullanılmaz. Sahte sürücü testi hazır değilken oturum açılmadığını, engel durumunda durduğunu, devam ve ilerleme bilgilerini denetler. CI henüz doğrulanmadı.

## Yerel ADM1/ADM2 ilçe denetimi

CI 49733050883 ve 49732957791 iki platformda başarılı (native protokol ve kuyruk testleri, gerçek tarayıcı değil). Yeni `district-audit --file request.json` komutu {adm1:"sinir_verisi/ADM1.geojson",adm2:"sinir_verisi/ADM2.geojson",records:"places.json",site_names:{"İstanbul":["Kadıköy"]}} biçimindeki yerel dosyaları okur. GeoJSON lon/lat dönüşümü, Polygon/MultiPolygon ve delikler, iç nokta ile il eşleştirmesi, bounding-box alt sınırıyla aday eleme, 250/1000 m sınıfları, site adları ve koordinatsız kayıt sayımı desteklenir. JSON rapor stdout'a döner, kaynak dosyalara yazmaz. Sınırlar mevcut Python projesinin geoBoundaries gbOpen CC BY 4.0 dosyalarından sağlanmalıdır; otomatik indirme yok. GEOS buffer(0) onarımı, GEOS representative_point birebir eşitliği, gerçek Türkiye verisiyle test, cache ve tam Python raporu henüz yok. Sentetik Shapely karşılaştırması eklendi, CI bekleniyor.

- Ek performans ölçümü: 10.000 sentetik ham kart, 5 tekrar, puan/adres ayrıştırma, alan filtresi, sınıflandırma, puanlama ve tekilleştirme dahil prepare çağrısı. Tüm kayıtlar ve puansız sayaç karşılaştırılır; eşleşme olmadan rapor kabul edilmez. Python eski tanı CSV/cache işlemlerini içerir, Rust input JSON ayrıştırması ölçüm dışıdır. Tarayıcı ve dışa aktarım süreleri dahil değildir. Yeni benchmark CI bekleniyor. Windows paketine PC-TEST.md kabul kontrol listesi eklendi; main birleştirme izni değildir.

- CI 49733380112 Windows/Linux başarılı; native durum ve ilerleme kontrolü test edildi. Ham veri benchmark 49733846671 Linux: 10.000 giriş, 8.786 eşleşen çıktı; Python 394.048744 ms / Rust 91.747274 ms = 4.29 kat. Windows henüz bekleniyor. Ölçüm kapsamı önceki nottaki gibidir.
- Eski Python elenenler tanı CSV'sinin davranışı taşındı. `prepare-audit` mevcut prepare sonucunu ve elenme nedenlerini döndürür, bundle ayrıca `excluded.csv` üretir. Kapalı, alan dışı, puan/yorum yok, eşik altında ve kategori dışı nedenleri korunur; son tekilleştirme/manuel filtre ayrı olup eski elenenler raporu bunları içermiyordu. Python tanı CSV'si ile karşılaştırma eklendi. Yeni CI bekleniyor.

- Tarayıcı DOM doğrulaması için ayrı CI: gerçek Chromium motoru, tüm ağ istekleri yakalanıp yerel sentetik HTML ile karşılanır veya engellenir; Google'a bağlanılmaz. Kart seçicileri, Türkçe/İngilizce yıldız etiketleri, scroll, onay ekranı ve boş kart durumu test edilir. Playwright sadece test bağımlılığıdır; native çalışma zamanı Rust + WebDriver. Yeni test henüz doğrulanmadı.
- Windows masaüstü ZIP artık aynı commit'ten iki EXE (GUI + CLI), örnekler, kabul kılavuzu, BUILD.json ve göreli SHA256 özetleri içerir. Arayüzde excluded.csv açma düğmesi eklenmiştir. Derleme başarılı olmadan artifact oluşmaz, gerçek PC kabulü ayrı kalır.

## Lezzet Atlası Şema v2 — yerel önizleme

`atlas-preview --file request.json` yalnız JSON stdout üretir. İstek: province, slug, today, existing (mevcut il JSON'u veya null), whole (Tüm İlçeler güncellemesi veya null), districts (ilçe güncellemeleri). Güncelleme: dosya, ilce, tarih, ad, baslik, boyut_kb, V:{O,I}. Referans cisey/lezzet-atlasi@a629c9246a48df354c86900022d386e0ae09292c veri_cikar.py/ortak.py. Mekân ID, yorum sayısı bazlı birleştirme, mahalle/koordinat tamamlama, ek havuz, referanslar, kategori ağacı, sayaç, merkez/bbox ve kapsama hesabı taşındı. Sadece normalleştirilmiş Şema v2 ve açık doğru il adı/slug; eski şema, bozuk referans ve standart dışı tüm-il dosya adı reddedilir. Gerçek il verisi ve tüm indeks katmanı henüz doğrulanmadı; herhangi bir Git veya dosya yazma işlemi yok. Ayrı CI, sabitlenmiş Python referansıyla dört sentetik artımlı senaryo karşılaştırır. Yeni CI bekleniyor.
- CI 49734311222 Windows/Linux ve 49734311364 yerel Chromium başarılı. Ham veri ölçümü Windows 352.2188 / 120.2816 ms = 2.93 kat; Linux 4.29 kat. Her platformda 8.786 kayıt eşleşti. Main ve atlas yayın kapısı korunuyor.

- `atlas-index-preview` {provinces:[...]} girdisinden ilce_listesi.json, rehberler.json ve ozet.json içeriklerini tek JSON çıktısında üretir. Kaynaklar üzerinde yazma yok; yinelenen il slug'ı veya rehber dosya adı reddedilir. Sabitlenmiş Python referansı ile sentetik indeks testi eklendi. CI bekleniyor. Gerçek atlas verisi üzerinde test/yayın yapılmadı.
- Birleşik Windows ZIP CI 49734311212 başarılı: https://github.com/cisey/local-radar/actions/runs/49734311212/artifacts/16969902417 (b08429b commit'i; atlas-preview henüz bu pakette yok). PC onayı değildir.

## PGO deneyi ve güncel kabul durumu

[STATUS.md](STATUS.md) kalan iş ve kabul ölçütlerini tek sayfada toplar. CI 49735320725 Linux Atlas Şema v2 + indeks karşılaştırması başarılı; Windows kontrolü bekliyor. Yeni rust-pgo.yml ayrı Linux CLI deneyi: normal release, llvm-profdata eğitim profili, profile-use derlemesi. Eğitim ve değerlendirme seed'leri ayrıdır. Aynı iki sentetik iş yükü, dört dönüşümlü çalıştırma ve beş iç tekrar ile medyanlar, EXE boyutları ve birebir sonuç eşitliği raporlanır. Sadece JSON ve toolchain raporu artifact olur, PGO EXE dağıtılmaz. Normal Windows paketleri ve main etkilenmez. Ölçüm sonucu henüz yok.

- Atlas Şema v2 ve indeks CI 49735320725 Windows/Linux başarılı. Yeni `rust/tests/district_compare_local.py` yalnız yerel ADM1/ADM2 ve kayıt dosyalarıyla eski Shapely `sinirlari_yukle/yer_bul` ile Rust audit karşılaştırır; kaynak SHA256, eşleşme sayısı, sıra, il/ilçe, kategori, 1 cm toleranslı mesafe, fark listesi ve süre raporu verir. Rapor üstüne yazılmaz. Kaynak veri indirme/yayın yok, gerçek kullanıcı verisi henüz denenmedi. Sentetik CI testi eklendi.
- Windows paketi `Paket-Kontrol.ps1` ile iki EXE özeti, offline örnek çıktı ve üzerine yazmama davranışı denetlenmeden artifact olarak yüklenmez. Kullanıcı da aynı kontrolü kendi PC'sinde yapabilir. GUI/canlı tarama veya main onayı değildir. Yeni CI bekleniyor.

- PGO CI 49735665259 başarılı (Linux x86_64 CLI, farklı eğitim/değerlendirme seed, tüm çıktılar eşit): sınıflandırma 28.58709 → 24.6982235 ms (−%13,6); hazırlama 95.7527505 → 85.953072 ms (−%10,2); ikili 9.073.016 → 8.355.096 bayt (−%7,9). Normal dağıtım değiştirilmedi, Windows PGO ve gerçek kullanım ölçülmedi. Tam uygulama/ağ hızına genellenemez. CI 49735320751 Windows/Linux (f526829) başarılı. Yeni yerel kabul araçları CI 49735985235 / 49735985084 henüz bekleniyor.

- CI 49735985235 ve 49736088557 Windows/Linux başarılı; yerel ADM karşılaştırma aracı sentetik veriyle doğrulandı. `district-report` {request:{adm1,adm2,records,site_names},output} ile yeni JSON raporunu atomik ve üzerine yazmasız kaydeder; kaynak dosyaya yazma reddedilir. Windows GUI 6. bölümde sınır klasörü, mekân JSON, isteğe bağlı ad eşlemesi ve çıktı üst klasörü seçilir. İş ayrı thread'de yürütülür, arayüzde özet ve rapor açma bulunur. Gerçek sınır/GUI denemesi yok; yeni CI bekleniyor.

- Windows paket CI 49736087995 derleme ve bütün offline kontrol adımları PASS; beklenen ikinci çalıştırma hatasının LASTEXITCODE=1 değeri workflow'a sızmış. Başarı yolu açık exit 0 ile düzeltilmiştir, gerçek hatalar throw ile başarısız kalır. Yeni CI bekleniyor.
- Masaüstü ayarları LOCALAPPDATA/LocalRadarRust/preferences.json içinde sürümlü yerel JSON olarak saklanır. Dosya yolları, bölge, filtreler, arama kelimeleri ve sürücü seçenekleri yüklenir; açık Kaydet/Yükle düğmeleri ve normal kapanışta değişiklik kaydı vardır. Tarama isteği, onaylar, işler ve kimlik bilgileri saklanmaz. Bozuk/başka işlemce değiştirilmiş dosyanın üzerine yazılmaz; eşzamanlı yazım için tam kilit yok. Rust round-trip testi eklendi; GUI testi bekleniyor.

- Masaüstü 7. bölüm: yerel kuyruk dosyası seçme, iş listesini inceleme, başlatma/devam, ayrı canlı tarama ve tekrar onayları, sonraki işe geçmeden duraklatma, tamamlanan/hatalı iş sayacı ve durum dosyasını açma. Dosyadan gelen canlı ve tekrar onayları sıfırlanır; duraklatma işareti açıkça kaldırılmadan devam etmez. Aktif işi zorla sonlandırmaz. Zamanlama/uyku engelleme/Telegram veya yayın yok. Birim testi eklendi, yeni CI bekleniyor.

- CI 49736896872 Windows/Linux başarılı (ilçe raporu). Masaüstü CI 49737364670/49737244937 Clippy field_reassign_with_default: profil yolu doğrudan struct initializer'a alındı, lint kapatılmadı. Yeni CI bekleniyor.
- Native GUI'de orijinal yarım kalmış istek dosyası seçilerek devam modu açılabilir; istek değiştirilmez, plan checkpoint ile eşleşmeli, aktif kilit veya tamamlanmış capture varsa reddedilir. Kullanıcı onayıyla `native-resume` aynı planı ve kilidi doğruladıktan sonra STOP işaretini kaldırır; normal native-capture STOP'u kaldırmaz. Değişmiş plan, aktif kilit, STOP ve başarılı devam sahte WebDriver testine eklendi. Gerçek tarayıcı testi yapılmadı. Ayar yüklenince kuyruk onayları da sıfırlanır.

- CI 49737245003 Windows/Linux başarılı (ayar kalıcılığı). Ayrı Windows x86_64 CLI PGO deneyi rust-pgo-windows.yml eklendi: normal release, llvm-profdata eğitim profili, profile-use derlemesi, aynı karşılaştırma betiğiyle bağımsız değerlendirme ve çıktı eşitliği. Sadece rapor yüklenir; normal GUI/CLI paketi ve main değişmez. Windows PGO sonucu henüz yok.

- CI 49737364794 Windows/Linux başarılı (kuyruk motoru). Native arama kaydırma sınırına geldiğinde durgunluk görülmediyse tamamlandı sayılmaz; son erişim kontrolü de yapılır. Kart linki ve checkpoint içeriği doğrulanır. `native-recover` {original_request,output} ile yalnız tamamlanmış aramaların kartlarını yeni dizine raw.json ve coverage.json olarak çıkarır; eksik arama ID'leri ve kapsama durumu raporlanır. Tarayıcı açılmaz, kaynak ve mevcut çıktı değişmez; aktif kilitte reddedilir. Masaüstü kurtarma düğmesi raw.json'u ham veri olarak seçer, coverage.json ayrı incelenir. Kaydırma durgunluğu tüm gerçek mekânların bulunduğunu kanıtlamaz. Yeni CI bekleniyor.

- CI 49737889369 ve 49738011819 Windows/Linux başarılı; native devam dahil. Windows GUI/CLI 49737889332 Clippy, derleme, SHA256, offline örnek ve üzerine yazmama kontrolü başarılı. ZIP: https://github.com/cisey/local-radar/actions/runs/49737889332/artifacts/16971087728 (8b222ac; native-recover içermez). Son native-recover CI 49738250411 ve masaüstü 49738250450 henüz doğrulanmadı.
- Windows PGO 49738011918 başarılı (f250f11, x86_64 CLI): sınıflandırma 40.48235 → 30.68655 ms (−%24,2); hazırlama 119.4698 → 108.8363 ms (−%8,9); EXE 7.104.000 → 6.206.976 bayt (−%12,6). Her iş yükünde çıktılar eşit. Normal dağıtım değiştirilmedi. PGO deneyleri sentetik, ağ/GUI/export dışı. Gerçek PC ve tam Python eşitliği onaylanmadı.

- CI 49738250411 ve masaüstü 49738250450 başarılı (native-recover dahil). Paket: https://github.com/cisey/local-radar/actions/runs/49738250450/artifacts/16971323855. Yeni `adaptive-review` çevrimdışı karar incelemesi: Python 100 kart / %30 dış oran, 17 zoom, 1500 görev ve çakışan alan / mevcut çocuk kuralları ayrı legacy sonucunda hesaplanır. Koordinatsız gözlem ve toplam bütçe aşımında öneri verilmez. Bu iki bilinçli fark raporda ayrıdır. Ağ, tarayıcı, URL üretimi veya otomatik tarama başlatma yok. Karşılaştırma testleri eklendi, henüz doğrulanmadı.

- `detail-merge` {records,details} ve `detail-report` {records,details,output}: mevcut yerel Telefon, Web, Adres2, Detay Tarihi bilgilerini sadece tam eşleşen harita bağlantısıyla birleştirir (sorgu kısmı hariç). Ad/koordinat tahmini yok, puan ve diğer alanlar korunur; eski tarih, aynı gün çelişkisi, mükerrer detay veya mekân, boş ve geçersiz değerler raporlanır. Mevcut değer boş veriyle silinmez. Yeni JSON rapor üzerine yazmadan oluşturulur. Bunlar yeni güvenlik kurallarıdır; eski Python detay fonksiyonu ile birebir davranış iddiası yoktur. Canlı detay toplama, GUI entegrasyonu ve gerçek veri doğrulaması yapılmadı. Entegrasyon testi eklendi, CI bekleniyor.

- Adaptif karar CI 49739480298 Windows/Linux başarılı. Masaüstü 8. Yerel mekân detayları: kaynak mekân ve detay JSON seçimleri, arka plan işçisi, ayrı rapor ve karar sayaçları, rapor açma ve ayar kalıcılığı eklendi. Rapor motoru her karar türünün sayısını döndürür. Kaynaklar değişmez; canlı veri toplanmaz. Yeni CI bekleniyor.

- Detay birleştirme ve sayaçları CI 49739936533 / 49740155632 Windows/Linux başarılı. İlçe denetimine kaynak il/ilçe ve hesaplanan sınır sonucunu karşılaştıran ayrı alanlar eklendi. Kaynak il/ilçe açıkça mevcutsa karşılaştırılır; O/I rehberinde c ve açık il alanı kullanılır. Sınır dışı koordinatlar kesin uyuşmazlık diye sayılmaz, inceleme ister. İl/ilçe uyuşmazlığı, eksik kaynak, eksik koordinat ve eşleşmeler ayrı sayaçlarda gösterilir. Kaynak değişmez. Yeni sentetik testler CI bekliyor. Bu coğrafi sınır kontrolü doğru işletme koordinatını doğrulamaz.

- CI 49740997316 Windows/Linux ve 49740997345 masaüstü başarılı; yeni il/ilçe karşılaştırması doğrulandı. ZIP: https://github.com/cisey/local-radar/actions/runs/49740997345/artifacts/16972402073 (72220b6).
- Gece kuyruğu için tek seferlik yerel zamanlama eklendi: Türkiye UTC+3 saati, gelecek 7 gün, uygulama açık olmalı, 5 dakika gecikme sınırı. Yalnız çevrimdışı import işleri; canlı izin saklanmaz ve canlı işler zamanlanmaz. Planlanan iş istek dosyaları başlama öncesi yeniden karşılaştırılır (kaynak veri içerikleri sabitlenmez); değişiklik, duraklatma veya kaçırılan saat başlatmayı reddeder. Kapanışta/iptalde plan silinir, kendiliğinden tekrar yok. Uyku engelleme, Windows görev zamanlayıcısı ve canlı gece taraması yok. Birim testleri eklendi; yeni CI bekleniyor.

- Gerçek Türkiye sınırları için ayrı Linux CI `rust-real-adm.yml`: eski Python'un kullandığı geoBoundaries gbOpen TUR ADM1/ADM2, sabit commit 9469f09592ced973a3448cf66b6100b741b64c0d, LFS SHA256 ve boyut kontrolü. ADM2 ilçelerinin tamamından eski GEOS ile oluşturulan iç noktalar + beş ülke dışı nokta karşılaştırılır. Kullanıcı/işletme verisi yok. Fark varsa CI başarısız, rapor artifact olarak tutulur; geometri onarımı ve sınır çakışması farkları gizlenmez. Kaynak CC BY 4.0: https://github.com/wmgeolab/geoBoundaries . Test sonucu henüz yok.

- CI 49742877085 gerçek ADM: 81 il, 973 ilçe, 978/978 eşleşme, 0 fark (1 cm mesafe toleransı). Python 1.993579 s, Rust 0.477446 s, geometri yükleme dahil, tek Linux ölçümü (4,18x). Rapor: https://github.com/cisey/local-radar/actions/runs/49742877085/artifacts/16973810768 . Sınır verileri gerçek, noktalar üretilmiş. Bu başarı gerçek mekân kimliği/koordinat doğrulaması değildir. Orijinal test korunarak her ilçenin en büyük poligonunun en uzun kenarında 0, ±0,5, ±25, ±250 m ofsetlerle 6811 yeni noktalı katı test eklendi. Eşit mesafeli sınır seçimi farklılıkları dahil bütün farklar raporlanır; ayrı edge-comparison.json. Sonuç bekleniyor.
- Kuyruk zamanlama CI 49742359300 Windows/Linux ve GUI/ZIP 49742359133 başarılı. ZIP: https://github.com/cisey/local-radar/actions/runs/49742359133/artifacts/16971649866 . Gerçek Windows kullanım testi yapılmadı.

- Katı sınır CI 49743306777 BAŞARISIZ: 6331/6811 eşit, 480 fark. 479 tam sınır (471 farklı ilçe seçimi, 8 sıfır/yakın kategori farkı), 1 +250 m Karkamış (249.99999999992232 / 250.00000000034208 m). Rapor: https://github.com/cisey/local-radar/actions/runs/49743306777/artifacts/16973711366 . Yeni rapor alanı boundary_distance_m ve review_reason ile sınır çizgisine veya 250/1000 m eşiğine 1 cm yakın noktalar boundary_uncertain_review olarak işaretlenir; ham atama ve katı parity ölçütü değişmez. Bu sayısal tolerans GPS/harita doğruluğu değildir. Yeni test ayrı edge-review.json ile katı farkların işaretlenip işaretlenmediğini ölçer; katı fark varsa CI yine başarısız. GUI sayacı eklendi. Sonuç bekleniyor.

- CI 49743881076 Windows/Linux ve masaüstü 49743880924 başarılı. Gerçek kenar CI 49743880902 katı eşitlik BAŞARISIZ: 480 fark aynen duruyor; 480/480 belirsizlik uyarısıyla işaretlendi, uyarısız fark 0, toplam uyarı 982. Rapor: https://github.com/cisey/local-radar/actions/runs/49743880902/artifacts/16972504420 .
- GUI'den aynı türde mevcut istek JSON dosyaları seçilerek yeni kuyruk oluşturulabilir; şema doğrulanır, mükerrer dosya reddedilir, ayrı klasör ve sıra numarası, canlı izin ve tekrar onayı kapalı. Yeni kuyruk kendiliğinden çalışmaz. Duraklatma kaldırma işlemi aktif kuyruk kilidinde reddedilir; boş olmayan veya sembolik bağlantı olan marker silinmez. State sidecar giriş çakışmaları kontrol edilir. Testler eklendi; CI bekleniyor. Karma türde kuyruk elle JSON gerektirir.

- Kuyruk test CI 49752450552 Clippy cloned_ref_to_slice_refs nedeniyle başarısızdı; assert değiştirilmeden std::slice::from_ref kullanıldı (f841a5e). Yeniden test bekliyor.
- `native-details` deneysel CLI: endpoint, browser, workspace (yeni mutlak klasör), links (1–20 açıkça seçilmiş benzersiz Google Maps yer URL), allow_live=true. Yerel WebDriver, tek görünür tarayıcı, 1,5 s bekleme, eski Python telefon/web/adres seçicileri. Sayfa URL'si sorgu kısmı dışında aynı kalmalı, tanınmayan sayfa, erişim engeli, yönlendirme veya STOP durumunda durur. details.json ve coverage.json tamamlanan gözlemleri korur; ayrı detail-report ile işlenebilir. İki dosya tek transaction değildir. Başarısızlıkta coverage ile detay satırları kontrol edilmeli. GUI, gerçek DOM ve gerçek canlı test yapılmadı; sahte localhost protokol testi eklendi. Canlı tarama başlatılmadı.

- Native detay GUI (9. bölüm): açıkça seçilen 1–20 URL, onay URL listesi/sürücü adresi/tarayıcıya bağlı ve tek kullanımlık, kalıcı ayarlara yazılmaz. Durdurma, kapsam ve detay dosyalarını açma, kısmi detay dosyasını yerel rapora açık seçimle aktarma. Gerçek Chromium üzerinde sentetik detay DOM testi eklendi; görünmeyen öğeler ve başlık reddedilir. Canlı Google testi yapılmadı. Yeni CI bekliyor.

- Native detay GUI/CLI: CI 49753665677, Chromium 49753665795 ve Windows ZIP 49753666323 başarılı (sentetik, gerçek canlı değil). Paket https://github.com/cisey/local-radar/actions/runs/49753666323/artifacts/16978455531 .
- `adaptive-seed` (areas,keywords) kök hücre ve arama listesi üretir. Native checkpoint artık her tamamlanan aramanın kart bağlantılarını ayrı saklar; eski checkpoint'ler normal resume için okunur ama eksik arama kanıtından adaptif plan çıkarılmaz. `adaptive-next` (seed,workspace) ilk kök planı yeniden kurar, kilit altında tamamlanmış arama kanıtını kontrol eder, hücre/kelime bazında alt hücre önerir. 100 üzeri takip işi varsa hiçbir yürütülebilir liste dönmez; öneriler raporda kalır. Tek ek aşama, CLI ve çevrimdışı; yeni planın native request olarak ayrı hazırlanıp onaylanması gerekir. Otomatik özyineleme, GUI ve gerçek canlı test yok. CI bekliyor.

- Masaüstü native bölümüne iki aşamalı adaptif plan hazırlama eklendi. adaptive-session.json ve orijinal istek aynı klasörde saklanır; takip planı ilk checkpoint ve arama listesiyle doğrulanır, filtreler orijinal istekten korunur. Yeni çalışma/çıktı klasörü; ayrı yoğunluk raporu, aday yoksa veya 100 üzeriyse yürütülebilir plan yok. Her aşama mevcut ayrı native onayını gerektirir. İki çıktı henüz otomatik birleşmez, otomatik özyineleme yok. Birim testleri eklendi; CI bekleniyor.

- Adaptif kök/takip planı CLI ve masaüstü hazırlama motoru Windows/Linux CI 49755639447 / 49756268445 başarılı. `adaptive-merge` ve GUI birleştirme: orijinal oturum, tamamlanmış kök checkpoint ve tam eşleşen takip isteği gerekir. Her iki checkpoint içindeki tüm kartlar arama kanıtına bağlı olmalıdır. Aynı bağlantıda ilk aşama korunur, farklı kart içerikleri raporlanır; normal pipeline filtreleri ve tekilleştirme orijinal istekten kullanılır. Yeni bundle içinde adaptive-coverage.json oluşturulur; kaynak dosyalar değişmez, iki planın tamamlanması kapsamın eksiksiz olduğunu kanıtlamaz. Yeni CI bekliyor.

- Windows GUI kuyrukta tek seferlik isteğe bağlı otomatik uyku engelleme eklendi (keepawake =0.6.1, Windows desktop özelliğine özel, https://docs.rs/keepawake/0.6.1/keepawake/). İşçi thread'inde idle=true/display=false/sleep=false; guard işlem bitince veya hata/panic durumunda düşer, güç planı değiştirilmez. Başlatma hatası kuyruğu başlatmaz. Zamanlama beklerken uyku engellenmez, elle uyku/kapak kapanması engellenmez; kullanıcı PC testi gereklidir. Yeni derleme bekliyor.

- Tek seferlik native kuyruk zamanlama: yalnız fresh native/import, hibrit yok, toplam en fazla 100 native arama, harici manuel dosya veya resume yok. Plan dosyası baytları RAM'de 16 MiB sınırla tutulur, native URL'ler ayrı önizlenir, ayrı onay gerekir; planlama/başlama ve her iş öncesi dosya değişikliği kontrolü, yürütme yalnız onaylanan baytlardan. Offline kaynak veri dosyaları anlık okunur. Uygulama kapatılınca plan kaybolur, uyku sırasında tetiklenmez. Birim testleri eklendi; CI ve gerçek PC bekliyor.

- İsteğe bağlı tek seferlik Telegram kuyruk sonu bildirimi: LOCAL_RADAR_TELEGRAM_TOKEN ve LOCAL_RADAR_TELEGRAM_CHAT_ID ortam değişkenleri, GUI onayı; yalnız özet durum ve sayılar, dosya yolu/mekân/hata metni gönderilmez. Sabit HTTPS Bot API, yönlendirme yok, 10 s timeout, ücretli yayın false, otomatik tekrar yok. Token ayar/log/repoya yazılmaz; gerçek Telegram isteği CI'da yok. Yerel HTTP protokol testleri (200 ok true/false, 429, 302) eklendi. Bildirim hatası kuyruk sonucunu değiştirmez. CI bekliyor.

- Native zamanlama CI 49759528474 Windows/Linux ve masaüstü 49759528483 başarılı. Paket https://github.com/cisey/local-radar/actions/runs/49759528483/artifacts/16978629619 . Zamanlamadan sonra normal queue-run için istek dosyası okuma hatasının state'e yazılmadan durması regresyonu tespit edildi; normal queue-run hatası eski davranış gibi kaydedilir, import devam eder/capture durur. Frozen plan değişikliği yine başlamadan reddedilir. Yeni regresyon testleri eklendi, CI bekliyor. [Bağımsız denetim matrisi](INDEPENDENT_AUDIT.md) 20 başlık ve mevcut kanıtlar/eksikler.

- Telegram CI 49760293748 Windows/Linux ve Windows paket 49760294284 başarılı. ZIP 16980293646 indirildi, 9.261.932 bayt, SHA256 32e73eb495b779781e0ee57734c197ec190a4fd532071ffb5dab95e3ea1d952a; CRC, iki EXE SHA256, PE x64 ve BUILD commit doğrulandı. EXE çalıştırılmadı. Cargo.lock depoda yok; yeni CI eksikse üretir, test/Clippy/build --locked, lock ve bağımlılık ağacı pakette, ayrı hash ve check-report.json. Lock henüz depoya sabitlenmedi; sonraki adım CI çıktısını aynen commit etmek. Bağımlılık güvenlik denetimi henüz yapılmadı.

- Linux Cargo.lock artefaktı 16982045765 indirildi: 99.013 bayt, 390 paket, SHA256 7f4f2db4d830d21903591e4301058ebef6c5b13c371fae7129575ca609d50a72, yalnız crates.io ve yerel paket. Tam baytları korumak için tek seferlik CI import (sadece rust-migration, sabit eski HEAD/artefakt/hash, non-force push, yalnız Cargo.lock). Import henüz doğrulanmadı; iş bitince geçici workflow kaldırılacak. RustSec cargo-audit 0.23.0 için salt-okunur kontrol eklendi; --deny warnings, JSON artefakt, istisna yok. Lock commit sonrası audit çalıştırılmalı; güvenlik sonucu henüz yok.

- Lock import 49762874320 BAŞARISIZ: checkout derinliği 1 olduğu için HEAD^ okunamadı. Dosya/hash koruması değiştirilmeden fetch-depth 3, önceki ve orijinal commit zinciri doğrulaması eklendi. RustSec geçici olarak aynı SHA256 doğrulanmış artefaktı salt-okunur kullanabilir; raporda tracked_lock=false belirtilir. Kilit depoya girince geçici import ve fallback kaldırılmalı. Güvenlik sonucu henüz yok.

- Lock import 49763447410 başarılı, Cargo.lock commit 7f5017b3df15d31aa95791120865f386ab87bcb9. Geçici yazma yetkili workflow kaldırıldı; migration/desktop/security CI tracked lock gerektirir. Paket kontrolü 49762133389 başarısız (PowerShell parser, hatalı metin değişimi); kontrol orijinal çalışan betikten yeniden oluşturuldu, commit/hash/lock doğrulaması ve parse ön kontrolü var; yeni paket CI bekliyor. Test beklentisi düşürülmedi. RustSec sonucu henüz yok.

- RustSec 49763731064: 0 bilinen açık, 5 unmaintained uyarısı (chrono, ttf-parser, zbus_names, zvariant, zvariant_derive); strict başarısız, istisna yok. Artifact 16982216615. Ayar kayıtlarında tam bayt karşılaştırması ve cooperative lock, kaybolan/değişen dosyayı reddetme, yeni dosyada no-clobber, kapanışta hata görünür ve açık vazgeçme. Kuyruk state/lock/stop ve iş isteği yolları canonical kimlikle tekrar denetlenir; symlink/dizin reddi. Hardlink ve iş isteğinin içindeki tüm transitive dosya çakışmaları henüz kapsam dışı. Yeni testler CI bekliyor.

- `adaptive-chain` CLI: seed ve sıralı 1–5 mutlak workspace ile her tamamlanmış planı baştan doğrular; sonraki plan önceki hücreye ait kayıtlarla hesaplanır. Stage başına en çok 100, toplam 500 arama, aynı çalışma alanı ve plan uyuşmazlığı reddedilir. Beş aşama veya bütçe sınırında yürütülebilir liste yok; kapsama tamlığı iddia edilmez. Üç aşama sentetik test eklendi; CI bekliyor. GUI henüz iki aşamalı, otomatik canlı yürütme yok.

- Chain JSON map anahtar iterasyonu serde_json Map API ile uyumlu hale getirildi; kuyrukta bulunmayan üst dizindeki istek eski hata kaydı akışına bırakılır. Tracked lock ile full CI 49763730836 Windows/Linux başarılı. RustSec genel denetim değişmedi; Windows desktop ve Linux CLI hedef cargo tree ile advisory reachability JSON ekleniyor. Sonuç bekliyor; hedef dışında olması strict uyarıyı kapatmaz.

- Tracked lock Windows package 49763730794 başarılı; artifact 16983306647 indirildi: 9.291.951 bayt, ZIP SHA256 b7b4e1bbc5ea5f4744cffafa458f4facc659f3ee72e1afeab59ce9296b141493. CRC, iki EXE SHA256/PE x64, dependency dosyası hash'leri ve check-report doğrulandı. EXE çalıştırılmadı. Windows lock 3.987 CRLF satırından dolayı byte hash farklı; LF dönüşümü özgün SHA256 ile eşit ve TOML birebir aynı. .gitattributes LF ve git blob byte kontrolü eklendi; cargo tree --color never. Windows tree'de chrono/ttf-parser var; üç zbus/zvariant uyarısı yok (strict all-target başarısızlığı devam). İlk adaptif chain derlemesi 49765051660 into_keys nedeniyle başarısız, 9b76bc4 düzeltmesi ve yeni test bekliyor.

### Çok aşamalı adaptif çevrimdışı birleştirme

`local-radar adaptive-chain-merge --file istek.json`: `session` kök adaptive-session.json dosyası, `followups` kök dışında kronolojik tamamlanmış workspace klasörleri (0–4), `output` yeni mutlak çıktı klasörü. Aynı doğrulanmış snapshot verisinden birleşik raporlar oluşturulur; ilk gözlem korunur, çelişkiler ve kapsama ayrıca raporlanır. GUI'de sıralı klasör listesinden çalışır. Canlı tarama başlatmaz, yayın yapmaz. Kısmi/yanlış sıra/tekrar reddedilir. Üç aşamalı entegrasyon CI bekliyor; gerçek PC testi yapılmadı.

### Zamanlanmış çevrimdışı Python fixture

Ayrı inceleme/onay ile native, import ve yerel fixture capture işleri aynı kuyrukta planlanabilir. Fixture için Python EXE, köprü betiği, ayar ve fixture dosyası toplam snapshot bütçesi içinde kontrol edilir. Başlangıçta ve ilgili iş öncesinde değişiklik reddedilir. Güvenilir yerel Python ve betik seçilmelidir; tam çalışma ortamı izolasyonu değildir. Canlı Python/resume/manuel capture zamanlanamaz. Yeni testler CI bekliyor.

## İlçe sınırı uyumluluk raporu (isteğe bağlı, yerel)

Masaüstünde **6. Yerel ilçe denetimi** altında ADM1/ADM2 klasörü, mekân JSON, çıktı üst klasörü, güvenilir yerel Python ve rust-migration kaynak klasörünü seçin. Python ortamında Shapely kurulu olmalıdır; GUI ve CLI EXE aynı klasörde bulunmalıdır. **Rust / Python GEOS uyumluluk raporu** yalnız yerel dosyaları karşılaştırır. Kaynak mekânları ve yayınlanan Atlas'ı değiştirmez.

Saf Rust karşılaştırmasında gerçek Türkiye sınırlarından üretilen 6811 örnekte 480 fark görülmüştür. Ayrı uyumluluk raporunda GEOS 3.14.1 ile 480/480 fark doğrulanmış adaylardan çözülmüştür; 6331 doğrudan eşleşme, 0 çözümsüz (49805255721). Strict test kırmızı kalır. Bu sınır örnekleri gerçek işletme verisi değildir.

Yeni GUI/CLI wrapper ayrı CI ve gerçek PC kabul testine tabidir. Son durum: [STATUS](STATUS.md), [kabul denetimi](ACCEPTANCE_AUDIT.md), [PC testi](windows/PC-TEST.md).


- 8998934: 49806248939 Windows/Linux 52 Rust unit + 1 doctest, localhost 250 arama resume (249 tamamlanmış + 1 gerçek localhost double araması), GEOS wrapper sentetik karşılaştırma, tüm diğer entegrasyonlar SUCCESS. 49806248899 Windows desktop 52 unit, Windows-idle 2 unit+1 compile-fail doctest, Clippy/release/paket SUCCESS. 49806143794 gerçek 6811 edge wrapper 6331 doğrudan, 480 GEOS, 0 çözümsüz; saf Rust 480 fark nedeniyle strict FAILURE. 
- 8998934 Windows artifact 17005500281 indirildi; CRC, PE x64, manifest ve iki EXE SHA256 doğrulandı. ZIP dcbbff0df0882d91cfa84f40f7500aa6732046e6aaece024a51a85f2b5a1086c; GUI 823df55f9754ed269bf6a0cf8adbedb93a996a06d61a47e9bde7973ba759e695; CLI 5ab37b437c1a73acbdc1e75c601288ac1624768ffaa06b22d18b576daed4a8ca. Offline bundle 2 kayıt/overwrite PASS, GUI/live/merge yetkisi yok.
- 420bee8: Rust GEOS rapor doğrulayıcı artık salt sayaç değil, strict mismatch index/atama tutarlılığı, kategori/mesafe, izinli sınır sebebi ve oracle adayını tekrar denetler; mutasyon testleri var. 8172578: Windows ZIP'e aynı commit'in 13 dosyalık isteğe bağlı python-source klasörü, SHA256 manifesti, GUI kaynak seçme kısayolu; paket kontrolü eksik/eklenmiş/değiştirilmiş kaynakları reddeder. Ayrı CI testi taşınmış gerçek Python bridge fixture çalıştırır; Python veya tarayıcı yüklemez. 74e2fbf: GEOS raporuna iki oracle kaynak dosyasının ve site_names dosyasının SHA256 kanıtı. Yeni CI 49810472901/49810472771/49810472939 bekliyor. Bağımsız denetim için sabit kod commit'i 74e2fbf; main değişmedi.

## 16 Aralık bağımsız denetim sonrası

Denetçi 74e2fbf için CLI koşullu kabul, Windows paket ret, main ret verdi. LR-21–23 ve LR-02–05 düzeltmeleri, 23 bulgunun tamamı ve açık kabul şartları [AUDIT_TRACKER.md](AUDIT_TRACKER.md) içinde. Önceki başarı notları ilgili tarihsel commit'e aittir. Yeni ZIP henüz kabul edilmedi.

## Çıktı klasörü tamamlanma kontrolü

PowerShell: `'"C:/LocalRadar/sonuc"' | .\local-radar.exe bundle-check`. JSON string olarak mevcut çıktı klasörünü verin. Komut kaynakları değiştirmeden tamamlanma işareti, manifest, zorunlu dosyalar ve JSON kayıt sayısını kontrol eder. İçerik doğruluğu veya canlı tarama kabulü değildir. Hata kodu sıfır değilse paketi tamamlanmış kabul etmeyin.

Güncel, tek sayfalık [Windows kabul kontrolü](windows/PC-ACCEPTANCE-CURRENT.md); tarihsel PC-TEST.md ile karıştırmayın.

**İkinci bağımsız denetim:** [SECOND_AUDIT_REQUEST.md](SECOND_AUDIT_REQUEST.md) — sabit f78b26b adayı, doğrulanmış ZIP, main onayı yok.

## bundle-check kapsamı (LR-26)

Bu komut **çıktılar mevcut, belirtilen JSON'lar okunabilir ve kayıt sayısı tutarlı** denetimidir. XLSX/CSV/KML/HTML dosyalarının içeriğini veya SHA-256 değerlerini doğrulamaz. Bozuk fakat boş olmayan bir XLSX bu yapısal denetimden geçebilir. Excel'de açma ve içerik kontrolü ayrı kabul adımıdır; dosya bütünlüğü isteniyorsa güvenilir orijinalden alınmış ayrı özetlerle karşılaştırın. Bu sınırlama bilinçli olarak korunur; tam içerik denetimi başarılı sayılmaz.

LR-30: Aynı il veya ilçe rehberi içinde yinelenen Atlas kimliği varsa önizleme hata verir. Hata metnindeki kimliği kaynak kopyada inceleyin; hangi kaydın doğru olduğuna karar vermeden silmeyin veya yayınlamayın. Ayrı kaynakların normal birleştirme işlemi değişmedi. LR-29/30 güncel durum ve CI: [AUDIT_TRACKER.md](AUDIT_TRACKER.md).
