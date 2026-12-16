# Local Radar Rust — kabul adayı denetim özeti

Bu belge bağımsız denetim talimatıdır, kabul onayı değildir. Ana Python dalı: `9e1060acb63f55b2192964ff9ca3899102e90881`. Denetim başlarken rust-migration HEAD ve Cargo.lock blob kimliğini kaydet. Main merge, yayın, toplu canlı tarama veya ücretli API yok.

## Öncelikli kanıtlar
- [46 test + doctest, Windows/Linux](https://github.com/cisey/local-radar/actions/runs/49784407099) ve [önceki Windows paketi](https://github.com/cisey/local-radar/actions/runs/49784407209).
- [Bütünleşik RustSec 0+0](https://github.com/cisey/local-radar/actions/runs/49787557907), lock blob `243281477f99bacf5cd43914bd59df414f2e218e`.
- [Yeni eframe 0.34.1 normal CI](https://github.com/cisey/local-radar/actions/runs/49787557645), [Windows release](https://github.com/cisey/local-radar/actions/runs/49787557689) — bu belge yazılırken bekliyor.
- [Gerçek ADM strict](https://github.com/cisey/local-radar/actions/runs/49777177641): 978/978 iç/dış, 6331/6811 kenar, 480 fark, 480/480 uyarı ve oracle aday. Strict başarısız.
- Son HTML review kodu a7ee4d1/9a8b818: yeni CI bekleniyor.

## Bağımsız iş paketi
1. [INDEPENDENT_AUDIT.md](INDEPENDENT_AUDIT.md) LR-01–20 tüm bulguları yeniden değerlendir. Test sayısını değil içerik ve adversarial durumları değerlendir.
2. Normal `--locked` Windows/Linux derleme, Clippy, doctest, paket ve tam entegrasyonları yeniden çalıştır. RustSec uyarılarını gizleme. eframe Türkçe metin ve işlev uyarlamasını gözden geçir.
3. İlçe: gerçek ADM sınır/eşik, GEOS topology repair ve tie davranışı, aday listesi, HTML kaçış ve sayım, kaynaklara dokunmama. 480 farkı başarılı parity sayma. Gerçek işletme koordinatı veya GPS doğruluğu kanıtlanmadı.
4. Kuyruk: karma tür/sıra, immutable ham ve manuel dosyalar, 16/64 MiB sınırı, destination/state/marker alias, hardlink/harici yarış, değiştirilmiş dosya, tam 7 gün/5 dakika, offline Python ve native ayrı izin, pause/retry. Canlı Python zamanlaması eksik; tam otomatik adaptif canlı tarama yok.
5. Windows guard: aynı thread, nested, Drop ve hata/panic, gerçek powercfg deneyi gerektirir. Telegram yalnız localhost test, gerçek gönderim kabulü yok.
6. Paket: SHA256 ve PE, tracked lock, iki temiz Windows derleme eşitliği gerçekten ölçülecek; önceki tek paket doğrulaması reproducibility kanıtı değildir.
7. [PC-TEST.md](windows/PC-TEST.md) ile gerçek Windows kullanıcı testi, küçük izinli native örnek, gerçek yerel Atlas karşılaştırması. Bunlar yapılmadan tam eşitlik veya main kabulü verme.

Sonuç dosyası: LOCAL_RADAR_RUST_BAGIMSIZ_DENETIM.md. Her bulguda önem, dosya/satır, yeniden üretim, beklenen/gerçek, kanıt ve eksik test. Sonuç: kabul / koşullu / ret; hangi kapsam için olduğu açık olmalı.

- 75a05c0 bütünleşik migration 49787557645 ve desktop 49787557689 başarılı; 9a8b818 HTML review migration 49788308269 ve desktop 49788308409 başarılı. 942481f son durum/denetim belgeli commit: migration 49788432942, desktop 49788432957 başarılı. Gerçek ADM 49788308395: 978/978 iç/dış, 6331/6811 kenar, 480 fark (479 sıfır, 1 +250 m), 480/480 işaretli ve oracle aday içinde; HTML 6811 kayıt, 982 sınır/eşik incelemesi; strict hâlâ kırmızı.
- Windows paket 16994752947 (942481f) indirildi; ZIP CRC, PE x64, iki EXE SHA256, Cargo.lock SHA256 e1c9963fe2cc65304f311289e4a50af220b82c5fc493fdf63bc62eb7ea63bb21, DEPENDENCIES SHA256 c131d3d6cb3eada0da3b54b7681daeb173f40447fed5e0bc77842042f7628257 doğrulandı. CI check-report offline 2 kayıt/overwrite PASS, GUI ve live browser not_run, merge_authorized=false. Yerel Windows yürütme yapılmadı.
- Kod aynı, yalnız dört belge farklı olan 9a8b818 ve 942481f bağımsız Windows paketleri (16995516549,16994752947) karşılaştırıldı. İkisi rustc 1.100.1/cargo 1.100.1, aynı lock ve bağımlılık hash. CLI 9,134,592 bayt, 20 değişen bayt; GUI 14,589,440 bayt, 24 değişen bayt. PE COFF ve debug directory zaman damgaları ve RSDS GUID dışında fark bulunmadı. Ham SHA256 eşit DEĞİL. Yeni ayrı deney rust-windows-repro.yml iki temiz Windows runner, sabit 1.100.1, /Brepro, ham dosya hash karşılaştırması; mevcut normal release değiştirilmedi. CI bekliyor.

- be87ba4/06392f3: canlı Python gece zamanlamasının sınırlı ilk uygulaması. Yalnız yeni çalışma alanı, sabit grid, split=false, manuel/resume yok, 1–20 alan (max 50 km), 1–20 tekil keyword, 0.2–20 km hücre; native+hybrid toplam en fazla 100 planlı arama. Önizleme + açık canlı onay gerekli. Python çalıştırıcısı, 10 kaynak modül/betik ve config byte snapshot 16 MiB bütçesinde; değişiklikte durur, kaynak/config özel geçici klasörden çalıştırılır. Python -I -B -X utf8, kullanıcı site-packages etkilenebilir; güvenilir kurulu interpreter/Playwright/browser gerekiyor, sandbox veya paket bağımlılığı hash garantisi değil. Python grid sayısı Rust planıyla birebir eşleşmezse tarayıcı açılmaz; her arama bütçesi ve tamamlanma kontrolü, kısmi sonuçta export yok. Python tarafı gerçek scanner yerine yerel test double ile preflight ve bütçe/eksik arama testleri, Rust kaynak değişikliği/izin/limit testleri. CI 49793946952/49793946887 bekliyor. Gerçek tarayıcı ve gerçek Windows testi YAPILMADI; sınırsız/adaptif Python gece taraması halen yok. Ana dal değişmez, yayın yapılmaz.
