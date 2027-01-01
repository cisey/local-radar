# Export safety / Dışa aktarım güvenliği

## Türkçe

- XLSX: kaynak metni açıkça metin hücresi olarak kaydedilir (formül/hata tipi değil). Puan ve sayısal değerlerin veri tipi korunur. Yalnızca izin verilen doğrudan HTTPS Google Haritalar adreslerine tıklanabilir bağlantı eklenir.
- CSV: formül gibi başlayabilen metinler (boşluk, kontrol veya biçim karakterleri dahil) tek tırnakla korunur. CSV hücre tiplerini desteklemez; uygulamalar ve kaydedip yeniden açma davranışı farklı olabilir. Elektronik tabloda XLSX, kayıpsız ham değerler gerektiğinde JSON kullanın. Kayıtlar ve iç havuz metni değiştirilmez.
- Rehber/KML: izin verilen Google Haritalar bağlantısı yapısal olarak doğrulanamayan kayıt `İnceleme` notuyla özel çıktıda korunur, yeni kamuya açık rehber ve haritada kullanılmaz. Eski rehberden yeniden üretme ve popüler sayfa oluşturma yolu da güvenli adres kontrolünden geçer. Kısa bağlantı/başka host, HTTP, kullanıcı bilgisi, port, yönlendirme yolu veya `..` gibi kaçış yolu kabul edilmez. Bu kontrol mekânın veya konumun gerçekliğini doğrulamaz.
- Var olan HTML/XLSX/CSV dosyaları otomatik olarak değiştirilmez; düzeltme yeni üretim içindir. Bir dosya güvenilmez kaynaktan gelmişse açmadan önce güvenli biçimde yeniden üretin.

## English

- XLSX: source strings are explicitly stored as text cells, not formulas or spreadsheet errors. Numeric ratings and values retain their data type. Only allowlisted direct HTTPS Google Maps addresses are given clickable hyperlink relationships.
- CSV: formula-like leading text (including whitespace, control or formatting prefixes) is neutralized with an apostrophe. CSV cannot declare cell types; client behavior or saving and reopening may vary. Prefer XLSX for spreadsheets and JSON for lossless source values. Internal pool data and original values are not rewritten.
- Guide/KML: a structurally invalid Maps URL leaves the record available for private review with an `İnceleme` note rather than in newly generated public map/guide output. Rebuilding legacy guides and generating popular-place pages applies the same URL allowlist. Short links/other hosts, HTTP, credentials, ports, redirect paths or traversal segments are not accepted. This is structural validation, not a verification of place identity or coordinates.
- Existing HTML/XLSX/CSV files are not modified automatically; the safeguards apply to new exports. Regenerate an untrusted old export safely before opening it.

Offline regression: `python -m unittest test_export_security -v`. Synthetic arithmetic expressions and test URLs only; no scraping, no personal data and no request to a third-party map service.
