# Local Radar Rust — bağımsız denetim ve kabul kontrol listesi

Ana dal referansı: 9e1060acb63f55b2192964ff9ca3899102e90881 (Python).
Doğrulanmış native zamanlama kodu: 626b5191d0ceb4684dbaf03338fd93753b77aa0a.
Denetimde rust-migration dalının gerçek HEAD değerini ayrıca kaydedin.

## Kurallar
- Main dalını değiştirmeyin. Kod değiştirmeden denetleyin; ücretli servis veya canlı toplu tarama yok.
- Yeşil CI'yı tek başına işlevsel eşitlik kabul etmeyin. Testleri ve kaynak kodu inceleyin. Olumsuz testler, bağımsız örnekler ve mutasyonlar kullanın.
- Her bulgu için dosya/satır, yeniden üretim, beklenen/gerçek davranış, önem derecesi, çözüm önerisi ve yapılmamış testleri yazın.
- Gerçek PC, Google, Telegram ve güç yönetimi testleri yapılmış gibi gösterilmemeli.

## Denetim matrisi
| ID | Konu | Beklenen inceleme |
|---|---|---|
| LR-01 | Normalizasyon, sınıflandırma, puanlama | Python referansı; eşik ve Türkçe karakter sınırları |
| LR-02 | Ham kart ayrıştırma | Eksik/yanlış puan, yorum, koordinat, kapanmış işletme |
| LR-03 | Tekilleştirme | Aynı kimlik/farklı URL, isim çakışması, sıralama, kayıp |
| LR-04 | Raporlar | JSON/CSV/XLSX/KML/HTML, Unicode, kaçış, kaynak koruma |
| LR-05 | Havuz ve Atlas | İlk görülme, eski veri, şema v2/indeks, yayın kapısı |
| LR-06 | İlçe geometrisi | Gerçek ADM verisi, delikler, sınır/eşik, GEOS onarımı, cache |
| LR-07 | Native taşıyıcı | Yalnız yerel driver, yönlendirme/engel, süre ve kaynak sınırları |
| LR-08 | Native checkpoint | Plan, kilit, STOP, 40 tur sınırı, kısmi kurtarma |
| LR-09 | Detaylar | Kimlik, görünür DOM, boş alan, tarih, çelişki, kısmi kapsam |
| LR-10 | Adaptif plan | Kök, her arama kanıtı, yoğunluk, bütçe, eski/kısmi dosya |
| LR-11 | Adaptif birleştirme | Ayrı plan/çıktı, iki tamamlanmış checkpoint, çelişki |
| LR-12 | Kuyruk | Eksik istek, hata/yeniden deneme, kilit, state ve marker çakışması |
| LR-13 | Zamanlama | Onaylanan baytlar, iş başına kontrol, gecikme/iptal, dış dosya |
| LR-14 | Masaüstü | Ayar, kapanma, hata, izinlerin kalıcı olmaması; gerçek Windows eksik |
| LR-15 | Uyku | Guard ömrü, hata/panic, ekran, gerçek powercfg testi eksik |
| LR-16 | Telegram | Sadece açık onay, token sızıntısı, TLS, 429/302, hata izolasyonu |
| LR-17 | Performans | Ayrı veri seti, eşit çıktı, yükleme kapsamı, PGO ve normal paket |
| LR-18 | Paket/bağımlılık | EXE, SHA256, kaynak commit, Cargo.lock, açık kaynak lisansı ve güvenlik |
| LR-19 | Python tam eşitliği | Otomatik çok aşamalı adaptif, hibrit zamanlama, gece taraması ve diğer eksikler |
| LR-20 | Kullanıcı kabulü | Gerçek PC ve gerçek izinli örnekler olmadan main merge yok |

## Kanıtlar ve bilinen eksikler
- [Native zamanlama Windows/Linux](https://github.com/cisey/local-radar/actions/runs/49759528474), [Windows paket](https://github.com/cisey/local-radar/actions/runs/49759528483/artifacts/16978629619).
- [Adaptif birleştirme CI](https://github.com/cisey/local-radar/actions/runs/49757499020).
- [Chromium sentetik DOM](https://github.com/cisey/local-radar/actions/runs/49753665795).
- [Gerçek ADM iç noktaları](https://github.com/cisey/local-radar/actions/runs/49742877085): 978/978. [Katı kenar testi](https://github.com/cisey/local-radar/actions/runs/49743306777): 480 fark/6811, başarısız. [Belirsizlik denetimi](https://github.com/cisey/local-radar/actions/runs/49743880902): 480/480 işaretlendi, katı eşitlik hâlâ başarısız.
- [Telegram ilk CI](https://github.com/cisey/local-radar/actions/runs/49760293748): bu liste hazırlanırken sonuç bekleniyor.
- Otomatik çok aşamalı canlı adaptif tarama, hibrit zamanlama, gerçek Windows/Telegram/Google/güç yönetimi ve üretim Atlas verisi testi tamamlanmış değil.
- Uyku engelleme sadece çalışan kuyrukta; beklerken yok. Zamanlama uygulama açıkken tek seferlik, yeniden başlatmada korunmaz.
- [STATUS.md](STATUS.md) ve [PC-TEST.md](windows/PC-TEST.md) birlikte okunmalı.

Çıktı önerisi: LOCAL_RADAR_RUST_BAGIMSIZ_DENETIM.md; bulgular LR-xx ile eşleştirilmiş, ayrıca yeni bulgular ve gerçek test logları.

- Telegram CI 49760293748 ve Windows paket 49760294284 başarılı. İndirilen ZIP 16980293646 CRC, SHA256 ve x64 PE başlıkları doğrulandı, EXE çalıştırılmadı. Yeni paketlerde Cargo.lock, bağımlılık ağacı ve doğrulama raporu hedefleniyor. Depoda Cargo.lock henüz yok, yeni CI çıktısı alınmadan tekrarlanabilirlik veya güvenlik kabulü verilmeyecek.

- Cargo.lock import kaynağı: Linux CI 49762133583, artifact 16982045765, SHA256 7f4f2db4d830d21903591e4301058ebef6c5b13c371fae7129575ca609d50a72. RustSec --deny warnings, JSON raporu hedefleniyor. Denetim sonucu bekleniyor.

- İlk Cargo.lock import başarısız: shallow checkout HEAD^ bulunamadı. Güvenlik kontrolü aynı doğrulanmış artefaktı kullanırsa tracked_lock=false olarak raporlanır. Depoya commit edilmesi ve --locked doğrulaması ayrı kabul koşullarıdır.

- Lock import 49763447410 başarılı, commit 7f5017b3df15d31aa95791120865f386ab87bcb9. Geçici workflow kaldırıldı, tracked lock zorunlu. Windows paket doğrulama 49762133389 parser hatası nedeniyle başarısız; yeni kontrol henüz doğrulanmadı.

- RustSec: 0 açık, 5 bakım uyarısı; strict başarısız. Ayarlar byte-level CAS/cooperative lock, kapanışta görünür hata ve kuyruk path alias koruması eklendi, CI bekliyor. Hardlink ve transitive input path incelemesi açık.

- Adaptive chain: 1–5 tamamlanmış workspace sırasıyla doğrulanır; önceki planlar yeniden üretilir, ayrı sonraki plan ve bütçe durdurma nedeni. Yeni üç aşamalı fixture testi bekleniyor. GUI iki aşama ile sınırlı, otomatik canlı yürütme yapılmaz.

- İndirilen tracked lock paketi 16983306647: CRC/EXE/dependency hash/PE ve check-report geçerli, lock CRLF→LF sonrası özgün hash eşit; yeni LF checkout zorunlu. Windows dependency tree'de chrono ve ttf-parser var, zbus_names/zvariant/zvariant_derive yok. Genel strict RustSec 5 uyarı ile başarısız. İlk chain test derlemesi Map.into_keys API hatasıyla başarısız, düzeltilmiş kod CI bekliyor.

- 49765875984: Windows/Linux adaptif entegrasyon testi KeyError ile başarısız. 06cfa57 negatif fixture ortak listeyi değiştirmeyecek şekilde ayrıldı, ek bozuk checkpoint kontrolü eklendi. Test beklentileri değiştirilmedi; bağımsız denetim bunu ve üçüncü aşamayı doğrulamalı.
- d208f96/668366b: zincir planı GUI'ye taşındı, sıralı klasör seçimi, yeni çıktı ve tek kullanımlık onay. LR-10/LR-14: sıra, yanlış/tekrar workspace, dosya değişikliği, önceki onay temizliği ve gerçek Windows testleri. CI bekliyor; otomatik canlı zincir veya çok aşamalı merge yok.

- LR-10/LR-11/LR-14: d478fd5, 24e3b00, c5dc1d5, a016c14 çok aşamalı birleştirme. Doğrulanan snapshot yeniden okunmadan birleştirilir; ilk gözlem kazanır, çelişki ve tekrar ayrı sayılır, devam adayı/stop reason raporlanır. Üç aşamalı entegrasyon ve yanlış/eksik/tekrar aşama testleri ekli. CI 49774165416 ve paket 49774165458 bekliyor. Bağımsız testte kaynakların bayt düzeyinde korunması ve export içeriği de doğrulanmalı. Otomatik canlı çalışma hâlâ yok.

- LR-12/LR-13: e811402, 80bf915, 52f4c37, 190487d. Yerel fixture capture zamanlama için dört dış dosyanın bayt/yol snapshot'ı, 16 MiB bütçesi, başlangıç ve iş başına kontrol. Gerçek Python köprüsünü fixture ile çağırıp iki kayıt üreten test; canlı/resume reddi ve dört dosyayı değiştirerek olumsuz test. CI bekliyor. Canlı Python zamanlama hâlâ yok; Python ortamı, bağımlılıklar ve TOCTOU için tam izolasyon iddia edilmez. Native/import ile karışık iş listesi mümkün ancak ayrı karışık sıra testi ve gerçek PC kabulü açık.

- LR-06: 49743306777 log dağılımı 479 tam sınır + 1 adet +250 m; 38df23d/9c7696f strict interior önceliği, b0f4d63 bağımsız Shapely örtüşme fixture'ı. 39482de strict gerçek ADM workflow tekrar tetiklendi, eşik/tolerans/başarısızlık koşulu korunuyor. Kalan eşit uzaklıkta kaynak sırası ile STRtree seçim sırası eşdeğer değil. Yeni sonuç bekleniyor.

- 49774165416 ve 49774165458 çok aşamalı birleştirme başarılı; 49774839460 ve 49774839491 zamanlanmış fixture başarılı (40 Rust test + 1 doctest her platformda). 49775319080 strict gerçek ADM tekrarında 480 fark değişmedi; tümü review, toplam review 982. Yeni boundary_candidates alanı (16cc19e/5583c5c/c921f79) seçilen mesafeye 1 cm yakın adayları raporlar, Python oracle üyeliği ayrı ölçülür. Katı eşitlik veya mekân doğruluğu iddiası yok. RustSec 9f1dd43 ters zincir ve advisory kanıtı ekli; strict warning kapısı korunuyor. İki yeni CI sonucu bekleniyor.

- 49777177641: strict ADM 480 fark devam, 480/480 legacy oracle aday listesinde. Normal CI başarılı, strict başarısız. 49777144060: chrono RUSTSEC-2026-0543, ttf-parser RUSTSEC-2026-0192, zbus_names RUSTSEC-2026-0371, zvariant RUSTSEC-2026-0370, zvariant_derive RUSTSEC-2026-0372 (0 vulnerability, 5 unmaintained). a47fbc2/586f410/cbb47b5 chrono yerine sınırlı Gregorian parser/SystemTime +03:00 kullanıyor, lock elle sadece chrono düğümü ve doğrudan edge silindi; --locked ve RustSec doğrulaması bekleniyor. LR-12/LR-13/LR-17: artık yıl, gerçek UTC epoch, eski format ve 30 günlük guide/detail sıralama, tam 7 gün/5 dakika, Windows/Linux doğrulaması bağımsız kontrol edilsin. Tam eşdeğerlik iddiası yok.

- LR-13/LR-17: 49779784570 Linux 43/43, Windows 42/43; 1 ns test değeri Windows SystemTime 100 ns hassasiyetinde temsil edilemedi. 62d302b 100 ns ve later>cutoff assertion, 300 s eşik değişmedi. 49779691549 RustSec 0 vuln/4 warning, chrono kaldırma doğrulandı. dafe1af ve izleyen commit'ler keepawake yerine ayrı Windows FFI crate'i; iki unsafe çağrı bu crate'e sınırlı, ana uygulama forbid(unsafe_code), aynı thread cleanup ve nested reddi. İlk lock budaması --locked başarısız, d144ccf Cargo'nun kendi lock farkını çıkarır. Strict gate korunuyor. Bağımsız denetimde guard acquire/drop/failure, thread bound, gerçek powercfg gözlemi ve lock zinciri zorunlu; yeni CI bekliyor.

- d71bc64 CI 49781682304/49781682547 başarılı, 43 test+1 doctest her platform, Windows idle smoke ve thread-bound compile-fail başarılı. 49781682282: 0 vulnerability/1 warning (ttf-parser), strict kırmızı. ca637223 eframe 0.34.1 deneyi salt okunur geçici checkout; üretim manifest/lock değişmez, test sonucuna göre karar. c5c1db9/fb7b645/a7cc143/882b190 offline import 64 MiB data snapshot ve immutable run_values, değişen raw/manual ve karışık sıra testleri; CI bekliyor. Canlı Python zamanlama açık, TOCTOU fixture ortamı tam izole değil. Windows donanım kabulü açık.

- LR-12/LR-13: fffbd99/9eef3cc/2399c95/80b9450 planlanan girişleri ve hedefleri preflight, boş/bozuk ham ve manuel yanlış tip reddi, state/marker/raw ve çift output çakışması; önceki kaynaklar değişmeden kalmalı. Yeni testler bekleniyor, hardlink/harici süreç yarışlarına karşı sandbox iddiası yok. 49783312097 bağımsız font deneyi strict compile/release build geçti, audit henüz yok. Üretim font yığını değişmedi.

- LR-12/13: 49784407099 46 unit+1 doctest Windows/Linux, ilgili dört queue testi başarılı; 49784407209 desktop package başarılı. LR-17: eframe 0.34.1 deney 49783312097 strict compile/release/RustSec 0+0; artifact 16992182776. Entegre c9b8ac9 lock blob 243281477f99bacf5cd43914bd59df414f2e218e, UTF-8 UI uyarlaması ve eski karma draft korunuyor; 75a05c0 geçici workflow'lar silindi. Normal CI 49787557907/49787557645/49787557689 bekleniyor. Gerçek GUI, gerçek PC sleep, canlı küçük native smoke, 480 strict ADM farkı, canlı Python zamanlaması ve bağımsız denetim açık. Strict gate gevşetilmedi.

- 49787557907 integrated strict RustSec başarı: 0 açık, 0 uyarı, istisnasız. LR-18 için normal paket/Clippy ve lock hash kontrolü yine yapılmalı. LR-06 a7ee4d1/9a8b818 yeni offline HTML review, güvenli kaçış/CSP, kaynak koordinatı ve adaylar; gerçek ADM strict farkları olduğu gibi kalır. Sentetik ve gerçek veri HTML rapor sayımlarını karşılaştır; HTML'nin otomatik veri düzeltme veya Python parity olmadığını doğrula. Yeni CI bekleniyor.

- 75a05c0 bütünleşik migration 49787557645 ve desktop 49787557689 başarılı; 9a8b818 HTML review migration 49788308269 ve desktop 49788308409 başarılı. 942481f son durum/denetim belgeli commit: migration 49788432942, desktop 49788432957 başarılı. Gerçek ADM 49788308395: 978/978 iç/dış, 6331/6811 kenar, 480 fark (479 sıfır, 1 +250 m), 480/480 işaretli ve oracle aday içinde; HTML 6811 kayıt, 982 sınır/eşik incelemesi; strict hâlâ kırmızı.
- Windows paket 16994752947 (942481f) indirildi; ZIP CRC, PE x64, iki EXE SHA256, Cargo.lock SHA256 e1c9963fe2cc65304f311289e4a50af220b82c5fc493fdf63bc62eb7ea63bb21, DEPENDENCIES SHA256 c131d3d6cb3eada0da3b54b7681daeb173f40447fed5e0bc77842042f7628257 doğrulandı. CI check-report offline 2 kayıt/overwrite PASS, GUI ve live browser not_run, merge_authorized=false. Yerel Windows yürütme yapılmadı.
- Kod aynı, yalnız dört belge farklı olan 9a8b818 ve 942481f bağımsız Windows paketleri (16995516549,16994752947) karşılaştırıldı. İkisi rustc 1.100.1/cargo 1.100.1, aynı lock ve bağımlılık hash. CLI 9,134,592 bayt, 20 değişen bayt; GUI 14,589,440 bayt, 24 değişen bayt. PE COFF ve debug directory zaman damgaları ve RSDS GUID dışında fark bulunmadı. Ham SHA256 eşit DEĞİL. Yeni ayrı deney rust-windows-repro.yml iki temiz Windows runner, sabit 1.100.1, /Brepro, ham dosya hash karşılaştırması; mevcut normal release değiştirilmedi. CI bekliyor.

- be87ba4/06392f3: canlı Python gece zamanlamasının sınırlı ilk uygulaması. Yalnız yeni çalışma alanı, sabit grid, split=false, manuel/resume yok, 1–20 alan (max 50 km), 1–20 tekil keyword, 0.2–20 km hücre; native+hybrid toplam en fazla 100 planlı arama. Önizleme + açık canlı onay gerekli. Python çalıştırıcısı, 10 kaynak modül/betik ve config byte snapshot 16 MiB bütçesinde; değişiklikte durur, kaynak/config özel geçici klasörden çalıştırılır. Python -I -B -X utf8, kullanıcı site-packages etkilenebilir; güvenilir kurulu interpreter/Playwright/browser gerekiyor, sandbox veya paket bağımlılığı hash garantisi değil. Python grid sayısı Rust planıyla birebir eşleşmezse tarayıcı açılmaz; her arama bütçesi ve tamamlanma kontrolü, kısmi sonuçta export yok. Python tarafı gerçek scanner yerine yerel test double ile preflight ve bütçe/eksik arama testleri, Rust kaynak değişikliği/izin/limit testleri. CI 49793946952/49793946887 bekliyor. Gerçek tarayıcı ve gerçek Windows testi YAPILMADI; sınırsız/adaptif Python gece taraması halen yok. Ana dal değişmez, yayın yapılmaz.

- 49795657786/49795657983, 49795733348/49795733330, 49795792277/49795792271 tamamlandı: 49 Rust unit + 1 doctest Windows/Linux, >100 grid plan, 500 aramalı onaylı kuyruk, >100 hibrit guard ve GUI release başarı. 49795273505 uyku thread guard 2 unit + compile-fail doctest, Clippy ve paket başarı; fiziksel uyku test edilmedi.
- 49795311080 Windows /Brepro deneyi tamamlandı, her iki ayrı runner aynı image 20261207.335.1, karşılıklı exact_match=true, ayrıca aynı runner iki temiz target exact_match=true. CLI hash iki deneyde c7a0b6270e6b95244bfdd8a86177ebc94f2d3f85e21c32bfb6c82fe81fd03170; GUI hash ayrı-runner e35426abbd1829b51a5ff17f6171a351150b780786fbd2c7e5465b512b769105 ve same-runner farklı target path 35471010c5c575eba2a5382c13a8e8b3ffe4c48521d05315a4d550247aac1957. Aynı ortam/target düzeni için kesin byte eşitliği gösterildi; farklı target path veya image arasında gösterilmedi. Önceki farklı image deneyi başarısız olarak kalır. Normal release bayrakları değiştirilmedi.
- a4144ed: aynı Python kaynakları veya raw/manual dosyası birden fazla işte kullanılırsa canonical path + Arc immutable bytes ile bir kez bellek bütçesinden düşülür; farklı dosyalar bütçeye tabi, her işte değişiklik denetimi korunur. 50135b7: request canonical kimlik kontrolü, destination metadata hatası fail-closed, regular file denetimi ve büyük native checkpoint HashSet üyelik kontrolü. 5e22b0e: gerçek Rust kuyruk + izole Python alt işlem + gerçek bridge + geçici scanner double + Rust export entegrasyonu, >100 arama, sonraki eksik işte partial/no export ve üçüncü iş durdurma; yeni testler CI bekliyor. Gerçek tarayıcı/Google/PC test edilmedi.

- a138b4d: 49803647856/49803648114 tamamlandı SUCCESS: Windows/Linux her biri 51 unit + 1 doctest, shared_dependencies_use_one_snapshot_without_weakening_mutation_checks ve scheduled_hybrid_staged_subprocess_exports_and_stops_on_partial_local_double dahil; Windows paket geçti. Gerçek browser testi değil.
- eaa7845/aca3fb2/99afd5d: yerel Python/Shapely oracle ile isteğe bağlı salt okunur uyumluluk raporu. `python rust/tests/district_compare_local.py <local-radar.exe> --boundaries <ADM1-ve-ADM2-klasoru> --records <JSON> --report <yeni-rapor.json> --compatibility`. İsteğe bağlı --site-names. Rust/GEOS sonucu, seçilen atama, sebep, adaylar, binary ve kaynak SHA256, Shapely/GEOS sürümü ayrı yazılır. Yalnız 1cm sınır/eşik uyarısı ve oracle aday doğrulaması olan uyuşmazlıkta GEOS sonucu seçilir; diğer uyuşmazlık unresolved. Normal strict exit kodu ve mismatch sayacı değişmez; kaynak rehberler değişmez. Gerçek ADM 6811 testinde tüm satırların karşılaştırılması ve yeni mutasyon testleri eklendi, CI henüz doğrulanmadı. Saf Rust 480 fark halen çözülmedi. 
- 207177f: localhost WebDriver double ile 250 aramalı planın 249 tamamlanmış kayıt içeren checkpoint'ten tek eksik aramayı sürdürme, yinelenen ID reddi ve çıktı kontrolü. Yeni CI bekliyor; 250 canlı istek yapılmadı.

- 49805255721 gerçek ADM sonucu: 978/978 iç/dış saf Rust eşleşme; 6811 kenar/eşik örneğinde saf Rust 6331 eşleşme, 480 fark. GEOS 3.14.1 uyumluluk raporu: 6331 rust_match + 480 legacy_boundary_resolution + 0 unresolved. Aday denetimi 480/480, HTML 6811 kayıt, 982 inceleme. Tüm uyumluluk assertions geçti; strict workflow beklenen şekilde FAILURE (480 fark). Bu bir saf Rust eşdeğerliği veya gerçek işletme konumu kanıtı değildir.
- 144e4fc: yeni district-compat CLI ve Windows GUI düğmesi. Kullanıcı güvenilir yerel Python + kaynak klasörünü seçer, GUI yanındaki local-radar.exe ile kaynak/ADM/JSON karşılaştırması başlatılır; Shapely kurulu olmalı. Python -I -B -X utf8, shell yok, özel temp rapor, strict exit 0/1 ve satır/sayaç tutarlılığı, atomik no-clobber çıktı. GUI doğrudan eşleşme, GEOS çözümü, çözümsüz ve saf Rust farkı ayrı gösterir. Asla otomatik atama/yayın yapılmaz. 49806038718/49806038645 bekliyor. f9823d8 gerçek 6811 örneğinde aynı CLI wrapper ve strict exit=1 yolu ayrıca test edilir; CI bekliyor.

- 8998934: 49806248939 Windows/Linux 52 Rust unit + 1 doctest, localhost 250 arama resume (249 tamamlanmış + 1 gerçek localhost double araması), GEOS wrapper sentetik karşılaştırma, tüm diğer entegrasyonlar SUCCESS. 49806248899 Windows desktop 52 unit, Windows-idle 2 unit+1 compile-fail doctest, Clippy/release/paket SUCCESS. 49806143794 gerçek 6811 edge wrapper 6331 doğrudan, 480 GEOS, 0 çözümsüz; saf Rust 480 fark nedeniyle strict FAILURE. 
- 8998934 Windows artifact 17005500281 indirildi; CRC, PE x64, manifest ve iki EXE SHA256 doğrulandı. ZIP dcbbff0df0882d91cfa84f40f7500aa6732046e6aaece024a51a85f2b5a1086c; GUI 823df55f9754ed269bf6a0cf8adbedb93a996a06d61a47e9bde7973ba759e695; CLI 5ab37b437c1a73acbdc1e75c601288ac1624768ffaa06b22d18b576daed4a8ca. Offline bundle 2 kayıt/overwrite PASS, GUI/live/merge yetkisi yok.
- 420bee8: Rust GEOS rapor doğrulayıcı artık salt sayaç değil, strict mismatch index/atama tutarlılığı, kategori/mesafe, izinli sınır sebebi ve oracle adayını tekrar denetler; mutasyon testleri var. 8172578: Windows ZIP'e aynı commit'in 13 dosyalık isteğe bağlı python-source klasörü, SHA256 manifesti, GUI kaynak seçme kısayolu; paket kontrolü eksik/eklenmiş/değiştirilmiş kaynakları reddeder. Ayrı CI testi taşınmış gerçek Python bridge fixture çalıştırır; Python veya tarayıcı yüklemez. 74e2fbf: GEOS raporuna iki oracle kaynak dosyasının ve site_names dosyasının SHA256 kanıtı. Yeni CI 49810472901/49810472771/49810472939 bekliyor. Bağımsız denetim için sabit kod commit'i 74e2fbf; main değişmedi.

## 16 Aralık bağımsız denetim sonrası

Denetçi 74e2fbf için CLI koşullu kabul, Windows paket ret, main ret verdi. LR-21–23 ve LR-02–05 düzeltmeleri, 23 bulgunun tamamı ve açık kabul şartları [AUDIT_TRACKER.md](AUDIT_TRACKER.md) içinde. Önceki başarı notları ilgili tarihsel commit'e aittir. Yeni ZIP henüz kabul edilmedi.
