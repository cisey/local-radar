# Güncel paket — LR-24–28 sonrasında

Sabit aday: `2e4e3d7be09456041f70621be965687ba3590281`. [Windows ZIP](https://github.com/cisey/local-radar/actions/runs/49822801073/artifacts/17012992416), 10,064,236 bayt, SHA256 `7636c9970524cabbd84a3a6f8aed0177ed35ac524e7c2cc87e9e28313e27a080`. [Windows/Linux testleri](https://github.com/cisey/local-radar/actions/runs/49822801145) ve [desktop CI](https://github.com/cisey/local-radar/actions/runs/49822801073) SUCCESS. Bu paket indirildi ve bütünlüğü doğrulandı. Aşağıdaki fiziksel test listesi yeni paket için de uygulanır; önceki SHA ve paket bilgileri tarihsel. Önceki bağımsız kabul kararı f78b26b içindir. Yeni LR-24–28 dar doğrulama ayrı. Fiziksel kabul yapılmadı.

---

# Local Radar Rust — güncel Windows kabul kontrolü

**Bu belge PC kabulü değildir.** Kaynak adayı f78b26b087ee00c623f8c70b2063a9c031103c93 (16 Aralık 2026). [Windows/Linux otomatik testler](https://github.com/cisey/local-radar/actions/runs/49817361748): 60 unit + 1 doctest her platform, SUCCESS. [Aday Windows paketi](https://github.com/cisey/local-radar/actions/runs/49817361757) SUCCESS; aynı commit ZIP ve bütünlük kanıtı aşağıda. Önceki [0c3eeb7 paketi](https://github.com/cisey/local-radar/actions/runs/49817135634/artifacts/17010027265) bütünlük kontrolünden geçti, fakat son bundle-check düzeltmesini içermez. Aday BUILD.json commit'i ile uyuşmayan ZIP'i aday olarak kabul etme. Main'e merge yok.

## 1. İlk çalıştırma — ağsız
- [ ] ZIP'i boş bir klasöre aç; BUILD.json, SHA256.txt, PYTHON-SOURCE-SHA256.txt ve check-report.json dosyalarını kontrol et.
- [ ] PowerShell'de `./Paket-Kontrol.ps1` çalıştır. İki EXE ve 13 Python kaynak dosyası kontrolü, iki kayıtlı örnek ve overwrite testi geçmeli.
- [ ] local-radar-gui.exe açılıyor mu? Türkçe karakterler, açık/koyu tema, pencere boyutları, dosya seçimleri ve hata metinlerini kontrol et.
- [ ] Örnek ham veri ve yeni çıktı klasörü seç. JSON, CSV, Excel, KML, HTML, elenenler ve summary.json açılıyor mu? `'"C:/LocalRadar/sonuc"' | .\local-radar.exe bundle-check` ile kendi çıktı yolunu kontrol et.
- [ ] Örnek çıktı klasörünün bir kopyasında places.xlsx dosyasını kaldır; bundle-check başarısız olmalı. Orijinale dokunma.
- [ ] Mevcut Python verilerinin yalnızca kopyasıyla aynı filtreleri çalıştır. Özellikle puan, yorum sayısı, Google Haritalar bağlantısı, farklı Place ID ve koordinat, detay tarihlerini karşılaştır. Sapmaları dosya ve satırla kaydet.

## 2. Ayarlar, kuyruk ve uyku
- [ ] Ayarları kaydet; uygulamayı kapatıp aç. Ayarlar gelmeli, canlı onay geri gelmemeli.
- [ ] İki veya daha fazla çevrimdışı işi sırala, kaydet, çalıştır. Başarı ve hata kayıtlarını kontrol et. İlk başarısız işten sonraki davranışı incele.
- [ ] Birkaç dakika sonraya çevrimdışı iş planla. Uyku engelleme seçeneğini aç; `powercfg /requests` ile sistem isteğini kontrol et. Ekran kapanabilmeli. İptal, bitiş ve normal kapanıştan sonra istek kalkmalı. Fiziksel uyku davranışı otomatik testle doğrulanmadı.
- [ ] Telegram yalnız kendi hesabın ve açık isteğinle denensin; anahtarlar log veya rapora yazılmasın.

## 3. İsteğe bağlı hibrit / native
- [ ] Python ayrı kurulu olmalı. Gerekirse mevcut güvenilir sanal ortamı seç. Hibrit için Playwright ve uyumlu tarayıcı, GEOS için Shapely gerekiyor. Paket Python'u veya tarayıcıyı otomatik kurmaz.
- [ ] Paket içindeki python-source klasörünü seç. Native kullanım için uyumlu resmi WebDriver ayrıca kurulur.
- [ ] Yalnız küçük, açıkça onaylanan izinli bir planla taramayı, durdurmayı ve kaldığı yerden devamı dene. Erişim engelinde dur, aşmaya çalışma. 100 aramalık sabit tavan kaldırıldı; başlangıç kabul testi için küçük plan seçimi tavsiyedir, ürün sınırı değildir.
- [ ] Planlanan hedefler, gerçekleşen hedefler, ham kayıt ve çıktı dosyaları karşılaştırılmalı. Yarım tarama tam kabul edilmemeli.

## 4. İlçe / Atlas
- [ ] Yerel ADM1/ADM2 ve gerçek mekân kopyasını seç, Rust ve isteğe bağlı GEOS raporunu çalıştır. 480 saf Rust sınır uyuşmazlığının çözülmüş sayılmadığını unutma; GEOS raporu ayrı. 6811 üretilmiş sınır örneği gerçek işletme doğruluğu kanıtı değil.
- [ ] Gerçek örneklerin Google Haritalar'da doğru mekânı gösterdiğini kullanıcı kontrol eder. Lezzet Atlası yayın dosyalarına yazma, yayınlama yok.

## Sonuç kaydı
Her kontrol için PASS / FAIL / NOT_RUN, Windows sürümü, kaynak commit, ZIP hash, Python/WebDriver sürümü, hata mesajı ve ilgili test dosyası. Gerçek PC kabulü ve kullanıcının açık onayı olmadan main'e birleştirme yok.

## Güncel aday Windows paketi — doğrulandı

f78b26b [49817361757](https://github.com/cisey/local-radar/actions/runs/49817361757) SUCCESS. [Artifact 17008804436](https://github.com/cisey/local-radar/actions/runs/49817361757/artifacts/17008804436) indirildi ve gerçek ZIP üzerinde CRC, x64 PE, SHA256, 13 Python kaynak manifesti, Cargo.lock ve bağımlılık manifesti kontrol edildi.
- ZIP 10,031,118 bayt; SHA256 d0d6fb140d018280a4c1445e8b79f9a3e986634d0f6d88ff6b866d5007874013
- GUI 14,743,552 bayt; SHA256 101084062a5986981ab69367828d2de2108a2b8722173248fdd5c87785f0ed57
- CLI 9,305,088 bayt; SHA256 7269f03e7e6492e2ad484bebeaeacd9c09442736b8fef6839a81dd212e520313
- Cargo.lock SHA256 e1c9963fe2cc65304f311289e4a50af220b82c5fc493fdf63bc62eb7ea63bb21; 13 Python dosyası ve lock daha önce Git blob'larına karşı 14/14 doğrulanmış 0c3eeb7 paketiyle byte-for-byte aynı. BUILD/check-report commit ve run ID doğru; checksum, dependency checksum, source checksum, offline_bundle, overwrite PASS, kayıt 2. Windows-idle 2 unit ve 1 compile-fail doctest, 60 ana test, Clippy, packaged source mutation ve relocated fixture geçti.
- Bu otomatik paket doğrulamasıdır; gerçek GUI, canlı browser, fiziksel uyku, Telegram, gerçek mekan doğruluğu ve owner approval yok. Saf Rust 480 fark açık. Güncel kaynak ve paketin bağımsız tekrarı için [SECOND_AUDIT_REQUEST.md](SECOND_AUDIT_REQUEST.md) hazır. Main unchanged.

LR-26: `bundle-check` yalnız yapısal tamamlanma ve JSON kayıt sayısı kontrolü; XLSX/CSV/KML/HTML içeriğinin doğruluğu değildir. Excel dosyasını gerçek uygulamada açma kontrolünü atlamayın. Bu liste f78b26b paketine ait; sonraki LR-24–28 düzeltmelerini içeren paket ayrıca doğrulanmalıdır.
