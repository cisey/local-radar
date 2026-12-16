# LocalRadar Rust — LR-24–28 hedefli doğrulama (geniş üçüncü denetim değil)

Sabit kaynak: `2e4e3d7be09456041f70621be965687ba3590281` (rust-migration). Önceki bağımsız rapor: LOCAL_RADAR_RUST_IKINCI_BAGIMSIZ_DENETIM.md, f78b26b. LR-21–23 önceki kusurları kapandı; önceki Windows ZIP fiziksel denemeye kabul. Yeni paket için bu dar tekrar istenir.

- LR-24: release prepare ve ayrıştırma, üç puan biçiminde 0,0 / 4,8 / 5,0 geçerli; 14,8 / -4,8 / -0,0 / 4,88 / 4,8.9 reddedilmeli. Yeni bozuk token örneklerini de dene.
- LR-25: aynı Place ID'de null/boş/geçersiz/puansız yüksek yorumlu kayıt ile geçerli kayıt, iki sıra, sıfır yorumlu geçerli kayıt, yalnız puansız kayıt. Guide-data, kompakt guide-html ve Atlas preview; geçerli kayıt korunmalı. Normal legacy pariteyi gevşetme.
- LR-26: bundle-check kapsamı yapısal; bozuk boş olmayan XLSX geçebilir. README ve PC listesinde bunun açık olup olmadığını kontrol et; tam içerik doğrulaması diye sunma.
- LR-27: karma tarihlerde taze alan güncellenir, eski veya aynı tarihli çelişkili alan korunur ve rejected_fields gerekçesi yazılır. Tamamen eski/çelişkili gözlemlerde önceki ret korunur.
- LR-28: tam onaylı plan sıfır kartla tamamlandığında completed_empty, capture-status.json, exit 3, kuyrukta ayrı durum; normal export yok, sonraki iş durur. Eksik/yanlış/engel durumları boş başarı değil. Gerçek staged subprocess scanner-double ve Python guard; gerçek Google isteği yok. 100 arama sınırı geri gelmemeli.
- Kaynak ve aynı commit [Windows ZIP](https://github.com/cisey/local-radar/actions/runs/49822801073/artifacts/17012992416) SHA256 `7636c9970524cabbd84a3a6f8aed0177ed35ac524e7c2cc87e9e28313e27a080`. İndir, CRC/PE/manifest/13 kaynak ve lock blob eşleşmelerini kontrol et. [Migration CI](https://github.com/cisey/local-radar/actions/runs/49822801145) ve [Windows CI](https://github.com/cisey/local-radar/actions/runs/49822801073) geliştirici kanıtı, bağımsız test yerine geçmez.

En az bir yeni olumsuz girdiyle her uygulanabilir yeni veri kusurunu tekrar sınamayı tercih et. Sonuçları LR-24–28 için PASS/FAIL/NOT_RUN, komutlar ve yeni bulgular şeklinde yaz. Kaynak değiştirme, commit/push/merge/deploy, ücretli servis veya toplu canlı istek yok. Saf Rust 480 sınır farkı, gerçek PC/tarayıcı/Telegram/Atlas üretim akışı önceki açık kabul şartlarıdır; bu dar denetim onları kapatmaz. Main'e izin değildir.

Teslim: LOCAL_RADAR_RUST_HEDEFLI_KABUL.md.
