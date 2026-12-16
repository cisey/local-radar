# Local Radar Rust — güncel Windows kabul kontrolü

**Bu belge PC kabulü değildir.** Kaynak adayı f78b26b087ee00c623f8c70b2063a9c031103c93 (16 Aralık 2026). [Windows/Linux otomatik testler](https://github.com/cisey/local-radar/actions/runs/49817361748): 60 unit + 1 doctest her platform, SUCCESS. [Aday Windows paketi](https://github.com/cisey/local-radar/actions/runs/49817361757) bu belge oluşturulduğunda derleniyor; son durumunu kontrol et. Önceki [0c3eeb7 paketi](https://github.com/cisey/local-radar/actions/runs/49817135634/artifacts/17010027265) bütünlük kontrolünden geçti, fakat son bundle-check düzeltmesini içermez. Aday BUILD.json commit'i ile uyuşmayan ZIP'i aday olarak kabul etme. Main'e merge yok.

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
