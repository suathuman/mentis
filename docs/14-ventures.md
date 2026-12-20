> MENTIS Şartnamesi v1.1 · Bölüm 14 · [Dizin](../README.md) · [Çalışma protokolü](../CLAUDE.md)

# 14. VENTURES — gelir fırsatı bulmadan sürdürülebilir işletmeye

## 14.1. Misyon ve yetki sınırı [KARAR]

VENTURES kullanıcı adına, izinli deneyim ve iş verilerinden (geçmiş dropshipping, e-ticaret, the operating company (ADR-033; hesap ve yetki durumu `O-30`), Stripe/Shopify, proje kodu ve finansal sonuçlar) yararlanarak **düzenli faaliyet kârı ve daha büyük ölçekli girişim değeri oluşturabilecek** imkanları sürekli araştırır, doğrular, tasarlar, test eder ve onaylı kapsamda işler hâle getirir. İlk sermaye kısıtı nedeniyle düşük/0 sermayeli imkanlar güçlü başlangıç adaylarıdır; uzun vadede yalnızca hizmet veya dropshipping ile sınırlı değildir.

İş sonucu asla garanti değildir. Gerçek müşteri talebi, ödenen fiyat, tahsilat, teslimat maliyeti, toplam katkı/faaliyet kârı, müşteri devamlılığı ve likidite esas alınır. Hukuken veya platform kurallarına göre yasak işe girilmez; ticari taahhütler Guardian kapsamındadır.

## 14.2. Üç birbirini besleyen ticari döngü

1. **Cashflow Engine:** Mevcut alım talebi, hızlı teklif, uygulanabilir teknik/hizmet ürünleri, düşük sermaye, kısa ilk tahsilat süresi; tek seferlik veya yeniden satılabilir iş.
2. **Strategic Venture Growth:** Tekrarlayan problemden ürün, SaaS, API, dijital ürün, e-ticaret, pazar, ortaklık ve başka yüksek tavanlı iş modelleri keşif/deneyleri. İlk ay kâr yok diye erken reddetme; fakat aşırı iddia üzerine sermaye tüketme yok.
3. **Commercial Evolution:** Gerçek satış, kanal, fiyat, teslimat, müşteri tutma, support, ürün ekonomisi ve tahmin sonuçlarını optimize eden deneyler.

## 14.3. Fırsat keşif taksonomisi

`B2B technical service`, `productized service`, `managed subscription`, `micro-SaaS/SaaS`, `API/infrastructure`, `e-commerce`, `digital product`, `content/inbound`, `partnership/referral`, `software implementation/automation`, `authorized acquisition/investment due diligence`, `newly discovered business model`. Taksonomi değiştirilebilir; bağımsız araştırma yeni kategoriler ekleyebilir. Bazı kategoriler ilk aşamada yetki/sermaye veya hukuki erişim nedeniyle yalnızca araştırılır.

## 14.4. Demand Discovery, Buyer Intelligence ve Distribution ayrı modüller

- **Demand Discovery:** Açık bütçeli proje, RFP/ihale, ilan, organik arama talebi, müşteri şikâyeti, satın alma araştırması veya sözleşme yenilemesi gibi iş ihtiyacı.
- **Company & Buyer Intelligence:** Şirket kimliği, büyüklük, teknoloji, ödeme kapasitesi hakkında kanıt, doğru departman/karar verici.
- **Contact Enrichment:** Yalnızca güçlü fırsat ve açık izin varsa ihtiyaç duyulan minimum e-posta/telefon verisi. Apollo/Hunter/Clay/Cognism ve diğerleri değiştirilebilir sağlayıcılar.
- **Distribution Intelligence:** İzinli ve ekonomik müşteri kazanma: inbound site, SEO, resmî açık talep, ortaklık, referans, pazar yeri, izinli reklam, içerik, mevcut ilişkiler, izinli outbound ve yeni keşfedilen kanallar.

**Temel denklem:** `Şirket listesi ≠ satın alma niyeti ≠ ulaşılabilir karar verici ≠ hukuken iletişim yetkisi ≠ ödeyen müşteri`. Şirket düzeyinde G2 niyeti belirli kişinin siteyi ziyaret ettiğini kanıtlamaz. İşe alım sinyali, kesin dış hizmet alımı değildir. Ürün yorumları problemi gösterir ama ödeme isteği ayrıca doğrulanır.

## 14.5. Fırsat veri modeli

```yaml
schema_version: 1
id: OPP-EXAMPLE
venture_id: VENTURE-EXAMPLE
source_signals: [SIGNAL-EXAMPLE]
organization_ref: ORG-EXAMPLE
problem_hypothesis: "PENDING_RESEARCH"
demand_status: HYPOTHESIS
buying_intent_evidence: []
budget_evidence: []
urgency_evidence: []
decision_maker_evidence: []
competitive_context: []
delivery_capability_refs: []
estimates:
  potential_price_chf: null
  estimated_direct_cost_chf: null
  estimated_cac_chf: null
  estimated_days_to_first_payment: null
  uncertainty: HIGH
compliance_status: NOT_CHECKED
experimentation_status: DISCOVERY
last_verified_at: null
status: CANDIDATE
```

Tek kaynak: `contracts/examples/opportunity.yaml` (zorunlu alanlar: `contracts/required_fields.yaml` → `opportunity`).

Şirketler için `organization_id`, resmi sicil kimliği, alan adı, ülke, iştirak/holding/franchise ilişkisi ve veri sağlayıcılarının kendi ID'leri tutulur. İsim benzerliği tek başına eşleştirme değildir. Aynı fırsatın farklı kaynaklardan gelen sinyalleri tek Opportunity altında ayrı kanıtlar olarak saklanır; kapanmış/eskimiş ilan aktif sayılmaz.

## 14.6. Fırsat puanlama ve ekonomik karar sistemi

**Ön filtre (hard gates):** yasal/erişim/Guardian uygunluğu, tedarik edilebilir ürün, kritik teslimat riski, sermaye sınırı, ülke/şirket uygunluğu.

**Ayrı skor boyutları (0–100 ön skorları yalnızca kalibre edilebilir yardımcı göstergelerdir):**

| Boyut | Değerlendirilen gözlemler |
|---|---|
| Talep ve ödeme niyeti | Açık RFP, gerçek görüşme, geçmiş ödeme, imzalı pilot, güncellik |
| Bütçe ve ödeme kapasitesi | Açıklanmış bütçe, satın alma geçmişi, ödeme koşulu ve risk |
| Aciliyet | Kapanış tarihi, ticari kayıp, gerçek tetikleyici |
| Rekabet/farklılaşma | Rakip fiyatları, alternatife geçiş maliyeti, neden bizi seçecek? |
| Satışa/ilk tahsilata süre | Kanal, güven, sözleşme, karar zinciri |
| Katkı/faaliyet marjı | Fiyat, CAC, teslimat, API/bulut, destek, iadeler |
| Tekrar satılabilirlik | Şablon/kod, iş akışı standardizasyonu, altyapı bağımlılığı |
| MRR/yenileme | Gerçek tekrar ihtiyacı ve müşteri sonuçları |
| Pazar büyüklüğü/ölçek | Gerçek ulaşılabilir segment, coğrafya, dağıtım tavanı |
| Sermaye ve downside | Kayıp sınırı, nakit ihtiyacı, yükümlülük, rezerv |
| Kanıt kalitesi | Bağımsız kaynak, veri tarihi, gözlem sayısı, forecast error |
| Stratejik sinerji | Önceki beceriler, CORE projesi, ortak altyapı; erişim amacı şartıyla |

**Tek skorun hüküm vermesi yasak:** Her kriterin kanıtı ve belirsizliği görünürdür; risk ayarlı beklenen kâr, zaman, opsiyon değeri ve alternatif kaynak tahsisi ayrıca karşılaştırılır. Kısa vadeli nakit fırsatı ile uzun vadeli yüksek tavanlı ürünü aynı dar metrikle otomatik eleme yoktur. Puan ağırlıkları geçmiş gerçek müşteri ve ekonomik sonuçlarla kalibre edilir.

## 14.7. Commercial Experiment Lab

Her deney `experiment_id`, girişim/hipotez, hedef segment, teklif/prototip, kaynak/kanal, bütçe, süre, izin, ölçülen temel metrik, karşılaştırma, stop/go/pivot kriteri, toplanacak kanıt, zarar sınırı, gerçek sonuç ve dersler taşır. Test öncesi seçim kriteri sabitlenir. Yanlış örneklem/çok az veri koşulunda “kanıt yetersiz” sonucu mümkündür; sınırsız test de yoktur.

Örnek deneyler (fiyat ve başarı sayılarını gerçek kanıt olmadan sabitleme):
- İzinli açık satın alma ilanından teklif hazırlama ve kabul oranı.
- Ücretli mini-pilot: teslimat süresi, gerçek kapsam, tahsilat, katkı marjı.
- Hizmet paketinin 2. ve 3. müşteride teslimat süresini düşürüp düşürmediği.
- İki müşteri edinme kanalının nitelikli fırsat/CAC/verim karşılaştırması.
- Aynı müşteri probleminin yazılım ürünü veya abonelikle tekrarlı çözüm olup olmadığı.

Stop/go gate: `DISCOVER → QUALIFY → VALIDATE → BUILD → LAUNCH/OPERATE → SCALE | MAINTAIN | PIVOT | SUNSET`. **Scale için tek bir satış yeterli değil;** kanıtlı tekrarlanabilir talep, pozitif katkı, kontrollü kalite, müşteri tutma ve nakit durumu gerekebilir.

## 14.8. Teklif, fiyat ve satış

`Offer` nesnesi: kimin için, hangi problem, somut teslimat, kapsam dışı işler, teknik önkoşullar, test/kabul kriteri, teslim tarihi varsayımları, müşteri bağımlılıkları, fiyat/para birimi/ödeme planı, revizyon sınırı, garanti/SLA varsa, bakım/destek, veri işleme, iptal/iade, risk, ilgili tüzel kişi ve Guardian yetki kapsamı.

**Asla yapılabilecek olması doğrulanmamış işi kesin vaatle satma.** Capability Factory'den doğrulanmış beceri veya uygun risk düzeyinde izole prototip, bağımsız fizibilite ve gerçek kapasite planı gerekir. Henüz referans yoksa müşteri referansı uydurulmaz; doğrulanabilir demo, sınırlı pilot ve net kapsam sunulur.

`Sales Pipeline`: `NEW → QUALIFIED → DISCOVERY → OFFER_DRAFT → TECHNICAL_FEASIBILITY → APPROVED_TO_SEND → PROPOSAL_SENT → NEGOTIATION → WON/LOST → CONTRACTED → DELIVERY → INVOICED → COLLECTED/REFUNDED`, iptal ve yeniden açma için ayrı olaylar. Bir `DEAL WON` kaydı `CASH COLLECTED` değildir; CRM yanıtları doğrulanır.

Satış stratejisinde e-posta sayısını şişirmek yok. Karar vericinin ihtiyacı, açık değer önerisi, güvenilirlik ve izinli kanal önceliklidir. Yanıt/ret/suppression kayıtlarıyla gereksiz tekrar engellenir. Spam, platform kurallarını aşma, izinsiz scraping veya kimlik aldatması yoktur.

## 14.9. Deliverable Factory & Customer Success

`SCOPE_LOCK → DEVELOPMENT/SERVICE → AUTOMATED_TEST → INDEPENDENT_VERIFICATION → CUSTOMER_ACCEPTANCE → SUPPORT/MAINTENANCE → RENEWAL/UPSELL`. Teslimat planında müşteri erişimleri, sorumluluklar, hata sınıfları, veri geri alma, kapanış ve faturalama bağlantıları bulunur. Yeniden kullanılabilir kod müşteri özel verisinden ayrılır. Müşteri sonucu, destek biletleri, teslimat gecikmesi, iade/chargeback, churn, yenileme ve referans/çapraz satış fırsatları değerlendirilir. Sözleşmedeki SLA kontrolü VENTURES'ın yeniden yeni fırsat ararken mevcut müşteriyi ihmal etmesini engeller.

## 14.10. Ölçekleme, portföy ve girişim inşası

- Başarılı yöntem için belgelenmiş playbook, standart teklif, otomatik test, maliyet kontrolü, kapasite planı ve müşteri başarı kayıtları oluştur.
- Yüksek yeni talep oluştuğunda fiyat, nitelik, teknik teslimat, destek kapasitesi ve kanal maliyetini beraber değerlendir; kârlılık düşerse büyümeyi yavaşlat.
- Bir kaynaktan müşteri bulma, tek ödeme sağlayıcısı, tek model/API veya tek büyük müşteri bağımlılığı izlenir.
- Hizmet → productized service → managed subscription → SaaS/API veya yeni pazar yolu **olası**, zorunlu değil. Güçlü doğrudan SaaS fırsatı kendi kanıtıyla test edilebilir.
- Yeni girişim kapatılırsa kod, izinli tecrübe ve veri/ticari dersler tutulabilir; müşteri veri silme/taahhütler korunur.
- Karlı tek yöntem tüm kaynakları otomatik almaz; fırsat maliyeti, protected CORE, finansal rezerv, EVOLUTION yatırımı ve yeni uzun vadeli fırsatlar Portföy Allocator'a dahil edilir.

## 14.11. VENTURES döngüsünün 90/180 günlük yönetimi

- **Operasyonel ilk 1–14 gün (tasarım hedefi):** kaynak kayıtları, ilk uygun pazar/teklif hipotezleri, deney bütçesi, Guardian, izlenebilir fırsat verisi.
- **15–30:** gerçek alıcı talebi, görüşme/teklif, mümkünse ücretli ilk pilot, teslimat güvenilirliği.
- **31–60:** gerçek teslimat ve birim ekonomi, teklif/kanal karşılaştırması, tekrarlanan ihtiyaç.
- **61–90:** CHF 2.000/ay faaliyet kârı hedefiyle karşılaştırma; nerede eksik (lead, conversion, fiyat, margin, cash, delivery) teşhisi.
- **91–180:** CHF 5.000/ay faaliyet kârı hedefi, tekrar satılabilirlik, müşteri devamlılığı, uygun modelde daha yüksek büyüme.

Bunlar garantili takvim değil, ölçülebilir çalışma hipotezidir. Hedef tutmadıysa hedefi sessizce düşürme; neden, gerçekleşen rakam, forecast error ve yeni strateji kaydı üret. Büyük kazanç arayışı devam eder.
