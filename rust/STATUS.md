# Local Radar Rust — kabul durumu (16.12.2026)

**Main'e merge YASAK.** Kullanıcının gerçek Windows PC testi ve açık ayrı onayı olmadan ana dal, üretim yayını veya Lezzet Atlası güncellemesi yapılmaz.

## Doğrulanmış
- Python/Rust temel veri, ham hazırlama, rapor, HTML/Excel/CSV/KML, manuel ve havuz karşılaştırmaları: [Windows/Linux CI 49736896872](https://github.com/cisey/local-radar/actions/runs/49736896872).
- Yerel WebDriver protokolü ve Chromium DOM örneği: [49734311364](https://github.com/cisey/local-radar/actions/runs/49734311364). Gerçek web taraması değil.
- ADM1/ADM2: sentetik GeoJSON/Shapely karşılaştırması; gerçek sınır verisi değil.
- [Birleşik Windows ZIP](https://github.com/cisey/local-radar/actions/runs/49734311212/artifacts/16969902417), b08429b, iki EXE. Sonraki Atlas önizlemesi bu pakette yok.
- [Performans](https://github.com/cisey/local-radar/actions/runs/49733846671): 10.000 ham karttan 8.786 eşit kayıt; Windows 2,93x, Linux 4,29x. Ağ/GUI/export ölçülmedi.

## Kısmi veya doğrulama bekleyen
| İş | Durum | Kabul ölçütü |
|---|---|---|
| Atlas Şema v2 ve indeks | Windows ve Linux sentetik karşılaştırma başarılı | Kullanıcının yerel il kopyasıyla karşılaştırma |
| PGO | Linux CLI deneyi başarılı: sınıflandırma süresi −%13,6, hazırlama −%10,2, dosya boyutu −%7,9 | Çıktılar eşit; ayrı Windows CLI deneyi eklendi, CI bekliyor; normal paket değişmez |
| Windows arayüz | Derlendi; paket kontrolü çıkış kodu düzeltildi (CI bekliyor); ayar kalıcılığı eklendi, gerçek PC testi yok | [PC-TEST.md](windows/PC-TEST.md) |
| Native tarama | Sınırlı sabit plan, yerel test; açık devam ve çevrimdışı kısmi veri kurtarma eklendi (CI bekliyor) | İzinli küçük canlı deneme, hata/durdurma/devam kontrolü |
| Gece taraması | Yerel ardışık kuyruk + masaüstü kontrolü (CI bekliyor) | Gerçek PC'de devam ve hata senaryoları; eski zamanlama/uyku engelleme/Telegram özellikleri eksik |
| Gerçek ilçe | Yerel GeoJSON okuyucu + yerel karşılaştırma aracı (sentetik CI başarılı), GUI rapor üretimi eklendi | Gerçek ADM verisi, sınır uyuşmazlığı ve GEOS onarım/cache karşılaştırması |
| Adaptif ızgara ve detay | Tam eşitlik yok | Mevcut davranışın izinli örneklerde doğrulanması |
| Yayın | Kapalı | Şema ve indeks yerel önizlemeleri; ayrı kullanıcı onayı olmadan push yok |

PGO bir kabul şartı değildir. Performans avantajı kanıtlanmadıkça optimizasyonlu derleme normal dağıtıma girmez. Gerçek kullanım testleri yapılmadan tam eşitlik iddia edilmez. Yeni geliştirmeler ve CI sonuçları [README.md](README.md) ve migration_telemetry.json'da tutulur.
