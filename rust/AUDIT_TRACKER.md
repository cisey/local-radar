# Bağımsız denetim düzeltme takibi — 16.12.2026

Denetim: LOCAL_RADAR_RUST_BAGIMSIZ_DENETIM.md, sabit SHA 74e2fbfee6cab50f7bbdd1a4934cd86bceac4102. Denetim kararı: offline CLI koşullu kabul, Windows paket ret, main ret. Denetçi Linux 53 unit +1 doctest, normal Clippy başarılı; 19/20 entegrasyon ilk koşu, symlink venv hatası; üç mutasyon doğrulandı. Gerçek PC ve canlı Google/Telegram yapılmadı. Geliştirici denetimi değiştirmiyor, ayrı takip ediyor.

| Bulgu | Yapılan / açık |
|---|---|
| LR-01 | Geçerli puan sınırı LR-02 kapsamında; gerçek sıra/puan karşılaştırması açık. |
| LR-02 | 2675c68: 0–5 yıldız, geçerli enlem/boylam, manuel ve JSON/CSV/XLSX/KML/guide export kontrolü. Geçersiz değerler gerçek puan/konum diye kullanılmaz. 2753f20 ek test; gerçek işletme koordinatı açık. |
| LR-03 | 2675c68/8ce7806: bilinen farklı Place ID'ler yakın veya aynı adlı diye birleşmez; 2753f20 regresyon. Kimliksiz kayıtlar hâlen yaklaşık eşleme/manuel ad heuristiği, gerçek kimlik teyidi açık. |
| LR-04 | 2675c68: CSV formül olabilecek metinler apostrof ile korunur, XLSX yaz_string mevcut. Eski format paritesi normal girdilerde korunacak; değişiklik bilinçli. Yarım çıktı dizini / summary.json tüketici kontrolü açık. |
| LR-05 | 2675c68/8ce7806: Telefon/Web/Adres2 ve eski detay tarihi kaybolmaz; bilinen eski tarihli/aynı tarih çelişkili/undated yeni değer mevcut tarihli alanı değiştirmez; pool'da Detay Alan Tarihleri tutulur. Detay import ve tüm Atlas zincirinde alan bazlı köken/tarih hâlâ açık. |
| LR-06 | 49813076304 978 iç/dış, 6811 kenar 6331 + 480 GEOS, 0 unresolved; strict 480 fark FAILURE. Pure Rust parity açık, uyumluluk yalnız rapor. |
| LR-07–08 | Yerel WebDriver/STOP/checkpoint ve resume fixture kabulü; gerçek PC/tarayıcı açık. |
| LR-09 | Detay kimliği ve gözlem tarihinin tüm tüketicilerde alan bazlı kullanımı açık. |
| LR-10–11 | Çevrimdışı adaptif plan/birleştirme; otomatik canlı zincir açık. |
| LR-12–13 | Yerel kuyruk kabulü kısmi; LR-23 düzeltmesi ve yarış sınırları; gerçek tarama açık. |
| LR-14–15 | Masaüstü/uyku fiziksel Windows testleri açık. |
| LR-16 | Telegram gerçek teslim not_run. |
| LR-17 | Sentetik benchmark 6.29x sınıflama / 3.49x hazırlama denetçi ölçümü; tam uygulama, RAM/CPU, canlı hız kanıtı değil. |
| LR-18 | LR-21 ile birlikte güncel Windows ZIP yeniden doğrulanacak; eski reproducibility aynı ortam deneyi dağıtım EXE eşitliği kanıtı değil. |
| LR-19–20 | Gerçek Python iş akışı, Atlas, PC kabulü ve açık merge onayı yok. |
| LR-21 | d99f18a: bozuk PowerShell kaynak doğrulayıcısı 8998934 sağlam akışından yeniden kuruldu; regex sonu bozulmasına neden olan JS replacement interpolasyonu engellendi. Tek root ve exit 0, 13 kaynak checksum ve no-clobber korunuyor. 8ce7806: bozuk kaynak byte mutasyonu spesifik checksum hatası testi. Windows ZIP ve gerçek parser/test/upload sonucu bekleniyor. |
| LR-22 | d99f18a: kullanıcı seçtiği Python launcher mutlak yol olarak korunur, canonical yalnız doğrulama; prepare_live de düzeltilir. Koordinat sözleşmesi JSON sayı/trim decimal string, bool/underscore reddi. 2753f20 normal symlink venv'de gerçek sys.prefix assertion ile oracle regression. Gerçek ADM path tetikleyicileri district_compat ve ilce_ata eklendi. İlk migration iki platform SUCCESS, venv yeni test bekliyor. |
| LR-23 | 4424058: frozen Rust URL planı özel dosyada Python helper'a aktarılır; bağımsız Python grid ile URL hedef multiset (keyword, lat/lon 7 ondalık, zoom, hl=tr) eşleşmeli; her çağrı öncesi listeden tekil tüketim; bilinmeyen/tekrar hedef reddi, eksik işlem export yok. 2753f20: eşit adet fakat son çağrı duplicate, Unicode/boşluk/literal plus; scanner double. Sabit 100 tavanı geri getirilmedi. Linux ilk migration SUCCESS; yeni regresyon ve Windows sonucu bekliyor. |

## Kanıtlar
- d99f18a [migration 49813076184](https://github.com/cisey/local-radar/actions/runs/49813076184) başarılı (Windows/Linux); [desktop 49813076106](https://github.com/cisey/local-radar/actions/runs/49813076106) bekliyor; [strict ADM 49813076304](https://github.com/cisey/local-radar/actions/runs/49813076304) 480 fark nedeniyle kırmızı; wrapper 0 unresolved.
- 4424058 [migration 49813302937](https://github.com/cisey/local-radar/actions/runs/49813302937) Linux başarılı, Windows bekliyor.
- 2675c68 [migration 49813515601](https://github.com/cisey/local-radar/actions/runs/49813515601) Linux başarılı, Windows bekliyor.
- 2753f20 [migration 49813722399](https://github.com/cisey/local-radar/actions/runs/49813722399) ek regresyon bekliyor.
- 8ce7806 [migration 49813895811](https://github.com/cisey/local-radar/actions/runs/49813895811), [desktop 49813895768](https://github.com/cisey/local-radar/actions/runs/49813895768) bekliyor. Bunlar denetçi bağımsız testi değil.

Sonraki öncelik: güncel Windows ZIP gerçekten oluşturulduktan sonra indir, CRC/PE/iki EXE/lock/dependency/13 kaynak SHA256 ve check-report kontrolü. Venv, eşit sayıda yanlış hedef ve veri sınırı negatif testleri doğrula. Kalan açıkları kapat veya açıkça kabul sınırı olarak bırak. Yeni genel denetim yerine dar bulgu tekrarı. Main değiştirilmez.
