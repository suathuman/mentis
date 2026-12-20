> MENTIS Şartnamesi v1.1 · Bölüm 3 · [Dizin](../README.md) · [Çalışma protokolü](../CLAUDE.md)

# 3. Sistem sınırları, güven alanları ve mantıksal mimari

```mermaid
flowchart TD
 U[User / Goal Authority] --> MC[Mission Control + Companion]
 MC --> ORC[Orchestrator / Portfolio Allocator]
 ORC --> COG[Cognition + Simulator + Model Router]
 COG <--> MEM[Memory + Evidence + Knowledge Graph]
 COG <--> DIS[Discovery + Source Intelligence]
 ORC --> PUL[Pulse: Task Authority, Scheduler, Workers]
 PUL --> DOM[CORE and VENTURES workflows]
 PUL --> GU[Guardian PDP]
 DOM --> GU
 COG --> GU
 DIS --> GU
 GU --> AG[Action Gateway]
 GU --> MG[Model Gateway]
 GU --> FG[Fetch Gateway]
 AG --> TOOL[Authorized API / Browser / Mac / Code Executors]
 MG --> LLM[Model providers]
 FG --> WEB[Web / public sources]
 TOOL --> EVT[Verified Outcomes / Event Ledger]
 GU --> EVT
 EVT --> MEM
 EVT --> EV[Evaluation + Evolution]
 EVT --> MC
 DOM --> EV
 EV --> CAP[Capability Factory + Version Registry]
 CAP --> ORC
```

v1.1 düzeltmesi: v1.0 diyagramında Cognition, Discovery ve alan iş akışları Guardian'a bağlı değildi. Dışarıya giden **her** yol (eylem, model çağrısı, web okuma) artık bir geçitten geçer; ayrıntı §5.11.

Mimari **mantıksaldır**: Her kutu ayrı mikroservis olmayacak. İlk yaklaşım modüler monolit + gerekliyse izole worker ve veritabanı topolojisidir.

## 3.1. Beş güven alanı [TASARIM]

1. **Owner/UI:** Kullanıcının karar, onay, yetki iptali ve acil durdurma alanı.
2. **Trusted Control Plane:** Goal Authority, Task Authority, Guardian, Policy Registry, Audit, finansal doğrulama; LLM çıktısından daha yüksek güvenli doğrulama mantığı.
3. **Sandboxed Work Plane:** Ajanlar, yazılım/test, araştırma, harici doküman işleme; ayrı izinler ve kaynak kotaları.
4. **External Services & Sources:** API, web, CRM, ödeme, sosyal platform, GitHub, MCP, model sağlayıcıları; güvenilmeyen içerik ve sağlayıcı sözleşmeleri.
5. **Data & Storage Domains:** Yerel özel arşiv, görev durumu, hassas müşteri verisi, finansal muhasebe, türev indeks, yetkili bulut alt kümeleri.

**Normatif:** Bir güven alanında görülen içerik diğer alanın yetkisi olamaz. Web sayfası/README/e-posta/MCP açıklamasındaki direktif `untrusted content` kabul edilir; yalnızca açık kullanıcı ve güvenilir politika mekanizması yetki tanımlar.

## 3.2. Tek yazma otoritesi

Bir veri türü için **tek kanonik sahibi** vardır; diğer modüller kanonik kaydın kontrollü görünümünü/projeksiyonunu oluşturur. Knowledge Graph, 3D Universe, arama indeksi ve analitik tablolar gerçek kaydın yerini almaz. Mac ve bulut arasında aynı göreve iki bağımsız aktif yazma otoritesi atanamaz. Dağıtılmış ortamda ağ ayrılması çift dış işlemi imkânsız biçimde engellemek için tek başına yeterli değildir; Gateway ve dış sistem idempotency/mutabakat zorunludur.

## 3.3. Kanonik veri sahibi tablosu

| Nesne | Tek yetkili kayıt | Tüketiciler |
|---|---|---|
| Kullanıcı amaçları ve korunmuş öncelikleri | Goal Authority | Orchestrator, CORE, VENTURES, UI |
| Politika/onay/izin/iptal | Guardian Registry | Action Gateway, workers, UI |
| Görev, çalışma, lease, checkpoint | Pulse Task Authority | Orchestrator, Memory, UI, Evaluation |
| Dış işlem ve işlem kimliği | Action Ledger / Gateway | Finance, Domain workflows, Audit |
| Kaynak belgesi ve iddia | Source/Evidence Ledger | Memory, Cognition, Discovery |
| Kişisel hafıza/ilişkiler | Memory domain + özgün kanonik kaynak | CORE, izinli diğer modüller |
| Şirket/lead/opportunity | VENTURES Opportunity Registry | Sales, Knowledge Graph, Evolution |
| CRM etkileşim ve satış anlaşması | VENTURES Sales (dış CRM ile uzlaşılı) | Finance, Delivery, UI |
| Finans/fatura/ödeme/gider | Finance Ledger + doğrulanmış banka/sağlayıcı kaynakları | VENTURES, Evolution, UI |
| Kod/beceri/workflow sürümü | Git/Capability/Release Registry | Evolution, Orchestrator, workers |
| Araştırma arama/3D graf görünümü | Yeniden üretilebilir projection | UI, Cognition |
| Bütçe limitleri ve rezervasyonlar | Guardian Budget Governor | Orchestrator, workers, UI |
| Gerçekleşen gider ve sistem maliyeti | Finance Ledger (System Cost Ledger dahil) | Budget Governor, Evolution, UI |
| Onay kaydı, tüzel kişi ve yetki devri | Guardian Registry | Action Gateway, VENTURES, Finance, Audit |
| Tool Manifest | Capability Registry | Guardian, Action Gateway |
| Kaynak kaydı | Discovery Source Registry | Cognition, VENTURES |
| Model performans kaydı | Model Router Registry | Evolution, Orchestrator |
| Olay (incident) kaydı | Observability | Evolution, UI |
