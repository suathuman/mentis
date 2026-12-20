> MENTIS Şartnamesi v1.1 · Bölüm 20 · [Dizin](../README.md) · [Çalışma protokolü](../CLAUDE.md)

# 20. Observability, monitoring, notifications ve sistem sağlığı

## 20.1. Katmanlı izleme [KARAR]

Kritik/hassas/yüksek maliyetli işler ayrıntılı izler; rutin işler özet; anomali veya hata olunca ayrıntı artır. **Token, şifre, hesap anahtarı, özel belge ve müşteri payload'u ham loga yazılmaz.** Olaylar trace/correlation/task/agent/project/action_id ile bağlanır, erişim izinli ve saklama sınıflıdır.

## 20.2. Temel telemetry

| Alan | İzlenecek |
|---|---|
| Pulse | State, queue age, dependency wait, lease expiry, heartbeat, checkpoint, recoveries |
| Orchestrator | Agent count, duplicate work, scheduling fairness, priority/starvation |
| Guardian | Policy allow/deny, false allow/false deny, approval latency, stop and revocation |
| Tools | Endpoint availability, rate limit, retries, latency, spent credits |
| Memory | Retrieval correctness, stale claims, contradiction, sync/index health, privacy |
| CORE | Protected project progress, acceptance, proactivity utility, distraction |
| VENTURES | Qualified demand, proposal pipeline, signed/paid sales, refunds, operating profit |
| Evolution | Champion/challenger experiments, drift, regressions, rollbacks |
| Finance | Ledger mismatch, tax reserve, outstanding receivables, unexplained costs |
| Runtime | Mac/SSD/bulut connectivity, CPU/RAM, worker status, disk, backup |
| User experience | Notification volume, time to understand risk, action/stop responsiveness |

## 20.3. Olay yönetimi

İşlem/hata sınıfları: geçici ağ, rate limit, permission invalid, credential revoked, wrong input, model failure, budget spike, uncertain external action, data sync conflict, security attack, corrupted index, loss of backup, customer SLA incident. Her sınıf için retry/pausing/escalation/compensation yolu bulunur; tüm hataları otomatik tekrar etme yok.

`Incident Record`: zaman, kaynak, etki, etkilenen tenant ve görevler, gerçekte ne oldu, nasıl algılandı, gerçek zarar, hangi kontrol işe yaradı, düzeltme ve test sonucu, yapılacak follow-up, Evolution bağlantısı. Kritik uyarı hemen, rutin işler periyodik digest; kullanıcı müdahalesi gerektirmeyen operasyonel gürültü azaltılır.

## 20.4. Kill switch semantiği

`Task Stop`, `Agent Stop`, `Project/Venture Stop`, `Tool/Provider Quarantine`, `Global Stop`. Stop yeni güvenilir action başlatmayı engeller, uygun worker'ı durdurur, kuyruk durumunu korur, geçerli izin/secret kullanımını kısıtlar; dış dünyadaki işlem çoktan gerçekleşmiş olabilir. Sonrası zorunlu reconciliation ve audit. UI çalışmasa bile temel stop erişimi bulunmalı.
