> MENTIS Şartnamesi v1.1 · Bölüm 27 · [Dizin](../README.md) · [Çalışma protokolü](../CLAUDE.md)

# 27. Güncel resmî kaynaklar ve araştırma referansları

**Kaynakların rolü:** Bu liste 3 Kasım 2026'da doğrulama için kullanılan resmî dokümantasyon bağlantıları ile daha önce konuşulan araştırma kaynaklarının bir bölümüdür. Gerçek entegrasyon öncesinde en güncel sürüm, fiyat, lisans, veri işleme koşulları, bölgesel mevzuat ve API kotaları **yeniden** kontrol edilmelidir. Kaynak listesi tüm gelecekteki kaynakları sınırlamaz.

**v1.1 notu (10 Kasım 2026):** Bağlantıların çoğu yeniden açılıp okundu; hangisinin doğrulandığı, hangisinin okunamadığı [kaynak doğrulama kaydındadır](kaynak-dogrulama.md).

## 27.1. Teknik ve güvenlik kaynakları

- [Tauri v2 — Capabilities ve erişim sınırları](https://tauri.app/security/capabilities/) — pencere/WebView izinleri; güvenlik sınırının neleri kapsamadığını da belirtir.
- [SQLite — Write-Ahead Logging](https://sqlite.org/wal.html) — WAL ile farklı hostlarda paylaşılan ağ veritabanının sınırı.
- [LangGraph — checkpoint referansı](https://reference.langchain.com/python/langgraph/checkpoints/) — kısa süreli task checkpoint ve uzun süreli store ayrımı. (v1.0'daki adres yalnızca yönlendirme sayfasına dönüşmüştü; ikinci bağlantı JS dokümanıydı ve çıkarıldı.)
- [Temporal — Documentation](https://docs.temporal.io/) — kalıcı workflow, activity, recovery, idempotency ve versioning aday çalışması.
- [Graphiti — README](https://github.com/getzep/graphiti/blob/main/README.md) — desteklenen graf veritabanları, MCP ve REST sunucusu. (v1.0 burada bir "üretim uyarısı"na atıf yapıyordu; ana README'de böyle bir uyarı bulunamadı. Örnek sunucuları üretim için güvenli varsaymama kuralı geçerliliğini korur, ama MENTIS'in kendi ilkesidir.)
- [Mem0 — SDK ve platform](https://docs.mem0.ai/) — açık kaynak ve managed özellikleri/sürümleri ayrı test edilmelidir.
- [MCP Specification](https://modelcontextprotocol.io/specification) — araç protokolü ve yetkilendirme, sürümlere göre yeniden doğrulama.
- [OWASP Agentic AI risk araştırmaları](https://genai.owasp.org/) ve [Prompt Injection açıklaması](https://genai.owasp.org/glossary/prompt-injection/) — güvenilmeyen içerik, aşırı yetki, veri sızıntısı.
- [OWASP Secure Coding with AI](https://cheatsheetseries.owasp.org/cheatsheets/Secure_Coding_with_AI_Cheat_Sheet.html) — AI kod ajanlarının terminal ve üretim izin riskleri.
- [OpenTelemetry — Specification](https://opentelemetry.io/docs/specs/) — izleme standardı; GenAI semantik tanımları sürüm açısından kontrol edilir.
- [PostgreSQL Row Security](https://www.postgresql.org/docs/current/ddl-rowsecurity.html) — RLS/rol davranışı ve sınırları.
- [Cedar](https://www.cedarpolicy.com/) ve [OPA](https://www.openpolicyagent.org/) — karşılaştırılacak politika motorları.
- [Google SRE — Error Budgets](https://sre.google/workbook/error-budget-policy/) — güvenilirlik bozulunca yenilik/geliştirme hızını dengeleme örneği.
- [NIST AI Risk Management Framework](https://www.nist.gov/itl/ai-risk-management-framework) — govern/map/measure/manage riski ve sorumluluk çerçevesi.

## 27.2. Ticari veri ve müşteri araştırması

- [TED Search API](https://docs.ted.europa.eu/api/latest/search.html) — yayımlanmış AB kamu ihale veri araması.
- [UK Contracts Finder API](https://www.contractsfinder.service.gov.uk/apidocumentation) — yayımlanmış ihale arama/veri API'leri ve ayrı yayımlama izinleri.
- [SIMAP](https://www.simap.ch/en) — İsviçre kamu ihaleleri ve arama.
- [Zefix](https://www.zefix.admin.ch/) ve [Companies House](https://developer.company-information.service.gov.uk/) — resmî şirket kimlik verileri.
- [Apollo People Search](https://docs.apollo.io/reference/people-api-search) — arama; doğrudan iletişim bilgisi değildir.
- [Apollo People Enrichment](https://docs.apollo.io/reference/people-enrichment) — eşleşme, veri, kredi ve API izinleri.
- [Google Ads Keyword Planning](https://developers.google.com/google-ads/api/docs/keyword-planning/overview) — ilgili erişim ile arama talebi.
- [Shopify Partner Directory](https://www.shopify.com/partners/directory) — rakip hizmet/konumlandırma.
- [Hunter](https://hunter.io/), [Clay](https://www.clay.com/), [G2](https://sell.g2.com/buyer-intent), [Cognism](https://www.cognism.com/) — araştırma adayları; plan/API ve uygunluk test edilmeli.
- [Swiss FDPIC — Advertising & Marketing](https://www.edoeb.admin.ch/en/advertising-marketing) — İsviçre reklam e-postası kuralları.
- [UK ICO — Marketing & data protection](https://ico.org.uk/for-organisations/advice-for-small-organisations/direct-marketing-and-data-protection/marketing-and-data-protection-in-detail/) — UK B2B ve bireysel işletme ayrımı.
- [Stripe — API Documentation](https://docs.stripe.com/api) — ödeme/idempotency/webhook durumu; plan ve hesap erişimi doğrulanmalı.

## 27.3. Ek referanslar

- UI tasarım dili referansı: [Sum Equities](https://sumequities.com/).
- Domain eğitim/iş modeli kaynakları: [TrustMRR](https://trustmrr.com/), erişilebilir YouTube eğitimi, yazılım toplulukları, kod ve kullanıcı yorumları. Gerçek ticari sonuç ile eğitim içeriği ayrılmalıdır.
- Repo shortlist için tek tek bağlantılar **§22**'de bulunur; kullanıcı yeni kaynak adları eklemeye devam edebilir. Bu liste araştırma tavanı değildir.
