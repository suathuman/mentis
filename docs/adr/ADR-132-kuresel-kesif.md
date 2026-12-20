> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-132: Küresel keşif — coğrafi önyargının ölçülmesi ve ülke başına ayrı kanıt

**Durum:** KARAR (uygulanan) + ÖNERİ (kaynaklar) — 14 Kasım 2026. Kullanıcı talimatı: "Küresel düşünmeli, fakat hangi ülkede gerçekten avantajımız varsa oradan başlamalıyız."

## Ölçülen coğrafi önyargı (14.11)
| Katman | Kaynak | Coğrafya | Kanıt türü |
|---|---|---|---|
| Ödeme kanıtı | UK Contracts Finder (46 istek) | yalnız GB, yalnız kamu | kazanılmış sözleşme |
| Fırsat adayları | Hacker News (1.779 istek), Remotive (6) | ağırlıkla ABD teknoloji, uzaktan iş | iş ilanı (talep değil) |
| Öğrenme | video kanalları | ağırlıkla TR ve ABD içerik üreticileri | anlatıcı iddiası |
| Özel sektör ödeme verisi | — | **hiçbir ülke** | — |

Bölge kapsamı **1/13**. Araştırılmamış: Kuzey Amerika, Latin Amerika, DACH, Batı ve Güney Avrupa, Kuzey Avrupa, Orta ve Doğu Avrupa, Türkiye ve Orta Doğu, Afrika, Güney Asya, Doğu Asya, Güneydoğu Asya, Okyanusya.

## Karar (uygulandı)
1. **Kâşif yönergesi:** veri UK ağırlıklı olsa da hedef pazarı veri belirlemez. Ülkeler arası benzerlik kanıt değildir. En büyük pazar en iyi başlangıç pazarı olmayabilir: ödeme isteği, müşteri başına değer, erişim maliyeti, dil, hukuk/vergi, ödeme altyapısı, güven ve uzaktan teslim birlikte düşünülür. Kullanıcının İsviçre'de olması satış yetkisi değil, ikinci aşamada doğrulanacak olası avantajdır.
2. **Kart alanları:** küresel tekrar (tek ülke / çok ülke), ülke başına kanıt düzeyi listesi ("pazarlar"; kanıt yoksa "yok") ve başlangıç pazarı önerisi. "Çok pazarda kanıt" boyutu en az iki ülkede ayrı kanıt ister; SCALE ölçüsüne girer.
3. **Yedi günlük ölçüm:** kanıtlı ülkeler, ülke başına düzeyler, araştırılmamış bölgeler, bölge kapsamı, çok ülkede tekrarlayan ve çok pazarda kanıtlı kart sayısı.

## Kaynak değerlendirmesi (öneri; hiçbiri etkin değil)
| Kaynak | Değeri | Koşullar | Karar |
|---|---|---|---|
| Apple iTunes Search API | ülke başına uygulama | Koşullar içeriği **tanıtmak** içindir (rozet zorunlu); pazar analizi açıkça izinli değil | **kullanılmaz** |
| World Bank API | ülke ödeme kapasitesi | Düzeltme (ADR-133): kendi veri setleri CC BY 4.0, ticari kullanım dahil; genel API kısıtı veri seti dışı materyal için | taslak hazır (ADR-133) |
| Eurostat API | AB/EFTA'da ülke × sektör bazında işletmelerin yazılım, bulut ve YZ satın alma oranları | Komisyon yeniden kullanım politikası (ticari dahil) beklenir [DOĞRULANACAK] | taslak hazır |
| US Census Data API | ABD'de sektör bazında YZ/yazılım kullanımı | federal veri [DOĞRULANACAK] | taslak hazır |
| TED günlük paketleri | AB 27 ülke kamu alımı | serbest yeniden kullanım; dosyaya çekme kipi gerekir (ADR-130) | onay bekliyor |
| Apify Store | küresel araç pazarı fiyat ve kullanıcı | iç değerlendirme; dar izin önerildi | onay bekliyor |

Bu istatistikler **pazar yapısı** kanıtıdır, ödeme kanıtı değildir. Ödeme kanıtı için hedef ülkede ayrı doğrulama gerekir: ücretli müşteri, yayımlanmış fiyat ve satın alma kaydı.

## Kota ilkesi
Bütün dünya sürekli taranmaz. Yüksek değerli sinyal (çok alıcı + ödeme kanıtı) bulunan problem, aday 2–3 pazarda derinlemesine doğrulanır. Ülke doğrulama soruları Claude web araştırmasına gider (günlük pay içinde).

**Test:** `tests/test_kesif.py`, `tests/test_talep.py`.
