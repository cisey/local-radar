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
