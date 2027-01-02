# Local Radar — istasyon eşleştirme pilotu (2 Ocak 2027)

## Kapsam

Yeni istasyon taraması değildir. Kaynak: kullanıcının cisey/akaryakit-sarj reposu, sabit `a13be95061d10cf1a4f6e7626d458fcd351f7812`; iki JSON dosyası için sabit SHA-256 ve kayıt sayısı kontrol edilir. 8.461 yakıt + 8.536 şarj = 16.997 kayıt. 186 kaynak konum çelişkisi ve Gaziantep LUMİCLE Doru örneği = 187 inceleme. Gerçek kaynak dosyasında **hazırlanan** pilot: Gaziantep 13 yakıt + 12 şarj, Kocaeli 13 yakıt + 12 şarj, toplam 50; 4 daha önce doğrulanmış kimlik kontrolü ve 15 çelişkili koordinat içerir. Bu, tamamlanmış Google araması değildir.

İki metin sorgusu (marka, istasyon adı, il, ilçe, tür), sağlam görünen koordinat için ikinci sorguda dar konum alanı. Çelişkili koordinat sorgu konumu olarak kullanılmaz. İki sorguda tek ortak kimlik bulunsa bile bu yalnız inceleme adayıdır; Google Maps'te işletme/adres ve bağımsız operatör kanıtı görmeden onay yok. Bilinen 4 kimlik gerçek kontrol grubu olup tüm istasyonların doğruluğunun istatistiksel garantisi değildir.

## Güvenlik ve ücret

- [Resmî Google Maps Demo Key](https://developers.google.com/maps/demo-key): geliştirme/prototip için, faturalandırma bilgisi gerektirmez; desteklenen API'lerde günlük 100 çağrı sınırı. Üretim kapsamı dışında; demo sonuçları canlıya veya ortak dosyalara otomatik taşınmaz.
- [Text Search](https://developers.google.com/maps/documentation/places/web-service/text-search), [fiyatlandırma](https://developers.google.com/maps/documentation/places/web-service/usage-and-billing): sadece `X-Goog-FieldMask: places.id`. Kimlik sorgusu ücretsiz SKU'dur. Normal anahtar üretime geçerken ayrıca faturalandırma hesabı şarttır; üretim anahtarı/ücretli alanlar/yorumlar/puanlar/koordinat API ile alınmaz; ücretli aşama onaylı değildir. Demo anahtarı ile ham detay alanları istenmez.
- [Place ID saklama](https://developers.google.com/maps/documentation/places/web-service/place-id): kimlikleri kaydetmek mümkündür; 12 ay sonrasında tekrar kontrol önerilir. Pilot kimlikleri sadece yerel inceleme adaylarıdır; üretimde kullanmadan önce ayrı izin ve yayın kapısı.
- Anahtar GUI gizli girişinde veya yalnız yerel `LOCAL_RADAR_MAPS_DEMO_KEY` ortam değişkeninde; ayarlar, repo, log, plan veya çıktıda saklanmaz. HTTP yönlendirme yok, sabit HTTPS adresi; hata içeriği, ham API verisi, puan/yorum toplanmaz. Her çağrı sayacı **gönderimden önce** diske güvenli kaydedilir. Kesinti, hata ve belirsiz gönderimde otomatik yeniden deneme yapılmaz. 100 istek sabit pilot sınırı; aynı pilot yeniden başlatılırsa tamamlanmış isteklere dönülmez. Demo sağlayıcısı ayrıca günlük kota uygular. Google sayfası/Places verisi scraping yapılmaz.

## Çalıştırma

GUI: Local Radar → **İstasyon eşleştir** → **50 istasyonu hazırla**. İstersen sabit JSON dosyalarının yerel klasörünü seç; aksi halde kendi public GitHub repo snapshot'ı salt okunur indirilir. Demo anahtarını resmi sayfadan kendin oluşturup yalnızca maskeli girişe yapıştır. Kart veya anahtar sohbetten istenmez. **Demo eşleştirmeyi başlat**; durdurma, devam etme, yerel rapor. Aday tekilse seçip Google Haritalar'da açabilirsin. Otomatik onay ve yayın yok.

CLI:
```sh
python -m local_radar.station_match prepare
python -m local_radar.station_match demo --prompt-key
python -m local_radar.station_match summary
```

Çıktılar varsayılan `output/station-match-demo-v1/plan.json`, `state.json`; mevcut Local Radar taraması, havuzu, konaklama listesi, repo veya Atlas'a yazılmaz. Gerçek kaynak doğrulaması işlem başlamadan tekrar yapılır. Program mevcut planı farklı planla değiştirmez.

İlk geliştirme aşamasında gerçek kaynakla plan oluşturuldu; testler sahte yanıtlar/anahtar ile istek, iki sorgu kesişimi, şüpheli koordinat, 100 istek sınırı, kayıt devamı, bozuk plan ve gizlilik kontrolünü doğrular. Bu ilk aşamada gerçek Google API sorgusu yapılmamıştı; gerçek demo özel yerel çıktı olarak çalıştırılır. Sonraki karar gerçek kontrol grubu doğruluğu ve manuel inceleme örneğinden sonra; üretim yetkilendirmesi, ortak kaynak kimliği eşlemesi ve Atlas aktarımı ayrı aşamadır.

## Çapraz kayıt kontrolü

Aynı Place ID farklı kaynak kayıtlarının aday listelerinde görünürse, tek aday olsa bile çakışma olarak işaretlenir. 100 istek tamamlandığında başlat düğmesi devre dışı kalır. Çakışma yalnız inceleme uyarısıdır; eski özel pilot dosyasını değiştirmez, yeni API çağrısı yapmaz, otomatik kabul veya yayın izni üretmez. Aday harita sayfasındaki marka, tesis ve bağımsız resmî işletme kanıtı ayrıca doğrulanmalıdır.
