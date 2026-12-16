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
