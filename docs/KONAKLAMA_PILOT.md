# Konaklama Atlası · ilk iki il

Amaç: yeni bir tarayıcı veya veri sistemi inşa etmeden mevcut Local Radar'ın yerel Konaklama denetimi / planlama / eşleştirme araçlarıyla izinli tesis kayıtlarının kalitesini ve gerçek çalışma hızını ölçmek.

## Başlangıç

- İlk küçük pilot: Kocaeli/İzmit ve Sakarya/Sapanca (şehir otelleri ile villa/bungalov yoğunluğu farklı). Sonra kalan 26 ilçe.
- Kocaeli (12): Başiskele, Çayırova, Darıca, Derince, Dilovası, Gebze, Gölcük, İzmit, Kandıra, Karamürsel, Kartepe, Körfez.
- Sakarya (16): Adapazarı, Akyazı, Arifiye, Erenler, Ferizli, Geyve, Hendek, Karapürçek, Karasu, Kaynarca, Kocaali, Pamukova, Sapanca, Serdivan, Söğütlü, Taraklı.
- Konaklama türleri: otel/butik otel/motel, apart, pansiyon/hostel, villa, bungalov/tiny house, dağ evi, kamp/karavan, tatil köyü, öğretmenevi ve uygun sivil misafirhane.
- İzinli sürümü ve kaynağı belirli yerel Overture/OSM, halka açık yeniden kullanım izni olan resmi veri ve bağımsız işletme bilgileri; Google Haritalar [kullanım şartları](https://www.google.com/help/terms_maps/) gereği toplu Maps içeriği indirme/yeniden yayınlama yok. Kullanıcı tarafından açılan Google Haritalar bağlantısı yalnız bağımsız yer doğrulaması içindir. Puan/yorum yok; puanı olmayan bir tesisi eleme.
- Ham veriler, özel eşleştirme ve raporlar yerel ayrı çalışma klasöründe; **Yemek Atlası Gece Taraması'nın yayın ayarlarıyla çalıştırma**. Mevcut 'Konaklama' arama kategorisi yalnız üç terime sahip (otel, pansiyon, apart); bu, tam kapsamlı konaklama veri listesi değildir. Genel kategorilerin sınıflandırma sonucu bir tesisin gerçekten konaklama hizmeti verdiğini kanıtlamaz.

## Kayıt ve log

İlk iki ilçede başlangıç/bitiş, kaynak sürümü, yerel aday sayısı, her türün sayısı, açıkça dışlanan (yurt, konaklama olmayan vb.), tekrar adayları, eksik konum/telefon/site ve manuel inceleme sayısı kaydedilir. Aynı isim ya da yakın koordinat tek başına birleştirme gerekçesi değildir. Gerçek yer, konum ve tür örnekleri bağımsız kontrol edilir; şüpheli kayıtlar bekletilir.

Yerel masaüstü taramaları için `output/scan-logs/` altında zaman damgalı kayıt; Gece Taraması için `gece_log.txt`; arama bazında START, COMPLETE, INCOMPLETE, PAUSED; filtre özeti, `efficiency_report.txt`, `excluded_places.csv`, geçerli durum makbuzu ve SQLite ara kayıtları. Log bir kaydın doğruluk veya kaynak izni kanıtı değildir; private log/ham dosya yayınlanmaz.

Hedef üç günde bitirmek bir varsayımdır: ilk iki ilçenin ölçülen süre ve kalite sonuçları olmadan 28 ilçeye, ardından 81 ile kesin süre tahmini yapılmaz. Konum/kimlik sorunları raporda ayrılır, gerçek test ve veri yayın izni olmadan Konaklama Atlası'na aktarılmaz.

## Eşleştirme güvenlik kontrolleri (pilot)

- İnsan konaklaması olmayan apartman, hayvan pansiyonu, otel ekipmanı ve kapsam dışı öğrenci/askerî tesisler ayrı tutulur. Otel/restoran gibi birleşik veya belirsiz adlar incelemeye ayrılır; otomatik silinmez.
- Kısa marka adları, şube/blok farkları ve yalnız ortak bölge/pazarlama sözcüklerine dayanan benzerlikler manuel incelenir. İsim bloklaması sonuç vermediğinde aynı ilçe içindeki geçerli yakın koordinatlar sınırlı bir ek aday araması için kullanılır; yakınlık tek başına eşleşme değildir. Yoğun veri veya işlem bütçesi tükenince inceleme gerekir.
- `no_match` "yeni, doğrulanmış tesis" anlamına gelmez. Tüm sonuçlarda kimlik, konum, kaynak bağlantısı ve rota uygunluğu doğrulama bayrakları false kalır; raporlar yereldir. Sentetik testler gerçek tesisleri/konumları doğrulamaz.
