# Local Radar Rust — ikinci bağımsız teknik denetim

## Sabit hedef ve kapsam
- Depo: https://github.com/cisey/local-radar
- Dal: rust-migration
- Denetlenecek **sabit kaynak commit**: `f78b26b087ee00c623f8c70b2063a9c031103c93`
- Önceki denetim commit: `74e2fbfee6cab50f7bbdd1a4934cd86bceac4102`
- Main referansı: `9e1060acb63f55b2192964ff9ca3899102e90881`
- Önceki rapor: LOCAL_RADAR_RUST_BAGIMSIZ_DENETIM.md (CLI koşullu, Windows ZIP ret, main ret).
- Bulgu takibi: [AUDIT_TRACKER.md](AUDIT_TRACKER.md). Geliştirici beyanıdır; bağımsız kanıt değildir.
- Teslim: **LOCAL_RADAR_RUST_IKINCI_BAGIMSIZ_DENETIM.md**

## Zorunlu tekrarlar
1. Temiz checkout ile locked Rust build, 60 unit + 1 doctest, strict Clippy ve tüm çevrimdışı entegrasyonları bağımsız çalıştır. Windows erişimin yoksa not_run; CI ile bağımsız sonucu ayır. Önceki LR-01–23 her biri için durum, dosya/satır, kanıt, açık sınır. Yeni hataları da araştır.
2. LR-21: Bu kez aynı kaynak commit'e ait gerçek Windows ZIP'i indir. CRC, x64 PE, her iki EXE hash, lock/dependency SHA256, 13 Python kaynağının ham Git blob'ları ve dosya listesini bağımsız doğrula. PowerShell parser ve Paket-Kontrol.ps1 gerçek çalışması mümkünse tekrar; bozuk/eksik/ek kaynak, yanlış manifest ve no-clobber negatifleri. Linux'ta Windows EXE çalıştırılmış gibi raporlama.
3. LR-22: symlink venv üzerinden gerçek sys.prefix kontrolü, Shapely oracle; trim decimal, bool ve underscore koordinat sözleşmesi; oracle/records/ADM/site hash delilleri. İlk denetimdeki venv hatasını yeniden üretmeye çalış.
4. LR-23: sayısı eşit fakat yanlış/duplicate keyword, center/zoom, encoding ve Unicode/literal plus, kaynak değişikliği, kısmi/overbudget scanner-double; >100 gerçek plan sayısı ve 500 kuyruk; 250 checkpoint resume. Sabit 100 tavanı yeniden konmadı. Canlı Google testi değil.
5. LR-02–05/09/19: 0–5 puan, koordinat aralığı, aynı ad farklı Place ID, CSV formula, kompakt guide HTML ve unsafe URL, geçersiz yüksek yorumlu kayıtların dedup ve Atlas'ta gerçek kaydı ezmemesi, farklı kaynaklardan eksen birleştirme yok, eski telefon/web/adres ve per-field tarih (eski/same-date/unknown). Bundle-check eksik dosya, forged manifest, duplicate/path traversal, yanlış kayıt sayısı; legacy raw unrated ayrı metrik. Pinned Atlas normal referans paritesini tekrar çalıştır. Gerçek mekan ve tam üretim Atlas kabulü değildir.
6. LR-06: 978 iç/dış ve 6811 gerçek ADM'den üretilmiş sınır/eşik noktası; beklenen strict Rust 480 fark, 6331 doğrudan, GEOS 480 aday doğrulaması, 0 unresolved. Strict başarısızlığı saklama; GEOS raporu veri atamasını otomatik değiştirmez. Yeni mutasyonlarla aday doğrulayıcıyı sınamaya çalış.
7. En az üç yeni olumsuz/mutasyon senaryosunu geçici kopya/fixture'da bağımsız çalıştır. Mevcut testleri gevşetme. Başarısız ve not_run sonuçlarını ayrı yaz. Gerçek Windows GUI/uyku, gerçek canlı tarama, Telegram, gerçek mekan, gerçek Atlas verisi ve tam eski iş akışı yapılmadıysa açık kalsın. Deterministik derleme aynı ortamda önceki deneyle sınırlı, farklı runner image başarısızlığı korunur.
8. Kaynak değiştirme, commit, push, merge, deploy veya ücretli servis yok. Toplu canlı tarama yok. Main/Lezzet Atlası değişmez. Denetim kararı yalnız doğrulanan kapsam için; kullanıcı PC kabulünün yerine geçmez.

## Geliştirici test kanıtları (tekrar doğrula)
- [Güncel Windows/Linux 60 test + doctest ve entegrasyon](https://github.com/cisey/local-radar/actions/runs/49817361748) SUCCESS.
- [Güncel Windows paket CI](https://github.com/cisey/local-radar/actions/runs/49817361757) SUCCESS.
- [Aynı commit ZIP](https://github.com/cisey/local-radar/actions/runs/49817361757/artifacts/17008804436), SHA256 d0d6fb140d018280a4c1445e8b79f9a3e986634d0f6d88ff6b866d5007874013. CLI 7269f03e7e6492e2ad484bebeaeacd9c09442736b8fef6839a81dd212e520313; GUI 101084062a5986981ab69367828d2de2108a2b8722173248fdd5c87785f0ed57.
- [Önceki kodun Atlas referans testi](https://github.com/cisey/local-radar/actions/runs/49816244938) SUCCESS; [gerçek ADM strict](https://github.com/cisey/local-radar/actions/runs/49817135579) FAILURE (480 fark, ayrı GEOS assertions başarılı).
- [RustSec önceki locked graph](https://github.com/cisey/local-radar/actions/runs/49787557907) 0+0, lock SHA256 e1c9963fe2cc65304f311289e4a50af220b82c5fc493fdf63bc62eb7ea63bb21 değişmedi. Güncel advisory tekrar bakılmalı.
- [Güncel PC kabul listesi](windows/PC-ACCEPTANCE-CURRENT.md).

Rapor: LR-01–23 ve yeni bulgular; her bulgu önem derecesi, kaynak satırı, komut, tekrarlanabilir beklenen/gerçek, bağımsız sonuç, CI sonucu, kalan risk ve öneri. Kabul/koşullu/ret kararını offline CLI, Windows paket, gerçek iş akışı ve main için ayrı ver.
