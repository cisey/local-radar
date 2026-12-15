# Local Radar — Rust geçişi

Deneysel dal: rust-migration. Mevcut Python uygulaması ve Lezzet Atlası yayın hedefi değişmeden kalır.

## Çalıştırma (Rust stable)

```sh
cargo test --manifest-path rust/Cargo.toml
cargo test --manifest-path rust/Cargo.toml --doc
cargo clippy --manifest-path rust/Cargo.toml --all-targets -- -D warnings
cargo build --manifest-path rust/Cargo.toml --release
python rust/tests/parity.py rust/target/release/local-radar
```

Windows'ta ikili dosyanın sonuna .exe ekleyin. Python 3.10+ ve mevcut Python bağımlılıkları karşılaştırma için gereklidir. Bu aşama GUI veya tarayıcı taramasının yerine geçmez.

## Mimari plan ve kayıt

- Referans: [Google migrate-to-rust 1.0.1](https://github.com/google/skills/tree/main/skills/developers/migrate-to-rust)
- Başlangıç: main @ 9e1060acb63f55b2192964ff9ca3899102e90881.
- Kapsam: önce saf ve deterministik işlevler; ardından sınıflandırma, skor, coğrafya, depolama, render, tarama, gece kuyruğu ve GUI.
- Uygulama sınırları: mevcut JSON Schema v2, HTML şablonları, atomik kayıt, tarama devamı ve yayın hedefi korunacak. Gerçek ağ taraması ve Git push doğrulama testlerinde yapılmayacak.
- GUI ve tarayıcı kütüphanesi henüz seçilmedi; platform uyumluluğu, bakım ve ölçüm sonucuna göre karar verilecek.
- Güvenlik: Rust crate'lerinde unsafe yasak; bağımlılıklar ayrı incelenecek.
- Başarı ölçütleri: Python/Rust sabit girdi eşitliği, birim ve bütünleşme testleri, Clippy, temsili çevrimdışı benchmark, Windows GUI testi. Optimizasyon ve PGO ancak ölçümle gerekçelendirilirse.
- Başlangıç Python doğrulaması: `python -m pip install -r requirements.txt`, ardından `python test_local_radar.py` (depo kökünde). GUI: `python local_radar_gui.py`; bu aşamada GUI başlatılmaz.
- 2026-12-16: Kaynak ağacı ve mevcut testler incelendi. Dört metin işlevi taşındı; deterministik karşılaştırma betiği ve CI eklendi. Yerel ortamda Cargo yok; gerçek CI sonuçları görülene kadar testler doğrulanmamış kabul edilir. Performans, kapsam ve tam özellik eşitliği henüz ölçülmedi.

- 2026-12-16: İlk CI (49652467860): Linux birim/doc testleri, Clippy, release ve 460 A/B testi başarılı. Windows Python konsolunda UnicodeEncodeError; CI UTF-8 ortamına geçirildi. 21 sıralı ana sınıflandırma kuralı, güvenilir skor ve normalleştirilmiş kayıt eşik/sıralama motoru taşındı. Yeni domain A/B testleri eklendi. Ham/hatalı JSON tipleri için Python esnek dönüşüm eşitliği, yemek alt kategorileri ve deduplikasyon henüz kapsam dışı. Eski sıralamanın isim önceliği korunuyor. Yeni CI sonucu bekleniyor.
