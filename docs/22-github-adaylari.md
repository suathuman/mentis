> MENTIS Şartnamesi v1.1 · Bölüm 22 · [Dizin](../README.md) · [Çalışma protokolü](../CLAUDE.md)

# 22. GitHub ve açık kaynak araştırma dosyası

**Önemli: Depoları araştırma listesine eklemek, tüm kodlarını otomatik olarak projeye almak anlamına gelmiyor. Her biri ayrı ayrı incelenecek; bir bileşen ancak testleri, güvenlik gereksinimleri ve entegrasyon maliyeti kabul edilebilir olduğunda seçilecek.**

Bu cümle kullanıcı tarafından nihai MD'de aynen istenmiştir ve normatif ilkedir.

| Kaynak depo / aday | İncelenecek özellik | Sınır / test |
|---|---|---|
| [Hope Agent](https://github.com/shiwenwen/hope-agent) | Goal/Workflow/Loop/Task, kalıcı iş, idempotency, onay/recovery, Tauri/Rust/React yaklaşımı | Gerçek Mac/cloud, dış yan etki, test kapsamı, lisans ve bakım · *10.11.2026 kontrolü:* depo mevcut; Rust + Tauri 2 + React, MIT. README'de idempotency'den söz edilmiyor; bu özellik kod incelemesiyle doğrulanmalı. |
| [AGNT](https://github.com/agnt-gg/agnt) | Ajan orkestrasyonu, araçlar, görsel workflow, görevler (Electron/Vue dahil olası bileşenler) | MENTIS'in ikinci Task Authority'si veya Guardian bypass'ı olmaması · *10.11.2026 kontrolü:* depo mevcut; Electron + Vue 3 + SQLite. Lisans "Custom License" olarak görünüyor; LICENSE.md okunmadan aday sayılmaz. |
| [Neon Pilot](https://github.com/patleeman/neon-pilot) | Yerel masaüstü ajanı, uzun işler, çalışma alanı ve eklenti | Gizli veri erişimi, UI entegrasyon maliyeti, görev dayanıklılığı · *10.11.2026 kontrolü:* **doğrulanamadı** (GitHub hız sınırı, dört deneme); `O-38`. |
| [Letta Code](https://github.com/letta-ai/letta-code) | Persistent agent memory, skills, hooks, subagent | Memory otoritesi ve izin sınırları · *10.11.2026 kontrolü:* depo mevcut; Apache-2.0; memory, skills, hooks ve subagent özellikleri README'de var. |
| [Kocoro](https://github.com/Kocoro-lab/Kocoro) | macOS/desktop kontrolü ve çalışma akışı | Accessibility güvenliği, sürüm uyumu, ekran doğrulaması · *10.11.2026 kontrolü:* depo mevcut; ağırlıklı Go, MIT; macOS computer-use/accessibility araçları var. Yığın farklı olduğu için kod değil fikir kaynağı. |
| [Graphiti](https://github.com/getzep/graphiti) | Zamansal knowledge graph ve tarihsel ilişkiler | Örnek MCP/REST sunucusunu production sanma; auth/tenant/prompt injection · *10.11.2026 kontrolü:* ana README'de üretim uyarısı bulunamadı (örnek sunucuları üretim için güvenli varsaymama kuralı MENTIS'in kendi ilkesidir); aynı sayfa Kuzu desteğinin kullanımdan kaldırılacağını belirtiyor. |
| [Mem0](https://github.com/mem0ai/mem0) | Kullanıcı/ajan/oturum memory extraction/retrieval | Açık kaynak vs managed ürün ayrımı; deletion ve kalite testi |
| [LangGraph](https://github.com/langchain-ai/langgraph) | Agent graph, checkpoint, interrupt/human-in-loop | Pulse yerini otomatik almamalı; kalıcı store ve replay testleri |
| [Temporal](https://github.com/temporalio/temporal) | Durable workflow, activities, timers, versioning, worker recovery | İlk sürüm için servis maliyeti ve işletme karmaşıklığı |
| [n8n](https://github.com/n8n-io/n8n) | Mevcut geniş otomasyon connector/workflow ekosistemi | Ticari lisans, müşteri ürünü olarak sunma sınırları, ikinci yetki otoritesi olmaması · *10.11.2026 kontrolü:* lisans adı Sustainable Use License; müşteriye sunum koşulları lisans metninden okunmalı. |
| Diğer keşfedilen projeler | Yeni model, arama, OCR, voice, graph, security, billing, CRM, computer use vb. | Aynı genel değerlendirme ve güvenlik kapısı |

**Repo Evaluation Matrix:** `repo_url, commit/version, last_security_review, effective_license, data-handling, capabilities, architecture_fit, Mac performance, RAM/disk footprint, local/cloud requirements, authentication, security, test coverage, dependencies, maintenance, TCO, migration cost, rollback, no-bypass proof, candidate_module, status`. İndirme veya çalıştırma bile risk değerlendirmesinden geçer. Kaynak kodun bilinmeyen komutlarını doğrudan üretim Mac'inde tam izinle çalıştırma yok. Lisans özellikle SaaS/hosted ticari kullanımda yeniden değerlendirilir. n8n ve benzeri araçların dahili kullanım/lisans ile müşteriye sunulan platform lisansı aynı varsayılmaz.

Mem0, LangGraph ve Temporal için yalnızca dokümantasyon sayfaları açıldı, depo sayfaları ayrıca kontrol edilmedi. Hiçbir depo için lisans metni ve son commit tarihi doğrulanmadı (`O-24`). Döküm: [kaynak doğrulama kaydı](kaynak-dogrulama.md).
