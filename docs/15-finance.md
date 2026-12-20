> MENTIS Şartnamesi v1.1 · Bölüm 15 · [Dizin](../README.md) · [Çalışma protokolü](../CLAUDE.md)

# 15. Finance Ledger, işletme ve vergi kontrolü

## 15.1. Ana hedefin tanımı [KARAR]

**Aylık faaliyet kârı**, ilgili tüzel kişinin/işletme grubunun geçerli muhasebe politikasına göre net olarak tanınan faaliyet gelirinden satılan ürün/hizmetin maliyeti ve uygun faaliyet giderlerinin çıkarılmasıdır. Finansal rapor, gerektiğinde döviz kuru, dönem tahakkuku, komisyon, iade, şüpheli alacak, hizmet yükümlülükleri ve sermayeleştirme muhasebesini açıkça belirtir. Faaliyet kârı vergi öncesi bir metrik olabilir; vergi ve kullanılabilir nakit ayrıca ayrılır. Kişisel, henüz ödenmemiş emek zamanı için **ekonomik maliyet analizi** gösterilir; gerçekte olmayan maaş muhasebe gideri diye uydurulmaz.

**Kesinleştirilecek:** hedefin rolling 30-day mi takvim ayı mı resmî olduğunun kullanıcı onayı, farklı tüzel kişilerin konsolidasyonu, ortak MENTIS altyapı giderlerinin dağıtım yöntemi, vergi/muhasebe rejimi ve Gün 0 olayı.

## 15.2. Finansal olaylar

`quote.created`, `deal.contract_signed`, `invoice.issued`, `revenue.recognized`, `payment.authorized`, `payment.received`, `settlement.completed`, `provider_fee.charged`, `refund.issued`, `chargeback.opened`, `expense.accrued`, `expense.paid`, `subscription.renewed`, `subscription.cancelled`, `tax_liability.recorded`, `fx.revalued`, `cash.reserve_adjusted`, `profit.verified`. Tüm olaylar kaynak sistem kimliği ve proje/tüzel kişi bağlantısıyla kaydedilir; mükerrer webhook kârı şişirmez.

## 15.3. Finansal pano ölçümleri

| Ölçü | Hesap / açıklama |
|---|---|
| Pipeline value | Henüz kazanılmamış fırsat (gerçekleşen gelir değildir) |
| Contracted value | Bağlayıcı/uygun anlaşma tutarı (tahsilat değildir) |
| Invoiced | Faturalanan tutar (tahsilat değildir) |
| Recognized revenue | Döneme ve performans yükümlülüklerine göre tanınan net faaliyet geliri |
| Collected cash | Gerçek tahsilat ve banka/sağlayıcı mutabakatı |
| Contribution margin | Net ilgili gelir eksi değişken maliyetler, CAC dahil uygun tanım |
| Operating profit | Doğrudan ve faaliyet giderleri sonrası hedef metrik |
| Available cash | Nakit eksi rezerv, vergiler ve yakın taahhütler (muhasebe kârından ayrı) |
| MRR / ARR | Normalize abonelik geliri; tahsilat/tanınan gelirle aynı değil |
| CAC / payback | Müşteri edinme harcaması, geri ödeme süresi |
| Retention / churn | Yenileme, iptal, cohort, genişleme |
| Time to first customer | İlk gerçek ücretli müşteri zamanı |
| Forecast accuracy | Tahmin ve gerçekleşen gelir/kâr/satış farkı |
| Failed experiment cost | Deney harcaması, öğrenme değeri ve stop-loss |
| Concentration risk | Büyük müşteri/platform/sağlayıcı bağımlılığı |

## 15.4. Ledger güvenliği

Kaynak doğrulaması (banka/ödeme sağlayıcısı/fatura), idempotent işlem, reconciliation queue, audit trail ve mali dönem kapanışı. Ajan kendi finansal özetiyle kanonik kayıt değiştiremez. Yanlış gelir muhasebesi düzeltmesi versiyonlu olayla yapılır. Finansın gecikmesi/bağlantı kaybı halinde Mission Control son doğrulanmış bilgiyi **stale** işaretler; yeni büyük harcamalar doğrulanmamış nakit üzerinden izin alamaz.

## 15.5. Tüzel kişi ve coğrafi kapsam

Kullanıcının İsviçre'de yaşaması ve geçmişte UK şirketi/e-ticaret/Stripe/PayPal altyapısı kullanmış olması, her kanalda bugün otomatik olarak ticaret yapma yetkisi vermez. `LegalEntity`, `Jurisdiction`, `TaxRegistration`, `ContractingParty`, `Invoice`, `CustomerResidence`, `Currency`, `PaymentAccount`, `DataProcessingRole`, `ComplianceRequirement` ayrı varlıklardır. İsviçre, UK, AB, ABD ve Türkiye veya sonraki pazarların e-posta, kişisel veri, KDV/VAT, tüketici, sözleşme, kamu ihalesi, finans ve platform kuralları iş/ülke/şirket türüne göre uzman veya yetkili kaynakla doğrulanır.

**Örnek yasal sınır:** İsviçre'de toplu ticari e-postalar için kural olarak açık opt-in önemlidir; UK PECR kurumsal abone ve bireysel işletme ayrımı yapar, kişisel veri kuralları ayrıca geçerlidir; ABD ticari iletişim kuralları da ülkeden bağımsız varsayılmamalı. Sırf Apollo/Clay/Hunter'da e-posta bulunması mesaj izni değildir. Mevzuat kararlarını satış ajanı kendi çıkarımıyla üretime koyamaz.

**Sözleşme tarafı [KARAR ADR-033]:** İlk müşteri sözleşmesi ve faturası the operating company adına düzenlenir. Şirket statüsü, banka ve ödeme sağlayıcı hesaplarının güncel erişimi ve yetki devri `O-30`'da doğrulanır; şirketin İsviçre'den işletilmesinin vergi/muhasebe sonuçları uzmanla doğrulanır (`O-31`). Yetki kuralı §5.14'tedir.

**Doğrulama notu (v1.1):** İsviçre ve Birleşik Krallık özetleri 10 Kasım 2026'da düzenleyici kurumların (FDPIC, ICO) rehber sayfalarından doğrulandı; ABD kuralı doğrulanmadı. Ayrıntı: [kaynak doğrulama kaydı](kaynak-dogrulama.md). Rehber sayfaları yasa metni veya hukuki görüş değildir; hedef pazar seçilince (`O-21`) o ülkenin kuralı yeniden ve tam okunur.

## 15.6. Sermaye tahsisi, reserve ve stop-loss

Kaynak ayrımı: `cash on hand → obligated cash/taxes/refunds → liquidity reserve → committed delivery capacity → discretionary experiment/investment`. Her yatırım hipotezi için gerçek müşteri, ekonomik birim, downside, test maliyeti, portföy etkisi, risk ve yetki. Yeniden yatırım ~%50 hedefi **kullanılabilir dağıtılabilir kâr** üzerinde düşünülür; otomatik transfer yetkisi değildir. Yetersiz rezerv varsa daha az yatır, mevcut teslimatı koru. Hesap/servis sağlayıcı kilitlenme riski ve finansal forecast calibration izlenir.
