# LocalRadar Rust — güncel fiziksel Windows kabulü

**Sabit kaynak:** `cb19e6ecbc3b719878415f93570cb65ecb7af7f2`. **Güncel ZIP:** [artifact 17012989341](https://github.com/cisey/local-radar/actions/runs/49827209366/artifacts/17012989341). Boyut 10,058,271 bayt, SHA256 `46f772f96ee1810e2723eb18c9618437c01b69a155905ef17745d66ec4165335`. Önceki bağımsız hedefli kabul paketi 2e4e3d7, bu paket LR-29/30 düzeltmelerini de içeriyor. Windows/Linux/Atlas/desktop CI başarılı; ZIP byte bütünlüğü doğrulandı. Bu fiziksel kabul değildir.

## İlk deneme (ağsız)

- [ ] ZIP'i yeni bir klasöre çıkar. Eski Python sürümü ve verileri değiştirme.
- [ ] BUILD.json içindeki commit'i kontrol et. PowerShell'de `Get-FileHash .\local-radar-gui.exe -Algorithm SHA256` ve CLI için aynı kontrolü yap; SHA256.txt ile karşılaştır.
- [ ] `./Paket-Kontrol.ps1` ile yerel paket kontrolünü çalıştır. İmzasız EXE ve VCRUNTIME140.dll gereksinimi önceki denetimde görüldü; açılış hatasını kaydet.
- [ ] local-radar-gui.exe açılıyor mu? Türkçe metin, pencere, ölçek, dosya seçimi ve hata mesajları.
- [ ] Örnek denemeyi çalıştır ve yeni bir çıktı klasörü seç. JSON, CSV, XLSX, KML, HTML rehber ve summary.json'u kontrol et. Aynı hedefin üzerine yazılmamalı.
- [ ] XLSX'i Excel'de gerçekten aç. bundle-check yalnız yapı/manifest/dosya varlığı ve belirli JSON kayıt sayısı kontrolü; bozuk ama boş olmayan XLSX geçebilir.
- [ ] Ayarları kaydet, kapatıp aç. Ayarlar korunmalı; canlı tarama onayı yeniden istenmeli.
- [ ] Kendi ham verilerinin kopyasıyla Python/Rust kayıt, puan, yorum, Place ID, koordinat, detay tarihi farklarını karşılaştır. Atlas preview yinelenen ID'de açık hata verir; kaynak kaydı otomatik silme.

## Sonraki kabul

Çevrimdışı kuyruk, zamanlama ve STOP; uyku guard fiziksel güç isteği (`powercfg /requests`); ayrı kurulan uyumlu WebDriver veya Python/Playwright/Shapely ortamı. Paket python-source dosyalarını içerir, yorumlayıcıyı veya tarayıcıyı kurmaz. Yalnız küçük açıkça izinli gerçek test, erişim engelinde dur. Gerçek Telegram isteğe bağlı. 100 sabit grid tavanı geri gelmedi. Gerçek ADM kopyalarında saf Rust 480 sınır farkını ayrı değerlendir; GEOS raporu otomatik atama veya üretim onayı değildir. Gerçek Atlas yayını yok.

Her adımı PASS/FAIL/NOT_RUN, hata metni, Windows sürümü, commit ve hash ile kaydet. **Kullanıcının fiziksel kabulü ve açık onayı olmadan main'e merge yok.** Tarihsel denetimler [AUDIT_TRACKER.md](../AUDIT_TRACKER.md) ve [PC-TEST.md](PC-TEST.md) içinde.
