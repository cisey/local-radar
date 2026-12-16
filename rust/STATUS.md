# Local Radar Rust — kabul durumu (16.12.2026)

**Main'e merge YASAK.** Kullanıcının gerçek Windows PC testi ve açık ayrı onayı olmadan ana dal, üretim yayını veya Lezzet Atlası güncellemesi yapılmaz.

## Doğrulanmış
- Python/Rust temel veri, ham hazırlama, rapor, HTML/Excel/CSV/KML, manuel ve havuz karşılaştırmaları: [Windows/Linux CI 49740997316](https://github.com/cisey/local-radar/actions/runs/49740997316).
- Yerel WebDriver protokolü ve Chromium DOM örneği: [49734311364](https://github.com/cisey/local-radar/actions/runs/49734311364). Gerçek web taraması değil.
- ADM1/ADM2: sentetik GeoJSON/Shapely karşılaştırması; gerçek sınır verisi değil.
- [Birleşik Windows ZIP](https://github.com/cisey/local-radar/actions/runs/49740997345/artifacts/16972402073), 72220b6, iki EXE. Clippy, derleme ve çevrimdışı paket kontrolü başarılı. Detay GUI ve il/ilçe karşılaştırması dahil.
- [Performans](https://github.com/cisey/local-radar/actions/runs/49733846671): 10.000 ham karttan 8.786 eşit kayıt; Windows 2,93x, Linux 4,29x. Ağ/GUI/export ölçülmedi.

## Kısmi veya doğrulama bekleyen
| İş | Durum | Kabul ölçütü |
|---|---|---|
| Atlas Şema v2 ve indeks | Windows ve Linux sentetik karşılaştırma başarılı | Kullanıcının yerel il kopyasıyla karşılaştırma |
| PGO | Linux CLI deneyi başarılı: sınıflandırma süresi −%13,6, hazırlama −%10,2, dosya boyutu −%7,9 | Windows CLI: sınıflandırma −%24,2, hazırlama −%8,9, EXE boyutu −%12,6; her iki platformda çıktılar eşit; normal paket değişmez |
| Windows arayüz | Derleme, Clippy ve offline paket kontrolü başarılı; gerçek PC testi yok | [PC-TEST.md](windows/PC-TEST.md) |
| Native tarama | Sınırlı sabit plan, yerel test; açık devam CI başarılı; kısmi veri kurtarma CI başarılı | İzinli küçük canlı deneme, hata/durdurma/devam kontrolü |
| Gece taraması | Yerel ardışık kuyruk CI ve GUI başarılı; tek seferlik offline zamanlama eklendi (CI bekliyor) | Gerçek PC'de devam ve hata senaryoları; canlı zamanlama/uyku engelleme/Telegram özellikleri eksik |
| Gerçek ilçe | Yerel GeoJSON okuyucu + yerel karşılaştırma aracı (sentetik CI başarılı), GUI rapor üretimi eklendi; kaynak il/ilçe karşılaştırması CI başarılı | Sabitlenmiş gerçek ADM sınırlarıyla tüm ilçe iç nokta testi eklendi (CI bekliyor); gerçek mekân verisi ve GEOS onarım/cache karşılaştırması eksik |
| Adaptif ızgara ve detay | Çevrimdışı adaptif karar CI başarılı; çevrimdışı detay birleştirme/sayaç CI başarılı; masaüstü derlemesi başarılı; canlı adaptif/detay tarama eksik | Mevcut davranışın izinli örneklerde doğrulanması |
| Yayın | Kapalı | Şema ve indeks yerel önizlemeleri; ayrı kullanıcı onayı olmadan push yok |

PGO bir kabul şartı değildir. Performans avantajı kanıtlanmadıkça optimizasyonlu derleme normal dağıtıma girmez. Gerçek kullanım testleri yapılmadan tam eşitlik iddia edilmez. Yeni geliştirmeler ve CI sonuçları [README.md](README.md) ve migration_telemetry.json'da tutulur.
