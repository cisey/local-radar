## Local Radar v2.0.4

### Türkçe
- Masaüstü pencere büyütme/küçültmede modern Tk temasının gereksiz tekrar çizimleri azaltıldı; yuvarlak köşeler, renkler ve native kontroller korundu.
- Dar pencerede kategori ve seçenek metinleri daha kısa; özel arama kutusu için daha fazla yer ayrıldı. Hiçbir kategori, tarama seçeneği ya da çıktı kaldırılmadı.
- Windows CI ölçümünde boş Türkçe pencere boyutlandırma medyanı **2.155 ms → 117 ms**, 1.000 sentetik log satırıyla **2.730 ms → 157 ms**. Bu ölçüm gerçek Windows test ortamına aittir; fiziksel kullanıcı bilgisayarı sonucu değildir. [Ölçüm kanıtı](https://github.com/cisey/local-radar/actions/runs/52720294655/artifacts/18228611522).
- Tarama motoru ve tarama verisi şeması değiştirilmedi. Bu kaynak paket, etkin gece/konaklama taramasını otomatik güncellemez veya durdurmaz.

**Windows:** ZIP'i ayrı bir klasöre açın. Python 3.10+ ve `requirements.txt` bağımlılıkları gerekir. `local_radar_window.pyw` dosyasını çift tıklayın. Bu bağımsız EXE değil, kaynak pakettir. Mevcut çalışan taramayı yarıda kesmeyin; önce ayrı kopyada deneyin, verilerinizi ve ayarlarınızı koruyun.

### English
- Reduced repeated native Tk image redraws during window resizing while preserving the rounded visual theme and control behavior.
- More compact option labels and more space for custom search; no scan categories, options, or output formats removed.
- In an actual Windows CI Tk window, median resize time fell from 2,155 ms to 117 ms in the idle Turkish scenario, and from 2,730 ms to 157 ms with 1,000 synthetic log lines. This is runner evidence, not a physical user-PC acceptance test.
- Windows source ZIP (not a standalone EXE). Extract separately, install Python 3.10+ and dependencies, then double-click `local_radar_window.pyw`. Do not overwrite an active scan worktree.

The release workflow builds the archive directly from the exact source revision, checks ZIP contents and SHA-256, runs the offline test suite on the extracted package, and verifies the publicly uploaded assets. No live location collection is performed.
