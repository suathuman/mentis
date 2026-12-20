> MENTIS Şartnamesi v1.1 · Bölüm 16 · [Dizin](../README.md) · [Çalışma protokolü](../CLAUDE.md)

# 16. EVOLUTION — sürekli, ölçülebilir ve güvenli öz-gelişim

## 16.1. Ana hedef [KARAR]

MENTIS, model/ajan/süreç/kod/hafıza/araştırma/iş modeli düzeyinde **nesnel, tekrar üretilebilir ve gerçek dünyada doğrulanabilen** performans iyileştirmesi yapmalıdır. Sürekli iyileşme asla sınırsız kendini yeniden yazma, güvenlik politikasını gevşetme, pahalı deneyleri otomatik artırma veya kendi sınavını kolaylaştırma yetkisi değildir.

Değerlendirme vektörü: `quality`, `accuracy`, `speed`, `cost`, `safety`, `reliability`, `user outcome`, `commercial outcome`, `resource efficiency`, `forecast calibration`; gerektiğinde adillik, açıklanabilirlik, bakım maliyeti.

## 16.2. Evolution Loop

`Observe → Detect Failure/Opportunity → Propose Hypothesis → Select Bounded Experiment → Isolated Build/Test → Historical Replay / Held-Out Evaluation → Independent Security & Regression Review → Canary → Real Outcome Monitoring → Adopt / Pause / Rollback → Update Lessons & Capability Registry`.

- Bir deney tek başına faydayı garanti etmez; sonuç `improvement`, `neutral`, `regression` veya `inconclusive` olabilir.
- Korunan değerlendirme veri setleri, önceden kayıtlı metrikler ve bağımsız test yürütücüsü kritik.
- Yeni sürüm yalnızca test skorunu değil müşteri/kullanıcı gerçek sonucunu ve sonradan görülen hataları iyileştirmeli.
- Yüksek riskli mimari/güvenlik/izin/mali/yasal işlev değişiklikleri kullanıcı onayı veya katı ayrı review ister.
- Yeni model veya araç önemli sistem güvenliği testlerini tekrar tetikler.

## 16.3. Champion–Challenger ve release policy

Mevcut `champion`, aday `challenger`. Test türleri: offline replay, held-out, synthetic edge cases, adversarial, shadow test (yetkisiz dış eylem yok), düşük riskli canary, gerçek sonucu izleme. Gradual rollout tek görev grubunda başlar; sınırlar geçilmiyorsa yayılım olmaz, sorun varsa rollback. Aktif müşteri görevleri workflow/policy/model versiyonunu sabitler; geçiş migration kontrolünden geçer. Eski yetkilerin korunması anlamına gelmez.

## 16.4. Evolution'ın korunan sınırları

Yapamaz: Guardian'ı kapatma, yetki yükseltme, müşteri/kişisel veriyi uygun olmayan amaçla kullanma, hedefi/başarı metriğini kendiliğinden düşürme, audit silme, kritik güvenlik testini atlama, rezerv/bütçe aşma, gerçekte olmayan başarı raporlama. Yapabilir: model routing'i, değerlendirme yöntemini (korunan kriteri değiştirmeden), araştırma akışını, kod/test altyapısını, opportunity scoring'i, uygun otomasyonları, tekrar kullanılabilir becerileri kontrollü iyileştirme.

## 16.5. Evolution'ın kendi üretkenliği

`experiments_per_verified_improvement`, `cost_per_improvement`, `rollback_rate`, `time_to_detect_regression`, `cross_domain_transfer_success`, `measured_net_benefit`, `no_change_decision_quality`, `security_violations`. Çok sayıda değişiklik yapan sistem otomatik olarak gelişmiş sayılmaz.
