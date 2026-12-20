# Pazar radarı — denetim ve öneri (14.11.2026)

Betik (`tools/radar_izni.sh`) **çalıştırılmadı**. Bu belge kullanıcının onayı için yazıldı.

## Mevcut betiğin denetimi
| Konu | Bulgu |
|---|---|
| Kaynak | Apify Store herkese açık araç listesi (`api.apify.com/v2/store`), girişsiz, ücretsiz |
| Erişim | Kaynak kaydı host ve yol önekini daraltıyor; ama izin dosyası `targets: web:*` diyor ve **2036'ya kadar** geçerli. İkisi de istenenden geniş. |
| Koşullar | 13.11'de okundu: aşırı yük yasak, içerik yeniden yayımlanamaz. Yalnız iç değerlendirme. |
| Maliyet | CHF 0; günde en çok 12 istek |
| Veri güvenliği | Kişisel veri yok; sonuç PUBLIC; dışarı yalnız arama sorgusu çıkıyor |
| Değeri | **Dar.** Yalnız kazıma/otomasyon araçlarının popülerliğini gösterir; müşteri gruplarının neye ödediğini değil. |

## Önerilen yaklaşım: tek ilan değil, toplu talep
Gece bulunan 5 kartın hatası, tek alıcılı ilanın problem sayılmasıydı. Radar, **aynı hizmeti satın alan alıcı sayısını ve toplam bütçeyi** ölçmeli. Görev paylaşımı:
1. **Fetch Gateway (kod, ücretsiz):** izinli kaynaktan çeker. Kaynak, alıcı, kategori, değer, tarih ve bağlantı kaydedilir.
2. **Kod:** kategori ve ülke başına alıcı sayısı, toplam ve ortanca değer, tekrar sıklığı; pazar düzeyinde talep tablosu.
3. **Jev (kuruş):** her kaydın hizmet sınıfı ve "yazılım/otomasyonla teslim edilebilir mi" etiketi.
4. **Codex (ücretsiz kota):** yalnız bu tablodan, kaynağı belli satırlarla problem kartı yazar. Kanıt düzeyi KAYNAKLI olabilir, çünkü çok alıcı ve resmî kayıt.
5. **Claude (kıt):** yalnız en iyi 2–3 kartın web doğrulaması.

## Kaynak sırası (öneri)
| Sıra | Kaynak | Neden | Durum |
|---|---|---|---|
| 1 | **UK Contracts Finder** (zaten kayıtlı, SRC-UK-CF) | Resmî, girişsiz; ihaleler kategori kodu ve değer taşıyor | Yeni izin gerekmez. Mevcut 17 kaydın toplanması kodla yapılabilir |
| 2 | **TED (AB ihaleleri, resmî açık veri API'si)** | 27 ülke; CPV kategorisiyle pazar düzeyinde talep | [DOĞRULANACAK: kullanım koşulları ve hız sınırı]; yeni kaynak + dar izin gerekir |
| 3 | **Stack Exchange API** (girişsiz günlük kota) | Tekrarlayan teknik sorunlar ve ödüllü sorular = yinelenen ihtiyaç | [DOĞRULANACAK: koşullar]; yeni kaynak + dar izin |
| 4 | Apify Store (mevcut betik) | Araç pazarında fiyat ve kullanıcı sayısı | Daraltılmış izinle |

## Dar izin önerisi (her kaynak için ayrı)
- Hedef yalnız kaynağın hostu ve yol öneki; `web:*` yok.
- Geçerlilik **30 gün**, sonra yeniden gözden geçirme; günde en çok 12–24 istek; dakikada 1–2.
- Ücret 0; veri sınıfı PUBLIC; yeniden yayım yok.
- Geri alma: `bin/mentis permission revoke <izin>`.

## Kullanıcıdan istenen
1. Sıra 1 (izinsiz, mevcut veriyle toplama) başlasın mı? Benim önerim: evet.
2. TED ve Stack Exchange için koşulları okuyup dar izin dosyalarını hazırlayayım mı? Betikler yine senin çalıştırman için hazırlanır.
3. Apify izni 30 gün ve dar hedefle yeniden yazılsın mı?
