# Local Radar Rust — PC kabul testi

Bu belge birleştirme izni değildir. Ana dal yalnız kullanıcının kendi Windows PC'sinde denemesi ve açık onayı ile değiştirilebilir.

## İlk kontrol (ağsız)
- ZIP'i yeni bir klasöre çıkar; EXE dosyalarını eski Python klasörünün üzerine kopyalama.
- Masaüstü uygulamasını aç. Yeni çıktı üst klasörü seç, örnek verilerle dene.
- JSON, CSV, XLSX, KML, HTML rehber ve summary dosyalarını kontrol et. HTML haritası ağ kaynağı kullanabilir.
- Gerçek ham/manuel JSON dosyalarının kopyasını kullan; bölge ve filtreleri kontrol et.
- Aynı ham veriyle Python sonuçlarını kıyasla: kayıt adedi, puan, yorum, Google bağlantısı, kategoriler, ilçe.
- Var olan çıktı klasörünün üzerine yazılmadığını, hatalı dosyanın anlaşılır hata verdiğini kontrol et.

## Native tarama (isteğe bağlı, yalnız izinli kullanım)
- Uyumlu resmi Edge/Chrome WebDriver ayrı kurulmalıdır. Python gerekmez.
- Yerel sürücü durumunu kontrol et; arama planını incele.
- Başlamadan önce kendi ayarlarını onayla. İlk deneme küçük, açıkça seçilmiş planla sınırlı olsun.
- Durdur ve ara kayıt ile devam özelliklerini kontrol et. Engelle karşılaşırsan işlemi durdur; aşmaya çalışma.
- Tarama sonrası ham kayıt ve çıktı dosyalarını, koordinatları ve puanları kontrol et.
- Canlı tarama ve arayüz henüz gerçek PC'de doğrulanmış sayılmaz.

## Kalan kabul ölçütleri
- Gerçek ilçe sınırları ile karşılaştırma; GEOS onarımı/cache ve tam ilçe raporu henüz eksik.
- Adaptif ızgara ve detay taraması, eski gece iş akışı ve Lezzet Atlası yayın şeması eşitliği eksik.
- Ölçülen sınıflandırma kazancı tam uygulama veya ağ hızına genellenmez.
- Main'e hiçbir otomatik merge/yayın yok. Kullanıcı ayrı onay verir.

## Paket bütünlüğü
- BUILD.json içindeki commit'i ve SHA256.txt dosyasındaki her iki EXE özetini kontrol et.
- PowerShell: `Get-FileHash .\local-radar-gui.exe -Algorithm SHA256` ve `Get-FileHash .\local-radar.exe -Algorithm SHA256`.
- Grafik arayüz ve komut satırı aynı kaynak commit'inden derlenir; bu paket bir kullanıcı kabul onayı değildir.
- excluded.csv dosyasındaki elenme nedenlerini Python sürümünün excluded_places.csv dosyasıyla kıyasla.

## Otomatik çevrimdışı paket kontrolü
Paket klasöründe PowerShell açıp `./Paket-Kontrol.ps1` çalıştır. Betik iki EXE'nin SHA256 özetini, örnek verinin işlenmesini, çıktı dosyalarını ve üzerine yazmama korumasını denetler. Geçici klasörde check-report.json üretir; tarayıcı veya GUI açmaz. PowerShell çalıştırma ilkelerini değiştirmek gerekmez; betik çalıştırılamıyorsa yukarıdaki manuel kontroller kullanılabilir. Bu rapor main onayı değildir.

## Yerel gerçek sınır karşılaştırması
Eski Python bağımlılıkları bulunan kaynak klasöründe: `python rust/tests/district_compare_local.py C:/test/local-radar.exe --boundaries sinir_verisi --records C:/test/places.json --report C:/test/district-comparison.json`. İsteğe bağlı `--site-names` il ve ilçe adları JSON'u. ADM1/ADM2 dosyaları önceden yerel olmalı; indirme yok. İl/ilçe, kategori ve 1 cm mesafe toleransına göre farklar raporlanır. Rapor yeni bir dosya olmalı; fark varsa çıkış kodu 1. Gerçek dosya karşılaştırması henüz yapılmadı.

- GUI 6. Yerel ilçe denetimi: ADM1.geojson/ADM2.geojson içeren yerel klasörü, places.json ya da guide.json kopyasını ve çıktı üst klasörünü seç. İsteğe bağlı il/ilçe adları JSON'u kullan. Sonuç sayaçlarını ve yeni raporu aç; kaynaklar değişmemeli. Bu Rust denetimi Python gerektirmez; ayrı Shapely karşılaştırması için yukarıdaki Python aracı gerekir.

- Bölge/filtre ve dosya seçimlerini değiştir, Ayarları kaydet, kapatıp aç. Ayarlar geri gelmeli; canlı tarama onayı ve hazırlanmış tarama isteği geri gelmemeli. Bozuk ayar dosyası varsa yedeklemeden üzerine yazılmaz.

- Masaüstü 7. Gece / toplu işlem: yerel queue-run JSON'unu seç, iş listesini kontrol et, önce çevrimdışı işler ile dene. Durdurma mevcut işin bitiminde gerçekleşir; devam için işaret kaldırılır ve yeniden başlatılır. Canlı/tekrar onayları dosyadan taşınmaz. Zamanlama ve yayın yok.

- Native durdurma sonrası orijinal native-request.json dosyasını Yarım kalan native tarama isteği seç düğmesiyle yükle. Aynı planı ve ilerlemeyi kontrol et. Açık onayla devam et; tamamlanmış aramalar atlanır, aktif kilit varsa işlem reddedilir. Gerçek tarama yalnız izinli kullanımda test edilir.

- Native tarama tamamlanmadan durursa orijinal istek dosyasıyla Tamamlanan kartları çevrimdışı kurtar seçeneğini deneyin. Yeni raw.json ve coverage.json üretilir; eksik arama ID'leri kontrol edilir. Kısmi veriyi tam ilçe sonucu gibi değerlendirmeyin. Kaynak checkpoint değişmemeli.

## Doğrulanmış paket
8b222ac Windows ZIP: https://github.com/cisey/local-radar/actions/runs/49737889332/artifacts/16971087728 . CI paket kontrolü başarılı, fakat GUI ve canlı tarama gerçek kullanıcı bilgisayarında henüz denenmedi. Bu pakette son native-recover özelliği yoktur. PGO ayrı deneydir ve bu EXE'lere uygulanmadı.

- İsteğe bağlı yerel detay raporu: `local-radar.exe detail-report --file detail-request.json`. İstek JSON: records ve details giriş dosyaları, output yeni rapor yolu. Detail kayıtları link, Telefon, Web, Adres2, Detay Tarihi (gg.aa.yyyy). Rapor records ve decisions alanlarını içerir. Eksik/çelişkili detaylar otomatik olarak seçilmez. Kaynakları değiştirmez veya tarayıcı açmaz.

- Masaüstü 8. Yerel mekân detayları: iki yerel JSON dosyasını seç, çıktı üst klasörü belirle, raporu oluştur ve sayaçları incele. Kayıtlı dosya seçimleri yeniden açılışta korunur. Kaynak JSON dosyaları değişmemeli. Gerçek canlı detay taraması değildir.

- İlçe raporunda kaynak il/ilçe ve hesaplanan il/ilçe karşılaştırmasını incele. Sınır dışında olanları kesin hata gibi kabul etme; kaynak il yoksa ilçe adı eşleşmesi tek başına il doğrulaması değildir. Koordinatın işletmeye aitliği ayrıca kontrol edilmeli.

- Kuyruk zamanlaması: yalnız offline import işlerini seç, Türkiye saatiyle gelecek bir saat gir (gg.aa.yyyy SS:dd), planla. Uygulama açık kalırsa 5 dakikalık başlangıç penceresinde bir kez başlar. İptal/kapatma veya gecikme planı siler. İstek dosyası değişirse yeniden inceleme gerekir. Bu eski offline akışın yanında ayrı onaylı native zamanlama artık desteklenir; hibrit zamanlanamaz. PC uyku durumunu değiştirmez.

- Kamuya açık gerçek Türkiye sınır testi ayrı GitHub Actions işidir; üretilmiş ilçe iç noktaları kullanır. Bu test başarılı olsa bile kullanıcının gerçek mekân dosyasıyla karşılaştırmanın yerini tutmaz.

- Gerçek ADM CI 49742877085: 978/978 eşleşme, 0 fark. Sınır çizgisi/ofset testi 480 katı farkla başarısız; 480/480 belirsizlik olarak işaretlendi, katı eşitlik sağlanmadı. Zamanlama dahil doğrulanmış Windows ZIP: https://github.com/cisey/local-radar/actions/runs/49742359133/artifacts/16971649866 .

- 1 cm sayısal sınır/eşik belirsizliği raporda ayrı inceleme kategorisidir. Ham ilçe ve mesafe korunur; otomatik ilçe değişikliği yapılmaz. Bu tolerans gerçek koordinat doğruluğu değildir.

- Yeni kuyruk: çıktı üst klasörünü seç, iş türünü seç, birden çok aynı türde istek JSON seç. Yeni queue.json dosyasını ve iş sırasını kontrol et. Kendiliğinden başlatmaz; canlı onay kapalı. Aktif worker varken duraklatma işareti kaldırılmamalı.

- Native detay CLI yalnız açık onayla 1–20 bağlantı için kullanılabilir. Yeni mutlak workspace, yerel driver endpoint, browser, links, allow_live=true. Çıktı details.json / coverage.json. URL değişirse durur; eşleşmeyen sayfadan veri alınmaz. Gerçek PC denemesi henüz yok; otomatik test sadece localhost protokolü.

- Native detay GUI 9: yerel driver ayarlarını kontrol et, 1–20 açık yer bağlantısını gir, onayla ve başlat. Onay tek kullanımlık; bağlantı veya sürücü değişince yeniden onay gerekir. Durdur, coverage.json incele; kısmi details.json ancak ayrı seçimle yerel rapora aktarılır. Gerçek PC testi henüz yok.

- Adaptif CLI: adaptive-seed komutu areas ve keywords ile kök arama listesi üretir. Native capture bu exact listeyi kullanmalı. Tamamlanmış yeni checkpoint sonrası adaptive-next komutu seed ve workspace ile öneri listesi verir. Eski veya kısmi checkpoint reddedilir. Otomatik tarama başlamaz; tek takip aşaması ayrı plan/onay gerektirir.

- Native bölümünde adaptif kök planı hazırla, planı incele/onayla. İlk tarama bitince kayıtlı adaptive-session.json seçerek takip planı hazırla; yoğunluk raporu ayrı, plan varsa ikinci kez onayla. İki çıktı ayrı tutulur; ayrı çevrimdışı birleştirme düğmesi mevcuttur. Gerçek PC testi yapılmadı.

- İki aşama da tamamlandıktan sonra adaptif oturum seçili iken birleştirme düğmesini kullan ve ikinci native-request.json dosyasını seç. Yeni çıktı klasöründe adaptive-coverage.json ve normal raporları incele. Kısmi veya farklı plan reddedilir. İki kaynak korunur.

- Uyku engelleme: kısa bir kuyrukla seçeneği aç; işlem sırasında Windows `powercfg /requests` ile sistem talebini gözlemle, tamamlanınca tekrar kontrol et. Ekran kapanabilmeli; normal güç planı değişmemeli. Hata/iptal sonrası talep kalmamalı. Zamanlama beklerken talep yok. Gerçek donanım testi zorunlu; CI bunu kanıtlamaz.

- Native zamanlama: kuyruk seç, native plan önizlemesini aç, tüm URL'leri kontrol et, saati gir ve ayrı onayla. Plan dosyası değişirse başlamamalı. Uygulama açık ve PC uyanık kalmalı. Hibrit, resume ve manuel dosyalı native işleri reddedilir. Gerçek PC testi yapılmadı.

- Telegram: kendi botunuzla sohbeti başlatın, token ve sayısal chat ID'yi yalnız yerel süreç ortamında LOCAL_RADAR_TELEGRAM_TOKEN / LOCAL_RADAR_TELEGRAM_CHAT_ID olarak tanımlayın. Uygulamayı aynı ortamdan açın. Önce kısa offline kuyrukta tek seferlik Telegram seçeneğini açın; yalnız sayılar gelmeli. Yanlış/eksik kimlikte kuyruk sonucu korunmalı, hata ayrı gösterilmeli. Tokenı GitHub'a veya sohbete koymayın. Gerçek gönderim denenmedi.

- Ayar testi: iki uygulamada aynı ayarı açın; biri kaydedince diğerinin kaydı reddedilmeli. Dışarıdan ayar dosyasını silin/değiştirin; kapanış iptal edilmeli ve hata gösterilmeli. Yeniden yükleme veya kaydetmeden açıkça kapatma seçeneklerini doğrulayın.

- İleri adaptif CLI: adaptive-chain --file istek.json, alanlar/kelimeler içeren seed ve sıralı tamamlanmış workspaces listesi. Yeni planı incele, ayrı native istek olarak onayla. En fazla beş aşama; GUI şimdilik iki aşama. Canlı test yapılmadı.

- Yeni çok aşamalı GUI (668366b): kök oturumu seçip kök dışındaki tamamlanmış native ara kayıt klasörlerini gerçek çalışma sırasıyla ekleyin (en fazla dört). Zincirin sonraki planını hazırlayın. Yanlış sıra, tekrar, eksik checkpoint reddedilmeli; önceki dosyalar değişmemeli. Karar raporunu açın; sınır veya aday yoksa native istek oluşmamalı. Yeni plan varsa ayrı onay gerekmeli, klasör listesi değişince eski onay silinmeli. Birleştirme hâlâ yalnız iki aşamalı. Windows/Linux CI ve gerçek kullanıcı PC testi henüz doğrulanmadı.

- Çok aşamalı birleştirme: kök oturumu ve sırayla tamamlanmış ara kayıt klasörlerini seçip “Seçilen tamamlanmış aşamaları birleştir” düğmesini kullan. Yeni çıktıdaki adaptive-coverage.json dosyasında stages, completed_searches, unique_raw_cards, exact_link_duplicates, conflicting_duplicate_occurrences, conflicting_duplicate_links ve next_plan_available alanlarını kontrol et. İlk gözlem korunur. Kısmi/yanlış/tekrar aşama reddedilmeli, eski dosyalar korunmalı. CLI eşdeğeri adaptive-chain-merge --file istek.json; session, followups (kök hariç sıralı mutlak çalışma klasörleri), output alanları. CI ve gerçek PC testi bekliyor.

- Zamanlamada “Native / çevrimdışı Python fixture planını incele” ile yalnız güvenilir yerel Python ve fixture betiğini seç; tüm dosya yollarını incele, ayrı onay ver. Config, fixture, betik veya EXE değişirse başlamamalı. Canlı Python taraması, resume ve manuel dosyalı capture zamanlaması reddedilir; native zamanlama değişmez. Python çalışma ortamı tam sabitlenmiş/sandbox değildir. Gerçek Windows testi bekliyor.

- İlçe denetimindeki boundary_candidates alanında yalnız sınır/mesafe eşiği incelemesi olan kayıtların yakın adayları listelenir. Bu bir otomatik ilçe ataması değildir; 1 cm geometrik tolerans GPS doğruluğu değildir. Gerçek ADM katı karşılaştırması hâlâ 480 farklı; yeni aday listesi CI bekliyor. Çok aşamalı birleştirme ve çevrimdışı fixture zamanlama için otomatik Windows/Linux ve Windows paket CI başarılı, gerçek PC kabulü bekliyor.

- Yeni Windows idle guard (dafe1af): önceki keepawake yerine sadece sistem idle isteği, worker thread'e bağlı, ekran/away mode yok. CI lock uzlaştırması ve yeni API testleri henüz bitmedi. Gerçek PC'de powercfg /requests, hata/iş sonu/iptal ve ekran kapanması kontrolleri tekrar yapılmalı; Windows API smoke testi fiziksel uyku davranışını kanıtlamaz.

- d71bc64 Windows API smoke/compile-fail ve paket testi başarılı; gerçek powercfg gözlemi yine gerekli. Planlanan offline import artık ham/manuel dosyalarının toplam 64 MiB snapshot'ına bağlı; dosya değişiminde başlamamalı. 16 MiB request/fixture sınırı ayrı. Normal anlık import etkilenmez. Yeni import testleri CI bekliyor. eframe font deneyi normal pakete aktarılmadı.

- Karışık kuyruk taslağı: çıktı üst klasörünü seç, farklı türlerde JSON işlerini gruplar halinde ekle, yukarı/aşağı ve silme düğmeleriyle sırayı düzenle, yeni kuyruk olarak kaydet. JSON sırası aynı olmalı, eski kuyruklar değişmemeli, hiçbir onay geri yüklenmemeli. Yanlış iş tipi/tekrar dosya kaydı yeni klasör oluşturmadan reddedilmeli. Taslak bellekte, uygulama kapanırsa kaydedilmemiş taslak kaybolur. Yeni GUI CI ve PC testi bekliyor.

- 49784407099/49784407209 karma kuyruk testleri ve paket CI başarılı (fiziksel GUI değil). eframe 0.34.1 bağımlılığı c9b8ac9 ile taşındı; gerçek PC'de Türkçe harfler (İ, ı, ş, ğ, ö, ü, ç), açılır menüler, dosya seçimleri, kuyruk sıra/silme, pencere kapanış ve ayar kaydı, zamanlama, uyku koruması ve ölçekleme yeniden doğrulanmalı. Entegre CI sonuçlanmadan kabul paketi sayılmaz.

- İlçe denetimi: aynı yerel ADM ve kayıt dosyasıyla HTML inceleme ve JSON ham raporunu ayrı oluştur. İki raporun toplam/karşılaştırma sayıları aynı olmalı. Sınır/eşik belirsiz kayıtların koordinatını, kaynak il/ilçeyi ve adaylarını karşılaştır. HTML yerel, script veya ağ yok; kaynakları değiştirmez. Çıktıyı ikinci kez aynı dosyaya yazma reddedilmeli. Yeni testler bekleniyor. 49787557907 bütünleşik RustSec 0+0 başarılı.

- be87ba4/06392f3: canlı Python gece zamanlamasının sınırlı ilk uygulaması. Yalnız yeni çalışma alanı, sabit grid, split=false, manuel/resume yok, 1–20 alan (max 50 km), 1–20 tekil keyword, 0.2–20 km hücre; native+hybrid toplam en fazla 100 planlı arama. Önizleme + açık canlı onay gerekli. Python çalıştırıcısı, 10 kaynak modül/betik ve config byte snapshot 16 MiB bütçesinde; değişiklikte durur, kaynak/config özel geçici klasörden çalıştırılır. Python -I -B -X utf8, kullanıcı site-packages etkilenebilir; güvenilir kurulu interpreter/Playwright/browser gerekiyor, sandbox veya paket bağımlılığı hash garantisi değil. Python grid sayısı Rust planıyla birebir eşleşmezse tarayıcı açılmaz; her arama bütçesi ve tamamlanma kontrolü, kısmi sonuçta export yok. Python tarafı gerçek scanner yerine yerel test double ile preflight ve bütçe/eksik arama testleri, Rust kaynak değişikliği/izin/limit testleri. CI 49793946952/49793946887 bekliyor. Gerçek tarayıcı ve gerçek Windows testi YAPILMADI; sınırsız/adaptif Python gece taraması halen yok. Ana dal değişmez, yayın yapılmaz.

- 49793946952 ve 49794139479 Windows/Linux migration başarılı; 47 unit + 1 doctest her platform, hybrid_review_binds_sources_and_budget_without_browser ve Python scheduled guard scanner-double testi geçti. Gerçek live tarama, kurulu Playwright ve staged subprocess tam uçtan uca henüz doğrulanmadı.
- 95dd327: isteğe bağlı otomatik uyku engelleme artık plan beklerken de geçerli; UI thread IdleGuard plan kurulurken alınır, başarısızsa plan kurulmaz; worker bitene kadar tutulur; iptal, süre aşımı, doğrulama hatası veya kapanışta bırakılır. Worker ayrı thread guard, örtüşen thread ve panic unwind testi eklendi. Ekran/elle uyku/kapak/güç kesintisi kontrolü yok; fiziksel Windows ve yeni CI bekliyor. Önceki 'beklerken yok' notu tarihsel.
- 4ffc851: iki temiz aynı-runner target derlemesinin ham SHA256 karşılaştırmasını ekledi. Önceki farklı runner image karşılaştırması kırmızı kaldı; eşik gevşetilmedi. Normal derleme değişmedi. Yeni deney bekleniyor.

- 5595be3/08e08c1: kullanıcı isteğiyle sabit 100 arama tavanı Native sabit grid plan/validate/run, Native+Python gece kuyruğu toplamı ve Python bridge scheduled limit kontrolünden kaldırıldı. Kullanıcının onayladığı gerçek plan adedi gösterilir ve Python tarafında bağımsız sayım/plan adedini aşma/eksik tamamlanma denetimleri aynen geçerlidir. Erişim engelinde durma, tek tarayıcı, açık onay, kaynak snapshot ve geçerli URL/ID kontrolleri korunur. Sabit 100 yerine yeni sabit arama tavanı eklenmedi. Mevcut bellek/JSON, alan/keyword/hücre ve grid kaynak güvenliği sınırları ile ayrı adaptif aşama bütçesi bu değişiklikte korunmuştur. Büyük listelerde GUI yalnız görünür satırları çizer, toplam sayı sabit görünür; uzun satırın tamamı hover ile okunabilir. Yeni Rust testleri: >100 grid plan ve 2x250=500 aramalı zamanlanmış kuyruk (tarayıcı açılmaz); Python/Rust hibrit testleri artık >100 plan adedinde aynı korumaları sınar. 49795657786/49795657983 ve GUI değişikliğinin CI sonuçları henüz bekleniyor; canlı toplu test yapılmadı. Önceki 100 sınırı notları tarihsel.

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
