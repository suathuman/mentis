> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-097: Pazar radarı — platformların sürekli taranması ve beş soruluk talep kartı

**Durum:** ÖNERİ (plan) — 12 Kasım 2026. Kullanıcı talimatı: "MENTIS iş fikirleri ararken bu platformları sürekli ve hızlı taramak, bulmak, analiz etmek, değerlendirmek, test etmek ve karşılaştırmak için Jev'i kullanabilir; sen de düşün, planla, ekle." Dayanak: kullanıcının verdiği kaynak listesi ve "beş soru" mantığı.

## İlke: tek platformdaki tek sayı bir fikri doğrulamaz
Her girişim fikri için beş soru **farklı kaynaklardan** yanıtlanır; yanıtlar bir **talep kartı**nda toplanır:
1. İnsanlar ne istiyor? (açık iş, ihale, arama)
2. Ne kadar ödüyorlar? (bütçe, fiyat)
3. Kaç kişi alıyor? (satış adedi, kurulum, doğrulanmış gelir)
4. Pazar ne kadar dolu? (rakip ve yorum sayısı)
5. Neyden şikâyetçiler? (düşük puanlı yorumlar)

Kartta her sorunun kaynağı, tarihi ve örneklem sayısı yazılır; yanıtsız soru "kanıt yok" kalır. En az üç soru iki ayrı kaynaktan yanıtlanmadan girişim "talep doğrulama" aşamasının üstüne çıkamaz (ADR-077 çıtasının somut hâli).

## İş bölümü
- **Kod:** kaynağı çeker (Fetch Gateway, kayıtlı kaynak, izin), ayrıştırır, sayar, ortanca ve dağılım hesaplar, kartı yazar. Sayıyı model üretmez.
- **Jev (karar modeli, ADR-095):** her kaydı etiketler — hangi iş alanı, hizmet talebi mi, tek kişi teslim edebilir mi, şikâyetin türü ne. Binlerce kayıt için kuruş düzeyinde ve saniyeler içinde.
- **Yazan model:** yalnız kartı okuyup girişim önerisini ve eleştirisini yazar; ham kayıtları okumaz (maliyet ilkesi, ADR-094).

## Kaynaklar ve sıra
| Sıra | Kaynak | Hangi soru | Erişim (12.11.2026 denemesi) | Gereken |
|---|---|---|---|---|
| 1 | Apify Store | 3, 2, 4 | Girişsiz çalıştı: araç başına toplam ve 30 günlük kullanıcı, yorum, fiyat modeli | Koşulları oku, kaynak kaydı + izin |
| 1 | WordPress.org eklenti API'si | 3, 4 | Girişsiz (belgeye göre aktif kurulum alanı var) | Aynı |
| 1 | TED (AB ihaleleri) | 1, 2 | Girişsiz arama çalıştı | Aynı |
| 1 | Hacker News (Algolia arama) | 1 | Girişsiz çalıştı; HN zaten kayıtlı kaynak | Yeni sorgular |
| 2 | Find a Tender / Contracts Finder (UK) | 1, 2 | Contracts Finder zaten kayıtlı | Find a Tender kaydı |
| 2 | TrustMRR | 3 | Resmî API var; anahtar gerekir, ücretli olup olmadığı okunmadı | Kullanıcı anahtarı |
| 2 | Envato (CodeCanyon/ThemeForest) | 2, 3 | Resmî API; kişisel belirteç gerekir | Kullanıcı belirteci |
| 3 | Upwork, Freelancer.com | 1, 2 | Resmî API; hesap, başvuru ve koşul onayı gerekir | Kullanıcı hesabı ve koşulların okunması |
| 3 | Etsy, Whop, Gumroad | 2, 3 | Resmî API; anahtar gerekir | Kullanıcı anahtarı |
| — | Product Hunt, Reddit | — | Ticari kullanım ayrı izin ister | İzin alınmadan **kullanılmaz** |
| — | Fiverr, Shopify App Store, Chrome Web Store, freelancermap | — | Herkese açık pazar API'si yok | Kazıma yapılmaz; yalnız araştırma sağlayıcısıyla elle bakış |

Her kaynak ayrı ayrı alınır: kullanım koşulu okunur ve kayda yazılır, kaynak kaydı ve çekme izni kullanıcı imzasıyla verilir (mevcut keşif düzeni). Giriş, erişim engeli ya da bot koruması aşılmaz.

## Adımlar
1. **Sinyal tablosu ve etiketleme:** kaynak-bağımsız "pazar kaydı" (ne, fiyat, alan sayısı, puan, tarih, bağlantı) + Jev etiketi (iş alanı, tür). Ölçüm: 200 elle etiketli kayıtta Jev doğruluğu; %90'ın altındaysa yalnız ön eleme olarak kullanılır.
2. **İlk dört kaynak** (sıra 1) ve günlük tarama.
3. **Talep kartı:** girişim başına beş soru; girişim gözden geçirmesine kanıt olarak girer; portföyde ve 3B ekranda görünür.
4. **Karşılaştırma:** aynı alan için kaynaklar arası tutarlılık (ör. çok talep + az satış = doymamış mı, satılamıyor mu) ve haftalık değişim.
5. Sıra 2 ve 3 kaynakları, kullanıcı anahtarları geldikçe.

## Riskler
- Platform sayıları kendi beyanlarıdır (ör. "toplam kullanıcı" deneme kullanıcılarını içerir); kart bunu kaynak notunda taşır.
- Etiketleyici hatası sistematik olabilir: adım 1'deki elle etiketli ölçüm bu yüzden zorunludur.
- Koşullar değişir: her kaynak kaydında koşulun okunduğu tarih durur; yılda en az bir kez yeniden okunur.
