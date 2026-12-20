> MENTIS Şartnamesi v1.1 · Bölüm 4 · [Dizin](../README.md) · [Çalışma protokolü](../CLAUDE.md)

# 4. Goal Authority, başarı ölçümü ve Portfolio Allocator

## 4.1. Amaç sözleşmesi (Goal Contract) [KARAR + TASARIM]

Zorunlu alanlar `contracts/required_fields.yaml` dosyasındaki `goal` listesidir (tek kaynak). v1.0'da alan listesi ile örnek birbirini tutmuyordu; aşağıdaki örnek listeyle birebir uyumludur.

```yaml
schema_version: 1
goal_id: GOAL-VENTURES-PROFIT
version: 2
created_at: PENDING_FIRST_COMMIT_TIMESTAMP
owner: USER
domain: VENTURES
objective: "Kanıta dayalı, sürdürülebilir ve ölçeklenebilir faaliyet kârı oluştur"
protected: PENDING_USER_CONFIRMATION        # O-25
priority_class: PENDING_USER_CONFIRMATION   # O-25
desired_outcomes:
  metric: monthly_verified_operating_profit_chf
  targets:
    day_90: 2000
    day_180: 5000
  accounting_period: PENDING_USER_CONFIRMATION   # O-01
  day_zero: PENDING_OPERATIONAL_EVENT            # O-02
leading_indicators:
  - verified_paid_demand
  - qualified_opportunity_count
  - customer_conversion
  - contribution_profit
  - recurring_revenue
guardrail_metrics:
  - guardian_policy
  - user_protected_core_goals
  - cash_and_liability_reserves
  - customer_delivery_quality
  - legal_and_data_compliance
  - authorization_spend_caps
constraints:
  contracting_entity: HUMANVERSE_LTD             # ADR-033
  binding_commitments_require: entity_officer_authorization
  no_guaranteed_income_claims: true
time_horizons: [PAST, NOW, NEAR_FUTURE, LONG_TERM]
deadline:
  day_90: PENDING_DAY_ZERO
  day_180: PENDING_DAY_ZERO
resource_envelope:
  monthly_total_spend_chf:                        # ADR-032: her şey dahil toplam üst sınır
    min: 0
    max: 300
    scope: ALL_INCLUSIVE
  reinvestment_target_of_distributable_profit: 0.50
dependencies: []
evidence_policy: "Reconciled ledger and policy-compliant accounting"
stop_conditions:
  - guardian_global_stop
  - monthly_total_spend_cap_reached
  - reserve_below_obligations
review_policy:
  cadence: per_phase_and_at_day_90_and_day_180
  on_miss: diagnose_and_propose_revision_never_silently_lower
status: ACTIVE
```

Tek kaynak: `contracts/examples/goal.yaml` (zorunlu alanlar: `contracts/required_fields.yaml` → `goal`).

Sayılar kullanıcı kararlarını gösterir; `accounting_period` ve `day_zero` alanları henüz kesin son kullanıcı tanımı olmadığı için **`PENDING_…` değerleriyle işaretlenmiştir**; `protected` ve `priority_class` da kullanıcı onayı bekler (`O-25`). Gün 0 geliştirme zamanını gizlemek amacıyla sınırsız ertelenemez; planlama, geliştirme, teknik ilk sürüm ve ilk ticari operasyon ayrı zaman damgalarıdır.

**Goal değiştirme:** MENTIS hedefin gerçekleşmediğini teşhis edebilir, gerekçeli revizyon önerebilir; kullanıcının tanımladığı ana amaç/başarı eşiğini kullanıcı onayı olmadan düşüremez. Hedefin eski sürümü kaybolmaz; yetkili değişiklik versiyonlanır. Kullanıcının korunmuş hedef statüsünü Evolution kaldıramaz.

## 4.2. Activity → Output → Outcome ayrımı

- **Activity:** Yapılan çağrılar, açılan ajanlar, incelenen siteler, yazılan kodlar, hazırlanan mesajlar.
- **Output:** Kaynaklı rapor, çalışır prototip, doğrulanmış fırsat, kabul edilmiş ürün teslimi.
- **Outcome:** Kullanıcının kişisel hedefinde kanıtlı ilerleme, tahsil edilmiş ve muhasebeleştirilmiş ticari sonuç, gerçek hata azalması, tekrar eden müşteri talebi.

Başarı raporu Outcome esaslıdır; Output erken işaret, Activity maliyet/performans telemetry'sidir. Kaynak/bağımsız test/finansal mutabakat veya gerektiğinde kullanıcı kabulü, ajan öz-beyanından üstündür.

## 4.3. CORE / VENTURES / EVOLUTION ayrı başarı vektörleri

| Alan | Başlıca Outcome | Erken göstergeler | Sert sınırlar |
|---|---|---|---|
| CORE | Korunmuş hedefte ilerleme, doğru yardım, gerçek zaman kazanımı | Görev kabulü, doğru hafıza, kaliteli proaktif destek | Kullanıcı iradesi, gizlilik, gereksiz bildirim maliyeti |
| VENTURES | Doğrulanmış faaliyet kârı, tahsilat, sürdürülebilir MRR, müşteri değeri | Nitelikli talep, görüşme, teklif, kârlı pilot, CAC | Yetki, taahhüt kalitesi, nakit rezervleri, vergiler |
| EVOLUTION | Çapraz görevlerde kanıtlanmış kalite ve verim artışı | Champion/challenger testleri, regresyon geçişi | Ölçüt değiştirme yasağı, kritik güvenlik testleri |
| Shared | Erişilebilirlik, doğru bilgi, düşük gecikme/maliyet | Hata oranı, test kapsamı, kurtarma performansı | Gizlilik, veri bütünlüğü, maliyet bütçeleri |

**Tek global başarı puanı yoktur.** Kararlar çok ölçütlüdür; gereken durumda Pareto/dominance, risk ayarlı beklenen değer, alternatif kullanımlar ve gelecekteki opsiyon değeri birlikte incelenir. Kullanıcının kişisel hedefleri salt CHF'ye dönüştürülmez.

## 4.4. Öncelik ve bütçe hiyerarşisi

1. Yetki, güvenlik, yasallık, veri bütünlüğü **hard constraints**.
2. Korunmuş CORE hedefleri, kritik güvenlik, veri yedekleme, mevcut müşteri sözleşmeleri ve son tarihli taahhütler için **reserved/committed** kapasite.
3. Kalan **discretionary** kapasitede fırsat değeri, aciliyet, geç kalma maliyeti, iş bağımlılığı, kaynak maliyeti, risk ve öğrenme değeriyle dinamik seçim.
4. Sürekli ertelenen (starved) CORE/VENTURES/Evolution işleri tespit edilip nedenleri raporlanır; korunmuş öncelikler kullanıcı izni olmadan kaldırılmaz.

Çalışma kuralı (öncelik basamağı değildir): rutin işleri mümkün olduğunca otomatik yürüt; önemli onay ve kritik uyarıları kesintisiz ama gereksiz bildirim üretmeden işle.

Çalışma kapasitesi tek para bütçesinden ibaret değildir: model token'ı, API kredisi, bulut CPU/GPU/RAM, Mac kaynakları, disk, depolama, insan müdahalesi ve üçüncü taraf limitleri ayrı envanterdir. `limit - committed - reserved - spent` mantığı aynı gideri iki kez saymayacak rezerv muhasebesiyle uygulanır. Kullanıcı zamanı da bir maliyettir.

## 4.5. Dört zaman ufku [KARAR]

- **PAST:** Hatalar, kararlar, deneyler, geçmiş müşteri/kod/kişisel proje sonuçları.
- **NOW:** Aktif öncelikler, çalışan işler, acil olaylar, müşteri ve güvenlik durumu.
- **NEAR FUTURE:** Yakın son tarihler, tahsilat/yükümlülük, yenileme ve fırsat sinyalleri.
- **LONG TERM:** Kişisel gelecek, sürdürülebilir işlerin ölçeği, yeni pazarlar, sistem gelişim yatırımları.

Kararlar dört ufuktan gerektiği kadar yararlanır; küçük ve geri alınabilir işlerde aşırı araştırma yapılmaz. Sürekli düşünme/event-driven farkındalık, her saniye bütün büyük modellerin çalışması anlamına gelmez.
