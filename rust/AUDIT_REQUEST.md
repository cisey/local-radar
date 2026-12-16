# Local Radar Rust — bağımsız teknik denetim talebi

Depo: https://github.com/cisey/local-radar
Dal: rust-migration
Denetlenecek sabit kaynak commit: `74e2fbfee6cab50f7bbdd1a4934cd86bceac4102`
Main referansı: `9e1060acb63f55b2192964ff9ca3899102e90881`
Durum: deneysel kabul adayı, kullanıcı PC kabulü yok.

## Talimatlar

[INDEPENDENT_AUDIT.md](INDEPENDENT_AUDIT.md) LR-01–LR-20 bulgularının tamamını incele. [ACCEPTANCE_AUDIT.md](ACCEPTANCE_AUDIT.md), [STATUS.md](STATUS.md), [PC-TEST.md](windows/PC-TEST.md) kanıt olarak değil, doğrulanacak beyan ve test listesi olarak kullan. Bu dosyalardaki eski notlarla yeni notları ayır; en yeni iddiaları kaynak koda ve gerçek testlere bağla.

- Sabit commit'i temiz checkout yap. Windows/Linux locked derleme, birim/doctest, strict Clippy ve tüm çevrimdışı entegrasyonları bağımsız çalıştır. Ulaşılamayan platformu not_run yaz. CI tek başına bağımsız test değildir.
- Native/hibrit sabit grid >100 ve 500 arama planı, 250 checkpoint devamı, exact approval ve kaynak değişikliği, shared snapshots, kısmi işlem durması, çıktı/sidecar alias ve yarışları incele. Canlı tarayıcı yerine localhost double olduğunu açıkça belirt. En az üç yeni olumsuz/mutasyon testi eklemeden (geçici kopyada çalıştır) doğrula.
- Saf Rust ilçe eşdeğerliği ile GEOS uyumluluk yolunu ayır. 978 iç/dış, 6811 kenar/eşik; 480 strict fark, 6331 doğrudan + 480 GEOS, 0 unresolved iddiasını gerçek pinned ADM ile yeniden ölç. Sahte mismatch index, sınır sebebi ve oracle aday, mesafe kategorisi, çıktı çakışması, kaynak hash ve site-name hash tutarlılığı test et. Veri değiştirme/publish yok.
- Windows paketini indirip ZIP CRC, PE, manifest, lock/dependency hash, 13 paketlenmiş Python kaynak dosyası ve dosya listesi, taşınmış offline fixture ve overwrite kontrolü doğrula. Python/Playwright/Shapely sürümlerini ve eksik sistem bağımlılıklarını ayır. Paketlenen kaynak dosyasının hash'ini sabit commit ile kıyasla.
- Uyku guard aynı thread, panic/iptal/süre aşımı ve iş bitimi; fiziksel güç davranışı not_run olabilir. Telegram localhost/gerçek teslim ayrımı. Aynı ortam deterministic deneyde ham EXE hash eşitliği ve farklı runner image/target path sınırlarını kontrol et.
- Gerçek mekân doğruluğu, gerçek Windows GUI, canlı küçük izinli tarama, gerçek Atlas verisi ve tam eski Python iş akışı eşdeğerliğini yapılmadan başarılı gösterme. Adaptif aşama bütçesi ayrı; 100 sabit grid tavanı kaldırılmıştır.
- Kaynak kodunu değiştirme, commit/push/merge/deploy yapma. Ücretli servis veya toplu canlı tarama yok. Testleri kolaylaştırma ve strict farkları gizleme.

## Referans CI

Son tamamlanmış kod paketi 8998934: [migration](https://github.com/cisey/local-radar/actions/runs/49806248939), [Windows](https://github.com/cisey/local-radar/actions/runs/49806248899). [Gerçek ilçe strict](https://github.com/cisey/local-radar/actions/runs/49806143794) başarısız; wrapper assertions geçti. [RustSec](https://github.com/cisey/local-radar/actions/runs/49787557907) 0+0. [Repro](https://github.com/cisey/local-radar/actions/runs/49795311080) aynı ortamda PASS, önceki farklı image deneyi FAIL.

Denetim commit'inin CI: [migration](https://github.com/cisey/local-radar/actions/runs/49810472901), [Windows](https://github.com/cisey/local-radar/actions/runs/49810472771), [gerçek ADM](https://github.com/cisey/local-radar/actions/runs/49810472939). Bu talep hazırlanırken bekliyor; sonucu bağımsız doğrula.

Rapor dosyası: LOCAL_RADAR_RUST_BAGIMSIZ_DENETIM.md. Önem derecesi, dosya/satır, tekrar üretim, beklenen/gerçek, çalıştırılan komut ve test sonucu, kapsam, sınırlama, öneri. Her LR-01–20 için ayrı durum. Sonuç kabul/koşullu/ret ve hangi kapsamda. Main'e birleştirme izni değildir.
