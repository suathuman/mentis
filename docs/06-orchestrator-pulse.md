> MENTIS Şartnamesi v1.1 · Bölüm 6 · [Dizin](../README.md) · [Çalışma protokolü](../CLAUDE.md)

# 6. Orchestrator, dinamik ajanlar ve Pulse

## 6.1. Ayrı sorumluluklar [KARAR]

- **Orchestrator:** Hedef yorumlama, strateji, planlama, dependency DAG, ajan/araç/model seçimi, öncelik, paralellik, kaynak ve portföy tahsisi, sonuç birleştirme.
- **Pulse / Task Authority:** Kalıcı `task/run/attempt` kimlikleri, kuyruk, zamanlama, lease, heartbeat, checkpoint, retry, idempotency, olay kayıtları, duraklatma, kurtarma, tamamlanma durumu.
- **Evaluator:** Bağımsız kabul kriterleri ve gerçek çıktı kontrolü.
- **Guardian:** Dış işlemlerin izin ve güvenlik denetimi.
- **Memory:** Karar, deney, öğrenme ve kaynaklı bağlamın saklanması; görev yürütme otoritesinin yerine geçmez.

Görev ajan oturumundan bağımsızdır. Ajan kapansa görev aynı kimlikle başka uygun işçi tarafından devralınabilir. Her yeni ajan gerçekten değer üretiyorsa başlatılır; gereksiz çoğaltım yoktur.

## 6.2. Görev hiyerarşisi ve kimlikler

`MISSION → GOAL → PROJECT/VENTURE → WORKFLOW → TASK → OPERATION → ATTEMPT`. Ek kimlikler: `agent_id`, `worker_id`, `run_id`, `action_id`, `event_id`, `trace_id`, `tenant_id`, `workflow_version`, `policy_version`. Periyodik workflow tanımı tek olabilir ama her çalıştırmanın `run_id`si farklıdır; kurtarma yeni mantıksal iş gibi sayılmaz.

```yaml
schema_version: 1
task_id: TASK-EXAMPLE
parent_task_id: null
goal_id: GOAL-VENTURES-PROFIT
project_id: VEN-EXAMPLE
owner_domain: VENTURES
objective: "İzinli kaynaklardan açık ve gerçek satın alma talebi araştır"
inputs: {source_refs: [], snapshot_version: 1}
required_capabilities: [public_research, evidence_analysis]
requested_effects: [read_authorized_sources, write_internal_artifacts]   # istek; izni Guardian verir
external_communication: false
dependencies: {task_ids: [], mode: ALL_REQUIRED}
success_criteria:
  evaluator: opportunity_evidence_evaluator
  rule: "Her fırsat kaydı en az bir doğrulanmış kaynak kanıtına bağlı"
evidence_required: [opportunity_records, source_evidence, duplicate_report]
resource_policy_ref: VEN-RESEARCH
time_limit: bounded
retry_policy: SAFE_IDEMPOTENT_RESEARCH
checkpoint_required: true
authority_location: MAC          # ADR-035; yalnızca açık devirle değişir
state: CREATED
state_version: 1
```

Tek kaynak: `contracts/examples/task.yaml` (zorunlu alanlar: `contracts/required_fields.yaml` → `task`).

Yetkiler görev YAML'ında istenebilir, ancak izinleri Guardian kanonik kaydı verir. Alanın adı bu yüzden `requested_effects`'tir (v1.0'da `authorized_effects` idi ve yanıltıcıydı); ajanın bu alanı düzenlemesi erişim hakkını genişletmez.

## 6.3. Görev durum makinesi

Normal durumlar: `CREATED`, `PLANNED`, `READY`, `RUNNING`, `VERIFYING`, `COMPLETED`. İstisnalar: `BLOCKED_DEPENDENCY`, `WAITING_APPROVAL`, `WAITING_EXTERNAL`, `BLOCKED_ENVIRONMENT`, `PAUSED`, `RECOVERING`, `RECONCILING`, `PARTIAL`, `FAILED`, `CANCELLED`. İstenirse yeniden çalışma `REWORK` olarak veya yeni alt görevle temsil edilir, fakat sessiz yürütme geçişi olmamalıdır. İzinli geçişlerin tek kaynağı `contracts/state_machines.yaml`'dır; orada olmayan geçiş reddedilir.

`COMPLETED`, ajanın “bitti” demesiyle değil, önceden kayıtlı `evidence_required`/`success_criteria` ile olur. Kısmi sonuç ayrı korunur; tam başarı sayılmaz. İptal edilmiş çalışma sessizce tekrar başlatılamaz. Onay beklerken ilgili yan etki durur fakat bağımsız güvenli araştırma sürebilir.

## 6.4. Worker lease ve fencing

Her aktif görev tek owner + kısa süreli lease + monoton artan fencing token kullanır. Eski worker'ın geç yazmaları reddedilir. **Harici servisin kendisi fencing kontrolü yapmıyorsa eski worker'ın dış çağrısını tek başına önlemez**; bütün yüksek etkili dış çağrılar Guardian/Action Gateway üzerinden olur ve işlem tekilleştirilir. Ağ bölünmesi için chaos test zorunludur.

## 6.5. Paralellik, bağımlılık ve anlaşmazlık

- Bağımsız alt görevler paralel; seri bağımlılıklar sıra ile; pipeline mümkünse doğrulanmış çıktılarla başlar.
- İzole Git worktree/branch ve sandbox; paylaşılan veri için optimistic concurrency, transaction/kilit, dış işlem için tek action owner.
- Aynı soruna farklı model/ajan çağrısı ancak belirsizlik ve risk nedeniyle **kanıt değeri** yaratıyorsa yapılır.
- Anlaşmazlıkta kaynak kalitesi, bağımsızlık, zaman, varsayımlar, belirsizlik ve test sonuçları kullanılır; retorik veya basit oy çoğunluğu yoktur.
- Worker sayısı CPU/RAM/model kota/bütçe/koordinasyon maliyetiyle esnek yönetilir; 'en fazla ajan' hedef değildir.

## 6.6. Zamanlama, uyarlanabilir araştırma ve durdurma

Tetikleyiciler: kullanıcı komutu, zaman planı, doğrulanmış yeni dış olay, değişen hedef, müşteri yanıtı, maliyet/risk anomalisi. Event-driven mümkünse tercih edilir, izinli polling ölçülü ve adaptiftir. Sonsuz döngüler için max attempts, total runtime, token/kredi, recursion/delegation depth, project budget ve research stop criteria zorunludur. Kısa süreli transient hatalar backoff + jitter ile; izin, güvenlik veya sonucu belirsiz ödeme kör retry edilmez.

## 6.7. Mac kapalı/uykuda

*Aşama notu (§19.7): Aşama A'da (Faz 1–3) bulut worker yoktur; Mac kapalıyken tüm işler checkpoint'te bekler. Aşağıdaki devir davranışı Aşama B'de (Faz 4+) geçerlidir. Bu, hibrit çalışma kararlarını (ADR-004, ADR-010) iptal etmez; gerçekleşmelerini Faz 4'e sıralar.*

Yerel-only işler checkpoint'lenir ve bekler. Bulut uyumlu, verisi ve yetkisi verilmiş işler başka worker'a **kontrollü devir** ile sürer. Mac uygulama/yerel özel arşive erişim Mac kapalıyken mümkün varsayılmaz. Kritik Task Authority göreve özel konumda kalıcıdır; tek fiziksel merkez şart değildir ama tek yazma otoritesi şarttır. Her görevin `authority_location` alanı (`MAC | CLOUD`) bunu açıkça kaydeder; kural ve aşamalar §19.7'dedir (ADR-035).
