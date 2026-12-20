> MENTIS Şartnamesi v1.1 · Bölüm 21 · [Dizin](../README.md) · [Çalışma protokolü](../CLAUDE.md)

# 21. Teknik mimari, yazılım yığını ve sürümlü repo stratejisi

## 21.1. Teknoloji seçim ilkesi [KARAR + ADAY]

**Own core / modular monolith + service seams.** İlk sürümde mikroservis sprawl yok. Kritik dış etkiler için ayrı güvenilir worker/process sınırları olabilir. Dil/ürün seçimi fantezi estetiğe değil güvenilirlik, Mac performansı, geliştirme hızı, toplam bakım ve maliyet verisine dayanır.

| Katman | Başlangıç teknik tercihi [ADAY] | Seçim testi |
|---|---|---|
| Desktop/macOS | **Tauri 2 + React + TypeScript** | 3D grafik, Mac izinleri, RAM/CPU, güvenlik, paketleme |
| 3D Universe | **Three.js / React Three Fiber** vb. | Gerçek graph, filtre/LOD, FPS, erişilebilirlik |
| Yerel güvenilir çekirdek | **Rust** | Guardian gateway, macOS köprü, düşük RAM, build/bakım |
| AI/araştırma/analitik | **Python** | Model ve kaynak adaptörleri, test veri setleri, bakım |
| Yerel SQL | **SQLite** | İşlem, yedek, WAL/snapshot, kaynak kullanımı |
| Çok worker cloud SQL | **PostgreSQL** | Tenant izolasyonu, transaction/outbox, backup |
| Durable workflow | Hafif Pulse + **Temporal** karşılaştırması | Crash, replay, long wait, maliyet, operasyon |
| Agent graph | **LangGraph** veya uygun alternatif | Plan/checkpoint, veri ayrımı, resume, kalite |
| Memory | **Graphiti, Mem0, Letta**, SQL/vektör/full-text | Accuracy, temporal, deletion, tenant, cost |
| Policy engine | **Cedar, OPA** veya güçlü basit yazılımsal PDP | Expressiveness, fail closed, latency, audit |
| API/MCP | Resmî API, OAuth, gerekli MCP adaptörleri | Sürüm/izin/scope, pinning, sandbox |
| Event | SQL Transactional Outbox/Inbox | Durability, dedupe, ordering, easy restore |
| Telemetry | **OpenTelemetry** + korunan event/audit ledger | Trace, secret redaction, overhead |
| Development | **Claude Code** + Git + otomatik CI/test | Reproducibility, risk gates, minimal permissions |
| Ses | Yerel wake-word ve konuşma tanıma motoru — aday listesi henüz yok | `O-19`: yanlış tetikleme, CPU/RAM, uyku davranışı |
| Companion | Kontrol düğümünden sunulan minimal web arayüzü (Aşama B) | Parolasız kimlik, R4 kısıtı, G43 |

Tauri capabilities bazı frontend erişimlerini azaltabilir ama kötü yazılmış Rust, fazla geniş scope ve tedarik zinciri zaafını tek başına önlemez. Python ajanına ham özel dosya ve bütün API anahtarlarını vermek Guardian uygulama noktasını anlamsızlaştırır.

## 21.2. Önerilen monorepo yapısı

```text
mentis/
  README.md
  CLAUDE.md                     # Kısa, bağlayıcı çalışma protokolü
  docs/                         # Bu şartname seti (bölüm başına dosya)
    adr/                        # Kararlar ve öneriler
    threat-model/
    runbooks/                   # stop, anahtar iptali, geri yükleme
    benchmarks/
  contracts/                    # TEK KAYNAK: şemalar, zorunlu alanlar, örnekler
    required_fields.yaml
    examples/
    schemas/                    # JSON Schema (başlangıç şemaları)
    fixtures/invalid/           # reddedilmesi gereken örnekler
    state_machines.yaml         # izinli durum geçişleri
    risk_rules.yaml             # risk türetme kural tablosu
    egress_matrix.yaml          # veri sınıfı × hedef matrisi
  tools/
    check_spec.py               # Set tutarlılık denetimi
  apps/
    desktop/                    # Tauri/React/Universe
    local-controller/           # macOS uygulama/izin köprüsü
    companion/                  # Mac dışı onay/stop (Aşama B)
    cli/                        # mentis stop vb.
  kernel/                       # Ortak çekirdek (v1.0'da core/ idi)
    goals/
    guardian/                   # PDP, risk türetme, budget governor, registry
    gateways/                   # action, model, fetch
    credential-broker/
    orchestrator/
    pulse/
    memory/
    evidence/
    discovery/
    cognition/
    simulator/
    model-router/
    capability-factory/         # tool manifest kaydı dahil
    evaluation/
    finance-ledger/             # gerçekleşen gider ve gelir; tüm alanlar kullanır
    notifications/
    observability/
  domains/
    core/                       # CORE alanı (v1.0'da core-workspace)
    ventures/
      market-intelligence/
      opportunity-engine/
      buyer-intelligence/
      distribution/
      offers-and-pricing/
      sales/
      delivery/
      customer-success/
      portfolio/
    evolution/
  integrations/
    providers/
    official-apis/
    browser/
    macos/
    mcp/
  workers/
    mac-local/
    authorized-cloud/
    sandboxed-experiments/
  infrastructure/
    local/ cloud/ migrations/ backup/
  tests/
    unit/ contract/ integration/ e2e/ recovery/
    security/ adversarial/ finance/ memory/ ux/
  research/
    candidate-repositories/
    experiments/
```

v1.1 değişiklikleri (ADR-041, ADR-042): `core/` klasörü CORE alanıyla karıştığı için `kernel/` oldu; Finance Ledger Guardian ve Evolution tarafından da kullanıldığı için `ventures/` altından ortak çekirdeğe taşındı; `docs/contracts` ile `contracts/` ikiliği kaldırıldı (şema yalnızca `contracts/`'ta); geçitler, credential broker, bildirimler, Companion ve CLI için yer açıldı; kaynak kaydı yalnızca `kernel/discovery` altındadır.

Bu *mantıksal* yapı ilk geliştiricinin çalışma başlangıcıdır; dosya ve servis ayrımları testle rafine edilir. Repo içinde sır, müşteri belgeleri, hassas ham hafıza ve `.env` gerçek değerleri tutulmaz. Dependabot/lockfile, SBOM, lisans taraması, Git branch/worktree, imzalı release gibi güvenlik seçenekleri değerlendirilir.

## 21.3. CI / Claude Code güvenilir geliştirme kuralları

- Her değişiklik gerekçe/issue/task, bağlı hedef ve kabul testiyle başlar.
- **Koddan önce** ilgili sözleşme ve modül sahibi incelenir; başka modülün kanonik kaydına doğrudan yazma yok.
- İzole Git branch/worktree; yapay zekâ geliştiricisine gereğinden fazla shell, finans, secret veya production yetkisi verilmez.
- Unit, schema/contract, typecheck, lint, build, integration, smoke, security, migration ve recovery testleri riskine göre çalıştırılır.
- Bağımsız değerlendirme/PR incelemesi; yeni bağımlılıkların lisans/SBOM/izin/ağ erişimi doğrulanır.
- Kritik değişiklikte backup/checkpoint, test sandbox, canary, rollback planı; prod permission change ayrı onay.
- Hatalı build, geçmeyen test veya belirsiz işlem `DONE` olarak raporlanmaz; `blocked/partial` ve somut hata çıktısı verilir.
- Her PR **CORE, VENTURES, Evolution ve Guardian'a yan etkisini** değerlendiren kısa compatibility checklist içerir.

## 21.4. Sözleşmeler tek kaynak olsun

Mümkün olan yerlerde JSON Schema/typed definitions ve yayınlanan test fixture'ları kullan; Python, Rust ve TypeScript araçlarının aynı `task_id/event_id/permission` nesnelerini farklı anlamda yorumlamasını engelle. `schemaVersion` değişikliği migration testleriyle gider. Workflow version/agent model/policy/source adapter sürümü ayrı izlenir.
