# Local Radar Rust — kabul durumu (16.12.2026)

**Main'e merge YASAK.** Kullanıcının gerçek Windows PC testi ve açık ayrı onayı olmadan ana dal, üretim yayını veya Lezzet Atlası güncellemesi yapılmaz.

## Doğrulanmış
- Python/Rust temel veri, ham hazırlama, rapor, HTML/Excel/CSV/KML, manuel ve havuz karşılaştırmaları: [Windows/Linux CI 49760293748](https://github.com/cisey/local-radar/actions/runs/49760293748).
- Yerel WebDriver protokolü ve Chromium DOM örneği: [49734311364](https://github.com/cisey/local-radar/actions/runs/49734311364). Gerçek web taraması değil.
- ADM1/ADM2: [gerçek Türkiye sınır testi](https://github.com/cisey/local-radar/actions/runs/49742877085), 81 il, 973 ilçe, 978/978 üretilmiş nokta eşit, 0 fark; geometri yükleme dahil Python 1,994 s / Rust 0,477 s. Gerçek işletme noktaları değil.
- [Birleşik Windows ZIP](https://github.com/cisey/local-radar/actions/runs/49763730794/artifacts/16983306647), b17a656, tracked lock, iki EXE; CRC, SHA256, PE x64 ve dependency hash doğrulandı. Windows CRLF normalize edilince özgün lock eşit; LF sabitleme CI bekliyor.
- [Performans](https://github.com/cisey/local-radar/actions/runs/49733846671): 10.000 ham karttan 8.786 eşit kayıt; Windows 2,93x, Linux 4,29x. Ağ/GUI/export ölçülmedi.

## Kısmi veya doğrulama bekleyen
| İş | Durum | Kabul ölçütü |
|---|---|---|
| Atlas Şema v2 ve indeks | Windows ve Linux sentetik karşılaştırma başarılı | Kullanıcının yerel il kopyasıyla karşılaştırma |
| PGO | Linux CLI deneyi başarılı: sınıflandırma süresi −%13,6, hazırlama −%10,2, dosya boyutu −%7,9 | Windows CLI: sınıflandırma −%24,2, hazırlama −%8,9, EXE boyutu −%12,6; her iki platformda çıktılar eşit; normal paket değişmez |
| Windows arayüz | Derleme, Clippy ve offline paket kontrolü başarılı; gerçek PC testi yok | [PC-TEST.md](windows/PC-TEST.md) |
| Native tarama | Sınırlı sabit plan, yerel test; açık devam CI başarılı; kısmi veri kurtarma CI başarılı | İzinli küçük canlı deneme, hata/durdurma/devam kontrolü |
| Gece taraması | Yerel ardışık kuyruk CI ve GUI başarılı; tek seferlik offline zamanlama CI ve GUI başarılı; kuyruk oluşturma/marker koruması CI başarılı | Gerçek PC'de devam ve hata senaryoları; isteğe bağlı uyku engelleme Windows derlemesi başarılı, donanım testi yok, native zamanlama/plan bayt koruması Windows/Linux ve GUI CI başarılı; eksik istek dosyası regresyonu Windows/Linux CI başarılı; hibrit zamanlama eksik; Telegram yerel HTTP ve Windows derlemesi başarılı; gerçek gönderim yok |
| Gerçek ilçe | Yerel GeoJSON okuyucu + yerel karşılaştırma aracı (sentetik CI başarılı), GUI rapor üretimi eklendi; kaynak il/ilçe karşılaştırması CI başarılı | 978/978 gerçek sınır üzerinde üretilmiş nokta eşit; 6811 kenar/ofset testi BAŞARISIZ (6331 eşit, 480 fark); 480/480 fark uyarıyla işaretlendi; katı eşitlik başarısız kalıyor; gerçek mekân verisi ve GEOS onarım/cache karşılaştırması eksik |
| Adaptif ızgara ve detay | Çevrimdışı adaptif karar CI başarılı; çevrimdışı detay birleştirme/sayaç CI başarılı; masaüstü derlemesi başarılı; native detay CLI ve GUI eklendi; yerel protokol/Chromium detay DOM testleri başarılı; adaptif kök/takip plan motoru Windows/Linux CI başarılı; GUI hazırlama motoru CI başarılı; çevrimdışı birleştirme Windows/Linux ve Windows paket CI başarılı, otomatik canlı adaptif/gerçek PC testi eksik | Mevcut davranışın izinli örneklerde doğrulanması |
| Yayın | Kapalı | Şema ve indeks yerel önizlemeleri; ayrı kullanıcı onayı olmadan push yok |

PGO bir kabul şartı değildir. Performans avantajı kanıtlanmadıkça optimizasyonlu derleme normal dağıtıma girmez. Gerçek kullanım testleri yapılmadan tam eşitlik iddia edilmez. Yeni geliştirmeler ve CI sonuçları [README.md](README.md) ve migration_telemetry.json'da tutulur.

Bağımsız denetim için [20 maddelik kontrol listesi](INDEPENDENT_AUDIT.md).

Cargo.lock / bağımlılık ağacı paket kanıtı ve --locked CI eklendi (CI bekliyor); lock henüz depoya sabitlenmedi, güvenlik denetimi yapılmadı.

Linux lock artefaktı 16982045765 indirildi, SHA256 doğrulandı (390 paket). Tek seferlik lock import ve RustSec kontrolü eklendi; lock commit ve güvenlik sonucu bekleniyor.

İlk lock import başarısız (49762874320: shallow checkout). Commit zinciri kontrolü korunarak düzeltildi; RustSec aynı hash doğrulanmış artefakt üzerinden başlatılıyor. Lock hâlâ depoda yok.

Cargo.lock depoya sabitlendi (7f5017b3df15d31aa95791120865f386ab87bcb9); geçici import kaldırıldı. Windows paket kontrolü 49762133389 parser hatasıyla başarısız, düzeltilmiş betik CI bekliyor. RustSec sonucu bekleniyor.

RustSec 49763731064: 0 açık, 5 bakım uyarısı, katı kontrol başarısız. Ayar kaybı ve kuyruk yolu çakışması korumaları eklendi (CI bekliyor).

Adaptif chain CLI: 1–5 tamamlanmış aşama, sonraki planın çevrimdışı üretimi ve toplam kapsam sayacı (CI bekliyor); GUI iki aşamalı, otomatik canlı tarama yok.

Tracked lock Windows/Linux CI 49763730836 başarılı. RustSec hedef bağımlılık grafikleri eklendi; strict başarısızlığı değişmedi.

İlk chain derlemesi 49765051660 Map API hatası nedeniyle başarısız; 9b76bc4 düzeltildi, test bekliyor. Windows bağımlılık ağacında chrono ve ttf-parser görülüyor, diğer üç uyarı görülmüyor; katı denetim başarısız.

- CI 49765875984 Windows/Linux başarısız: adaptive_stage_integration.py yanlış kimlik negatif fixture'ı ortak listeyi değiştiriyor (KeyError: wrong). 06cfa57 fixture izolasyonu, çıktı yokluğu ve bozuk checkpoint reddi eklendi; mevcut beklentiler korunuyor. CI 49773465600 henüz sonuçlanmadı.
- d208f96: tamamlanmış en fazla beş aşamadan sonraki planı çevrimdışı hazırlayan masaüstü backend'i; ayrı çıktı, kaynak korunması, yanlış/tekrar klasör reddi. 668366b: Windows arayüzü sıralı dört ek klasör seçimi ve sonraki plan düğmesi. CI 49773651231 bekliyor; gerçek PC testi yok. Otomatik canlı yürütme ve beş aşamalı toplu çıktı birleştirme henüz yok.
- c8461d2 Windows paket CI 49765875908 başarılı; aynı commit'te migration ve strict RustSec başarısız. Bu sonuçlar yeni GUI kodunu doğrulamaz.

- d478fd5/24e3b00/c5dc1d5: aynı doğrulanmış checkpoint verisinden 1–5 aşamanın çevrimdışı birleşik çıktısı; CLI adaptive-chain-merge, GUI seçilen aşamaları birleştirme. İlk gözlem korunur, çelişki ve tekrar sayıları, sonraki plan durumu raporlanır. a016c14 üç aşama ve olumsuz örnekleri (yanlış sıra, kısmi/tekrar, iç çıktı, mevcut hedef) test eder. CI 49774165416, Windows paket 49774165458 henüz sonuçlanmadı. Otomatik canlı yürütme yok. Önceki iki aşamalı merge korunuyor.

- 06cfa57 CI 49773465600 Windows/Linux ve paket 49773465452 başarılı; 668366b planlama CI 49773651231 başarılı. Çok aşamalı birleştirme için ayrı CI 49774165416 bekleniyor.
- e811402/80bf915/52f4c37/190487d: açık onaylı çevrimdışı Python fixture zamanlama (native/import ile karışık kuyruk mümkün), Python EXE, köprü, config ve fixture dosyaları 16 MiB toplam snapshot bütçesinde; zaman geldiğinde ve iş öncesinde bayt/yol kontrolü. Canlı Python, resume ve manuel dosyalı capture hâlâ reddedilir. Python ortamı ve import edilen modüller sandbox değildir, kontrol ile süreç açılışı arasındaki yarış tamamen kapanmadı. Sentetik olumsuz senaryolar ve gerçek yerel Python fixture→Rust export testi eklendi; CI bekleniyor. Gerçek PC testi yok.

- 668366b Windows paket 49773651458 başarılı. 49743306777 eski gerçek ADM logu: 479 fark sıfır ofset (sınır), 1 fark +250 m; ±0.5, ±25, -250 m fark yok. 38df23d/9c7696f: sıfır uzaklıkta gerçek iç bölge, yalnız sınır teması olan adaydan önce seçilir; b0f4d63 örtüşen ilçe için Shapely oracle testi. 39482de geometri değişiminde strict gerçek ADM tekrar çalışır ve --locked kullanır. Yeni fark sayısı CI bitmeden bilinmiyor; GEOS onarımı/cache ve gerçek mekân testi açık.

- 49774165416/49774165458: çok aşamalı birleştirme Windows/Linux ve masaüstü paket CI başarılı. 49774839460/49774839491: fixture zamanlama ve Windows paketi başarılı; iki platformda 40 Rust birim testi ve 1 doctest, gerçek fixture köprüsü ve bağımlılık değiştirme testleri geçti. 49775319080: gerçek ADM katı eşitliği hâlâ başarısız, 6331/6811 eşit, 480 fark (479 sınır, 1 +250 m), 480/480 review, 982 review satırı. Strict interior düzeltmesi fark sayısını azaltmadı.
- 16cc19e/5583c5c/c921f79: sınır/mesafe eşiğinde 1 cm içindeki aday ilçeler ayrı raporlanır; katı sonuç ve tolerans değişmez. Gerçek ADM testinde Python oracle adayının listede bulunup bulunmadığı ayrıca sayılır; CI 49777177641 bekleniyor. 9f1dd43: RustSec advisory ID, başlık, hedefte erişilebilirlik ve ters bağımlılık zincirleri görünür log/artefakta yazılır; strict denetim korunur, 49777144060 bekleniyor.

- 49777177641: 978/978 interior/external eşit; strict 6331/6811, 480 fark değişmedi, 480/480 Python seçimi yeni aday listesinde mevcut. Bu katı eşitlik başarısı değildir. 49777177602/49777178021 normal CI ve Windows paket başarılı. 49777144060 RustSec: 0 açık, 5 bakım uyarısı; chrono doğrudan iki hedefte, ttf-parser Windows eframe→egui→epaint→ab_glyph→owned_ttf_parser zincirinde, zbus_names/zvariant/zvariant_derive iki hedefte yok. Strict başarısız.
- a47fbc2/586f410/cbb47b5: chrono manifest ve lock'tan kaldırıldı; dar kapsamlı Gregorian tarih ve UTC+03:00 SystemTime zamanlama, tarih sıralama/guide/detail/Atlas/GUI/native tarih uygulamaları taşındı. 400 yıllık roundtrip, artık yıl/invalid date, UTC oracle, 7 gün ve 5 dakika sınır testleri ekli. Tarih aralığı 1–9999, sabit +03:00, genel timezone kütüphanesi değil. a47fbc2 sonrasında native tarih kullanımı 586f410 ile düzeltildi. Yeni tam CI ve RustSec sonucu bekleniyor; diğer dört bakım uyarısının giderildiği iddia edilmez.

- cbb47b5 CI 49779784570 Linux başarılı (43 test + 1 doctest, tüm entegrasyonlar), Windows 42/43: 1 ns SystemTime farkı Windows 100 ns çözünürlüğünde temsil edilemiyor. 62d302b test 100 ns ve ayrı later>cutoff assertion ile düzeltildi, üretim 300 s kuralı değişmedi; CI 49781172143/49781171941 bekliyor. 49779691549 RustSec 0 açık, 4 bakım uyarısı: chrono uyarısı kalktı, strict hâlâ başarısız.
- dafe1af/5971ce4/2b7e4f5/97e94c9: keepawake yerine Windows'a özel local-radar-windows-idle crate; worker thread'de SetThreadExecutionState(ES_CONTINUOUS|ES_SYSTEM_REQUIRED), Drop'ta ES_CONTINUOUS, !Send/!Sync ve nested guard reddi. Uygulama crate'lerinde forbid(unsafe_code) korunur; ayrı crate'te iki belgelenmiş FFI unsafe çağrısı var. Microsoft dokümanı: https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-setthreadexecutionstate . Ekran/away/power-plan değişimi yok; gerçek donanım kabulü zorunlu. İlk elle budanmış lock CI 49781332707/49781332724/49781332685 --locked reddiyle başarısız, üç bakım uyarısının kalktığı doğrulanmadı. d144ccf salt okunur geçici checkout'ta Cargo lock uzlaştırma farkını ve hash'ini üretmek için eklendi; strict workflow değişmedi. Yeni Windows API smoke/compile-fail/Clippy bekliyor.

- 49781537774 geçici lock uzlaştırma başarılı; Cargo'nun çıkardığı fark (objc2 feature kenarları, tracing-attributes ve son boş satır) d71bc64 ile birebir uygulandı, Git blob 69c48f86e381d8805b788818049e4a699070990d CI diff 69c48f8 ile eşleşiyor, CI SHA256 d95f1def366a08cac65cf2e42d20e8ce2752f87fde0d17fc2dd022c8366eeefd. Geçici workflow kaldırıldı. Yeni strict tüm platform CI ve RustSec sonucu henüz bekleniyor.

- 62d302b CI 49781172143/49781171941 başarılı. d71bc64 CI 49781682304 ve Windows paket 49781682547 başarılı: her platform 43 Rust test+1 doctest, Windows idle crate 1 API smoke+1 compile-fail doctest, strict Clippy ve paket doğrulaması geçti. Gerçek PC uyku davranışı hâlâ test edilmeli. 49781682282 RustSec 0 açık, 1 bakım uyarısı (ttf-parser); chrono ve zbus ailesi kaldırma doğrulandı. Strict audit kırmızı. 49781682467 gerçek ADM strict başarısız.
- ca637223: ayrı salt okunur CI deneyi, eframe 0.34.1 font stack (Skrifa/vello_cpu), geçici checkout manifest/UI/lock değişimi, strict Clippy, Windows build ve RustSec; mevcut dağıtım manifesti ve lock değiştirilmedi. Kaynak: https://github.com/emilk/egui/releases ve https://docs.rs/eframe/0.34.1/eframe/trait.App.html . CI 49783312097 bekleniyor. Font uyarısı giderilmiş sayılmaz.
- c5c1db9/fb7b645/a7cc143/882b190: planlanan offline import için 64 MiB toplam ham/manuel snapshot (16 MiB request/fixture bütçesi ayrı); geçerli istek şeması, var olan absolute giriş/yeni absolute çıktı, dosya değişikliğinde reddetme ve exact snapshot ile çalışma. Geçmiş {} fixture yerine geçerli örnek kullanıldı, zamanlama assertion'ları korunuyor. Ham/manuel değişimi, başarılı çıktı, karışık import/fixture/import sırası testleri eklendi. CI bekleniyor. Canlı Python zamanlaması hâlâ yok; normal anlık importta yeni snapshot sınırı uygulanmaz.

- fffbd99/9eef3cc: planlama öncesi state/stop/lock ile ham/manuel/fixture ve request dosyalarının canonical path çakışması, iki işin output/workspace/log çakışması ve sonradan oluşturulan çıktı reddedilir. Planlanan hedeflerin üst klasörü mevcut olmalı. 2399c95/80b9450: ham JSON (boş/bozuk/reçete dışı), manuel array ve rapor tarihi onay öncesi doğrulanır. Snapshot veri testleri ve preflight negatif testleri eklendi. CI bekleniyor. Hardlink ve kötü niyetli dış süreç yarışına karşı tam izolasyon değildir; normal anlık işlerin davranışı değişmedi.
- 49783523976 Linux karma snapshot CI başarılı, Windows testleri henüz sürüyor; 49783312097 eframe 0.34.1 ayrı deneyinde strict Clippy ve Windows release build başarılı, RustSec bekleniyor. Mevcut uygulama font bağımlılığı değiştirilmedi.

- 49783523976 karma snapshot Windows/Linux migration CI başarılı. 0349e42/8afe6db: GUI'de tür seçerek birden fazla dosya grubu ekleme, yukarı/aşağı sıralama, silme, ayrı taslak kaydetme; backend create_mixed_desktop explicit kind ve sıra korur, duplicate/yanlış şema reddeder; kayıt canlı izin vermez. Taslak yalnız bellekte, kayıt mevcut kuyrukta değişiklik yapmaz, yeni queue.json üretir. CI bekliyor; gerçek GUI testi yapılmadı. Canlı Python gece zamanlaması hâlâ reddediliyor.

- 49783989076/49783989148 ve 49784407099/49784407209 başarılı. 49784407099 her hedef 46 Rust unit test + 1 doctest; mixed_queue_preserves_explicit_order_and_resets_approval, scheduled_destinations_are_preflighted_without_touching_inputs, scheduled_import_rejects_changed_raw_and_manual_and_runs_unchanged, scheduled_fixture_executes_real_bridge_and_exports geçti. Yeni karma GUI derleme/paket geçti (gerçek GUI testi değil).
- 49783312097 eframe 0.34.1 ayrı deney strict Clippy/release/RustSec başarılı: 0 vulnerability, 0 bakım uyarısı; artifact 16992182776, lock Git blob 243281477f99bacf5cd43914bd59df414f2e218e. 49785414143 doğrulanmış lock ve UTF-8 korunarak iki UI API uyarlamasıyla aktarıldı; c9b8ac9 commit, yalnız Cargo.toml/Cargo.lock/desktop.rs değişti. Türkçe metinler ve karma kuyruk korunuyor. 75a05c0 geçici yazma izinli aktarım/deney workflow'larını kaldırdı, normal RustSec tetikleyicisine windows-idle manifestini ekledi. Entegre strict CI 49787557907, migration 49787557645, Windows 49787557689 bekliyor. Aday deneyi başarı ≠ entegre sürüm kabulü.

- 75a05c0 integrated strict RustSec 49787557907 tamamlandı: 0 vulnerability / 0 maintenance warning, sonuç SUCCESS. Önceki 5 uyarının hiçbirine istisna eklenmedi. Normal migration/Windows release 49787557645/49787557689 henüz sürüyor.
- a7ee4d1: district-review CLI ve Windows GUI HTML/JSON ayrı çıktı seçeneği, geçerli koordinatlar, kaynak/atama, sınır adayları ve gerekçe, sayısal özet, eşleşmeyen kayıtlar gruplu. Tek HTML dosyası, script/network yok, CSP, HTML escaping ve persist_noclobber. 9a8b818: gerçek ADM edge-review.html artifact ve 6811 kayıt/karşılaştırma sayacı eşitliği assertion. Strict 480 fark kapatılmadı; yeni CI bekleniyor. HTML, yanlış mekân koordinatını kanıtlamaz ve veri düzeltmez.
