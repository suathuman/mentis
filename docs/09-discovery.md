> MENTIS Şartnamesi v1.1 · Bölüm 9 · [Dizin](../README.md) · [Çalışma protokolü](../CLAUDE.md)

# 9. Discovery & Source Intelligence — bağımsız, sürekli ve uyarlanabilir araştırma

## 9.1. Araştırmanın amacı [KARAR]

MENTIS yalnızca örneklenen bağlantılara veya mevcut bilgimize bağlı kalmayacak. Görevin riskine ve değerine göre **yeni kaynak/araç/yöntem/pazar/iş modeli keşfedecek**, kaynak güvenilirliği ve erişim şartlarını denetleyecek, kanıtları karşılaştıracak, belirsizlikleri açık tutacak ve yeterli kanıt oluşunca araştırmadan prototip/test/gerçek doğrulamaya geçecek.

Araştırmanın iki temel çıktısı vardır: **bilgi/karar kalitesi** ve **somut uygulanabilir sonraki adım**. Sonsuz araştırma yerine bounded research, stopping rule, marginal information value, deney ve gerektiğinde onaylı bekleme vardır.

## 9.2. Kaynak keşif durum makinesi

`DISCOVERED → CLASSIFIED → ACCESS_CHECKED → QUALITY_EVALUATED → SANDBOX_TESTED → APPROVED_FOR_SCOPE → MONITORED → REVIEWED`, olası `QUARANTINED`, `DEPRECATED`, `REVOKED`. Her yeni kaynak otomatik üretim yetkisine sahip değildir. Düşük riskli ve ücretsiz kamu verisinin araştırılması izinli kapsamda otomatik olabilir; yeni ücretli servis, hesap, hassas veri erişimi veya dış yayın için gerekli onay alınır.

## 9.3. Source Registry sözleşmesi

`source_id`, `name`, `official_url`, `category`, `capabilities`, `regions`, `sectors`, `data_fields`, `auth_mode`, `API_version`, `rate_limit`, `credit_unit`, `currency/cost_estimate`, `usage_terms`, `robots/platform_rules`, `personal_data_basis`, `retention_allowed`, `redistribution_allowed`, `reliability`, `freshness`, `completeness`, `unique_contribution`, `independence_group`, `security_risk`, `last_verified`, `next_review_trigger`, `fallback_sources`, `test_results`, `owner_scope`, `status`.

## 9.4. Kaynak verimi ölçütleri

- `Discovery Yield`: yeni ve doğrulanabilir fırsat/bulgu / kaynak işleme maliyeti.
- `Qualification Precision`: gerçek uygun fırsat sayısı / değerlendirilen adaylar.
- `Unique Contribution`: diğer kaynakların sağlayamadığı geçerli kanıt.
- `Verification Value`: kritik belirsizlik ve hata azalması.
- `Commercial Yield`: sonradan doğrulanmış satış ve katkı kârı (uygunsa).
- `Research Utility`: CORE ve teknik hedeflerde daha doğru karar, zaman kazanımı, güvenlik/performans iyileşmesi.
- `Cost`, `Latency`, `Freshness`, `Rate Limits`, `Reliability`, `Compliance Risk`.

Bütün kaynaklar yalnızca para ürettikleri için değerlendirilmeyecek; bilimsel ve kişisel araştırma kaynaklarında doğruluk ve kullanıcı değeri esastır.

## 9.5. Kaynakların araştırma aday havuzu — başlangıç, üst sınır değil

**Resmî ihaleler ve açık talepler**

| Kaynak | İlk işlev | Entegrasyon/araştırma notu |
|---|---|---|
| [SIMAP — İsviçre kamu ihaleleri](https://www.simap.ch/en) | Yayımlanmış talepler, kamu alımları, kayıtlı aramalar | Resmî arama/bildirim, kullanım koşulu; API olduğu varsayılmaz · *10.11.2026:* arama sonuçlarında görünen, simap.ch derneği antetli bir kılavuz `simap.ch/api-doc/` adresini API dokümanı olarak gösteriyor; sayfa buradan okunamadı (çerez duvarı). Tarayıcıdan açılıp erişim koşulları okunmadan API varsayılmaz (`O-38`) |
| [EU TED Search API](https://docs.ted.europa.eu/api/latest/search.html) | Avrupa kamu ihaleleri, yeniden kullanılabilir yayımlanmış ilanlar | Resmî arama API, CPV/NUTS, güncellik ve ihale koşulları |
| [UK Contracts Finder API](https://www.contractsfinder.service.gov.uk/apidocumentation) | UK açık talep ve geçmiş ihale verisi | Resmî arama/veri API; yayımlama endpointleri ayrı yetki ister |
| Upwork ve benzeri izinli iş pazaryerleri | Bütçeli açık projeler, hizmet ihtiyacı | Platformun izin verdiği API/bildirim; izinsiz scraping/otomasyon yok |
| Kamu/özel sektör RFP, ilan ve procurement kaynakları | Sektörel ihale ve satın alma talepleri | MENTIS kendi keşfeder, uygunluğu inceler |

**Şirket keşfi, karar verici ve teknoloji/niyet verisi**

| Kaynak | Başlıca kullanım | Dikkat |
|---|---|---|
| [Zefix](https://www.zefix.admin.ch/) | İsviçre resmî şirket ve tescil verileri | Güncel resmî veri erişimi, koşul ve API kontrolü |
| [Companies House API](https://developer.company-information.service.gov.uk/) | UK şirket bilgisi, tescil ve değişiklik | API anahtarı, limit, tazelik ve şirket kimlik eşleştirme |
| [Apollo](https://docs.apollo.io/reference/people-api-search) | Şirket, kişi, pozisyon, teknoloji ve işe alım filtreleri | Arama ≠ email; ayrı enrichment/kredi ve veri izni |
| [Apollo People Enrichment](https://docs.apollo.io/reference/people-enrichment) | Gerekli ve yetkili durumda kişi iletişim verisi | Eşleşme güveni, endpoint/plan erişimi, kredi, veri koruması |
| [Clay](https://www.clay.com/) | Çok sağlayıcılı waterfall/veri iş akışları | Abonelik/kredi, veri işleme, sağlayıcı erişimleri |
| [Hunter.io](https://hunter.io/) | Domain/email bulma ve doğrulama | `valid/invalid/accept_all/unknown` ≠ iletişim izni |
| [Cognism](https://www.cognism.com/) | Alternatif B2B veri/işe alım/niyet | Bölge kapsaması, API, maliyet ve hukuki uygunluk test edilmeli |
| [G2 Buyer Intent](https://sell.g2.com/buyer-intent) | Şirket düzeyinde yazılım araştırma sinyali | Kişinin kesin satın alma isteği olduğu çıkarılamaz |
| [Google Ads Keyword Planning](https://developers.google.com/google-ads/api/docs/keyword-planning/overview) | Arama talebi, anahtar kelime ve rekabet | Yetkili Ads API erişimi ve yorumlama |
| [Shopify Partner Directory](https://www.shopify.com/partners/directory) | Hizmet türleri, rakip konumlandırma | Pazar analizi; otomasyon/iletişim yetkisi ayrı |

**Ek aday araştırma havuzu (entegrasyon kararı değil):** ZoomInfo, Lusha, People Data Labs, RocketReach, Dropcontact, Prospeo, Snov.io, BuiltWith, Similarweb, Crunchbase, 6sense, Demandbase, çeşitli CRM/ilgi sinyali sağlayıcıları, yerel firma dizinleri, SEO araçları, teknik topluluklar ve yetkili kamu verisi.

**Fikir, öğrenme ve rakip analizi kaynakları:** Resmî API ve SDK dokümanları, GitHub, bilimsel çalışmalar, ürün yorumları, yazılım toplulukları, orijinal Reddit tartışmaları, erişilebilir öğretici/transkriptler, pazar raporları, uygun YouTube eğitimleri (önceki görüşmelerde örneklenen Burhan Kocabıyık kanalı dahil), [TrustMRR](https://trustmrr.com/) gibi iş modeli araştırma kaynakları. **Fikir içeriği ödeme talebini doğrulamaz**; gerçek müşteri işlemi ayrı kanıt olmalıdır. Telif, lisans, platform şartları ve mümkün olduğunda resmî API/izinli export tercih edilir.

## 9.6. Araştırma stratejisi

1. Soruyu ve kararın etkisini belirle; kaynak envanterinden uygun adayları sırala.
2. Açık/ücretsiz/resmî ve güvenilir bilgiyle başla; gerekiyorsa farklı ve bağımsız kaynak ekle.
3. Kaynaklar çelişirse tarihlere, orijinal belgeye ve bağımsızlığa göre değerlendir.
4. Araştırma düzeyi risk, belirsizlik, karar maliyeti, zaman baskısı ve öğrenmenin beklenen faydasına göre esner.
5. Yeterli kanıt varsa build/test/launch karar kapısına geç; yoksa sınırlı deney veya onaylı bekleme.
6. Eski sonuçlar yeni kaynağa/olaya/tarihe göre yeniden değerlendirilebilir; gözlem ve tahmin karıştırılmaz.

## 9.7. Proaktif kaynak takibi

Webhooks/event subscription varsa ve uygunsa kullan; yoksa makul aralıklı izinli polling. Takvim, fiyat, yeni ihale, yeni müşteri yanıtı, kritik API değişikliği, finansal anomali, aktif proje hatası ve yeni güvenlik açığı gibi olaylarda kaynak kontrolü artırılabilir. Mac kapalıysa sadece bulut uyumlu kaynaklar yetkili worker'da izlenebilir. Sürekli ses/görüntü kaydı varsayılan olarak yoktur.
