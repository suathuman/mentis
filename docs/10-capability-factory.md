> MENTIS Şartnamesi v1.1 · Bölüm 10 · [Dizin](../README.md) · [Çalışma protokolü](../CLAUDE.md)

# 10. Learning & Capability Factory — bilgiden doğrulanmış beceriye

## 10.1. Görev ve ticari alan başına playbook

Yeni bir alana girildiğinde `domain_playbook` oluştur: alan tanımı, kullanıcı/hedef bağlantısı, güvenilir kaynaklar, araçlar, API erişimleri, terimler, sık problemler, bilinen çözüm yolları, izinler, maliyet profili, testler, başarısızlık geçmişi, versiyon, uzmanlık sınırları. MENTIS yeni alanlar öğrenebilir; geçmiş yöntemin yeni projeye uygun olduğu otomatik varsayılmaz.

## 10.2. Capability Contract

```yaml
schema_version: 1
capability_id: CAP-SHOPIFY-SYNC-EXAMPLE
version: 1
owner: MENTIS
functionality: "Sınırlı stok veri eşitleme prototipi"
input_schema_ref: contracts/tools/shopify_sync_input_v1.json
output_schema_ref: contracts/tools/shopify_sync_output_v1.json
required_permissions: [authorized_shopify_test_account]
sensitivity_limit: CONFIDENTIAL
execution_environment: isolated_test_worker
dependencies: [versioned_component_refs]
provenance: [source_docs, tested_code_commit]
license_terms: review_required
verification:
  tests: [contract, unit, integration, failure, security]
  independent_review: required_for_high_impact
operating_limits: [cost, rate, scope, reversibility]
known_failure_modes: []
rollback_version: previous_verified
status: CANDIDATE
```

Tek kaynak: `contracts/examples/capability.yaml` (zorunlu alanlar: `contracts/required_fields.yaml` → `capability`).

## 10.3. Capability yaşam döngüsü [KARAR]

`DISCOVERED → SOURCES_VALIDATED → DESIGN → SANDBOX → TESTED → VERIFIED → LIMITED_ENABLEMENT → MONITORED → REUSED_OR_IMPROVED`; gerektiğinde `QUARANTINED`, `ROLLED_BACK`, `REVOKED`. Risk düşük, geri alınabilir, tamamen dahili ve testten geçmişse otomatik etkinleştirme mümkündür. Yeni para, dış bağlantı, özel veri, izin veya kritik üretim değişikliği ön onay/kapsam gerektirir.

## 10.4. Build, Buy, Reuse [KARAR]

**Build-first** stratejik kontrol, özel entegrasyon, veri sahipliği ve uzun vadeli ekonomi için anlamlıysa tercih edilir. Ancak fonksiyon, hız, toplam sahip olma maliyeti, güvenilirlik, güvenlik, kilitlenme, bakım, lisans ve geri dönüş bakımından hazır araç açıkça daha iyiyse kullanılır. Çekirdek Goal/Guardian/Task/Evidence otoritesini bir SaaS'ın kontrolüne teslim etme. Kütüphane seçimini gerçek MENTIS testlerine bağla.

## 10.5. Cross-project reuse, gizlilik ve bağımlılık grafiği

Beceri ortak kütüphanede yalnızca kod, şema, yöntem, temiz şablon ve test verisi referansıyla paylaşılır. Başka müşteri veya CORE kaynağının ham gizli verisi, token'ı, sözleşmesi veya yetkili olmayacağı kayıtları aktarılamaz. Reuse öncesi lisans, amaç, güvenlik, veri sınıfı, kullanılabilir API sürümü, bağımlılıklar ve smoke/integration testleri yapılır. Bir güvenlik açığı tespit edilirse dependency graph bütün etkilenen projeleri, ajanları ve sürümleri gösterir.

## 10.6. Gerçek öğrenmenin ölçümü

Yeni yetenek ne kadar sıklıkla doğru görevi bitirdi; ilk kullanım maliyeti, tekrar kullanım sayısı, test regresyonu, kurulum/bakım yükü, gerçek müşteri/kullanıcı sonucu ve karşı olgusal alternatif yöntemle farkı izlenir. 'Belge okundu' ve 'yapabiliyorum' ayrıdır.
