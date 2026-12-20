> MENTIS Şartnamesi v1.1 · Bölüm 7 · [Dizin](../README.md) · [Çalışma protokolü](../CLAUDE.md)

# 7. Event, Data ve Evidence Contracts

## 7.1. Command ile Event ayrımı

**Command** bir istektir (`SendProposal`, `PauseTask`, `CreateInvoice`). **Event** doğrulanmış veya açıkça sınıflandırılmış gerçekleşmiş durumdur (`proposal.sent`, `task.paused`, `invoice.created`). Bir olayı duymak ilgili modüle sınırsız dış işlem yetkisi vermez.

Olay tipleri: `domain`, `system`, `security`, `learning`. Her olay için zorunlu alanlar `contracts/required_fields.yaml` → `event` listesidir (tek kaynak).

```yaml
schema_version: 1
event_id: EVT-EXAMPLE-001
type: payment.received
occurred_at: "2026-11-10T12:00:00Z"
recorded_at: "2026-11-10T12:00:00Z"
producer: finance_payment_adapter
subject_entity: {type: payment, id: PAY-EXAMPLE}
aggregate_version: 7
correlation_id: TRACE-EXAMPLE
causation_id: EVT-CAUSE-EXAMPLE
refs:
  domain: VENTURES
  tenant_id: TENANT-EXAMPLE
  project_id: VEN-EXAMPLE
  goal_id: GOAL-VENTURES-PROFIT
  task_id: TASK-EXAMPLE
  action_id: null
classification: CONFIDENTIAL
payload_ref: encrypted_finance_event_reference
source_provenance: {source: authorized_provider, provider_event_id: PROVIDER-EVT-EXAMPLE}
verification_status: VERIFIED
retention_policy: FINANCE_STATUTORY     # süre O-26'da belirlenir
```

Tek kaynak: `contracts/examples/event.yaml` (zorunlu alanlar: `contracts/required_fields.yaml` → `event`).

## 7.2. Transactional Outbox/Inbox

Görev veya finansal durum güncellemesi ile yayımlanacak olayın kaydı mümkün olan aynı **yerel veritabanı işlemi** içinde commit edilir. Outbox dispatcher başarılı yayımlayana dek dener; tüketici inbox event/aggregate anahtarıyla tekrar işlenmeyi engeller. Harici webhook için hem webhook olay kimliği hem gerçek ödeme/iş nesnesi kimliği dikkate alınır. Farklı veritabanları arasında dağıtılmış ACID varsayılmaz; uzlaştırma, eventual consistency, gerekli sıra ve versiyon kontrollü projeksiyon uygulanır.

## 7.3. Concurrency ve senkronizasyon

Kanonik varlıkta `version` / ETag / optimistic concurrency; eski sürüm üzerine kör yazma reddedilir. Dış sistem güncellemesi kaynak sistemiyle mutabakat gerektirir. Mac–cloud senkronizasyonunda çıkış kayıtları, verilmiş izinler, veri sınıfları, kaynak revizyonları ve çakışma durumu saklanır. Yetki iptali/hassas silme gibi olaylar **öncelikli kontrol** ve gerektiğinde fail-closed davranış gerektirir.

## 7.4. Evidence Contract

Zorunlu alanlar `contracts/required_fields.yaml` → `evidence` listesidir; örnek `contracts/examples/evidence.yaml`. `claim_type` değerleri: `OBSERVATION | SOURCE_CLAIM | USER_INSTRUCTION | INFERENCE | FORECAST | HYPOTHESIS | DECISION` (v1.1'de `USER_INSTRUCTION` eklendi; v1.0 metni bu türe atıf yapıyor ama listede yoktu). Beş haber aynı temel araştırmadan kaynaklanıyorsa beş bağımsız kanıt gibi sayılmaz. Kullanıcı talimatı ile geçmiş sohbetten çıkarılmış niyet ayrı kaydedilir.

## 7.5. Şema göçleri ve API versiyonları

Her sözleşme için schema version, JSON Schema/OpenAPI veya uygun tipli eşdeğer, geriye dönük uyumluluk ve migration planı gereklidir. Eski workflow'lar sürüm sabitler; yetkiler her işlem öncesinde güncel sürümden kontrol edilir. Kritik finansal/hafıza/izin şeması göçünde bağımsız backup/checkpoint ve rollback yapılır. Gerçekte geri alınamayan migration'lar için forward fix planı açıkça yazılır.
