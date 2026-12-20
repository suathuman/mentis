> MENTIS Şartnamesi v1.1 · [Kaynaklar](27-kaynaklar.md) · [Açık kararlar](25-acik-kararlar.md) · [Dizin](../README.md)

# Kaynak doğrulama kaydı — 10 Kasım 2026

v1.1 gözden geçirmesinde hangi dış kaynağın gerçekten açılıp okunduğunu ve setteki ilgili ifadenin kaynakla uyuşup uyuşmadığını gösterir. "Doğrulandı" yalnızca şunu söyler: sayfa bu tarihte açıldı ve aşağıdaki ifade sayfada bulundu. Fiyat, kota ve koşullar değişebilir; entegrasyondan önce yeniden okunmalıdır.

## Hukuki özetler (§15.5)

| İfade | Kaynak | Sonuç |
|---|---|---|
| İsviçre'de toplu reklam e-postası için önceden açık rıza (opt-in) gerekir | [FDPIC — Advertising and marketing](https://www.edoeb.admin.ch/en/advertising-marketing) | **Doğrulandı.** Sayfa, toplu reklam gönderiminde alıcının önceden açık rızasını ve her mesajda ücretsiz vazgeçme imkânını şart koşuyor; dayanak olarak haksız rekabet yasasını (UCA) gösteriyor. Sayfa ayrıca mevcut müşteriler için bir istisnadan söz ediyor. Madde numarası bu sette **kullanılmadı**; yasa metninin kendisi okunmadı. |
| UK PECR kurumsal abone ile şahıs işletmesi/ortaklık ayrımı yapar | [ICO — Business-to-business marketing](https://ico.org.uk/for-organisations/direct-marketing-and-privacy-and-electronic-communications/business-to-business-marketing/) | **Doğrulandı.** ICO'ya göre e-posta pazarlama kuralı kurumsal abonelere (şirketler, LLP'ler) uygulanmaz; şahıs işletmeleri ve bazı ortaklıklar bireysel abone sayılır ve rıza ya da "soft opt-in" gerekir. Kurumsal abonelere de gönderen kimliği ve geçerli bir vazgeçme adresi verilmelidir. Alıcının türü belirsizse bireysel abone gibi davranılması önerilir. |
| Kişisel veri varsa UK GDPR ayrıca geçerlidir | [ICO — Marketing and data protection in detail](https://ico.org.uk/for-organisations/advice-for-small-organisations/direct-marketing-and-data-protection/marketing-and-data-protection-in-detail/) | **Doğrulandı.** İş kişisinin adı gibi kişisel veri kullanılıyorsa veri koruma kuralları B2B pazarlamada da geçerlidir. |
| ABD ticari iletişim kuralları | — | **Doğrulanmadı.** Sette yalnızca "ülkeden bağımsız varsayılmamalı" deniyor; resmî kaynak okunmadı. |

Bunlar düzenleyici kurumların rehber sayfalarıdır, yasa metni değildir ve hukuki görüş yerine geçmez. İlk hedef pazar seçildiğinde (`O-21`) o ülkenin kuralı yeniden ve tam olarak okunmalıdır.

## Talep ve veri kaynakları (§9.5)

| Kaynak | Setteki ifade | Sonuç |
|---|---|---|
| [TED Search API](https://docs.ted.europa.eu/api/latest/search.html) | Yayımlanmış AB ihale ilanları, anonim arama | **Doğrulandı.** Doküman arama API'sinin kimlik doğrulama gerektirmediğini söylüyor. Hız sınırı ve yeniden kullanım koşulu bu sayfada yazmıyor. |
| [Contracts Finder API](https://www.contractsfinder.service.gov.uk/apidocumentation) | Açık arama; yayın uçları yetkili | **Kısmen.** Sayfa açılıyor ve API'leri listeliyor; yalnızca "bazı bölümler kimlik doğrulama ister" diyor, uç nokta bazında açık/kapalı ayrımını yazmıyor. |
| [Companies House API](https://developer.company-information.service.gov.uk/) | Şirket doğrulaması; anahtar ve hız sınırı | **Kısmen.** Sayfa açılıyor ve API'yi tanımlıyor; anahtar ve hız sınırı ayrıntısı alt sayfalarda, okunmadı. |
| [Apollo People Search](https://docs.apollo.io/reference/people-api-search) | Arama e-posta/telefon döndürmez | **Doğrulandı.** Sayfa bunu açıkça yazıyor ve zenginleştirme uçlarına yönlendiriyor. |
| [Apollo People Enrichment](https://docs.apollo.io/reference/people-enrichment) | Zenginleştirme kredi tüketir | **Doğrulandı.** |
| [Google Ads keyword planning](https://developers.google.com/google-ads/api/docs/keyword-planning/overview) | Arama talebi fikri; hesap/kota | **Kısmen.** Sayfa açılıyor; erişim düzeyine göre hız sınırından söz ediyor. |
| [Hunter API v2](https://hunter.io/api-documentation/v2) | Domain search, verifier | **Kısmen.** Sayfa açılıyor (yalnızca ilk bölümü okundu); domain search dokümanı var. |
| [Clay](https://www.clay.com/), [Cognism](https://www.cognism.com/intent-data), [Shopify Partner Directory](https://www.shopify.com/partners/directory) | Aday kaynaklar | **Sayfa açılıyor.** Koşullar ve fiyat okunmadı. Shopify dizini için herkese açık API'den söz edilmiyor. |
| [SIMAP](https://www.simap.ch/en) | "API olduğu varsayılmaz" | **Belirsiz.** Arama sonuçlarında görünen, simap.ch derneği antetli bir kılavuz `simap.ch/api-doc/` adresini API dokümanı olarak gösteriyor; sayfanın kendisi çerez duvarı yüzünden okunamadı. |
| [Zefix](https://www.zefix.admin.ch/) | Şirket doğrulaması | **Okunamadı** (site otomatik erişimi engelliyor). |
| [G2 Buyer Intent](https://sell.g2.com/buyer-intent-data), [TrustMRR](https://trustmrr.com/) | Aday kaynaklar | **Okunamadı** (site hata döndürdü). |

## Teknik kaynaklar (§27.1)

| Kaynak | Setteki ifade | Sonuç |
|---|---|---|
| [Tauri — Capabilities](https://tauri.app/security/capabilities/) | Yetkiler pencere/webview bazında; işletim sistemi güvenliğinin yerine geçmez | **Doğrulandı.** |
| [SQLite — WAL](https://sqlite.org/wal.html) | Ağ dosya sisteminde çalışmaz | **Doğrulandı.** Tüm süreçlerin aynı makinede olması gerekiyor. |
| [PostgreSQL — Row Security](https://www.postgresql.org/docs/current/ddl-rowsecurity.html) | Sahip ve bypass rolleri RLS'yi atlar | **Doğrulandı.** Tablo sahibi için `FORCE ROW LEVEL SECURITY` ile değiştirilebiliyor. |
| [MCP Specification](https://modelcontextprotocol.io/specification) | Kullanıcı onayı ve araç güvenliği | **Doğrulandı.** Sayfa 2026-07-28 tarihli şemaya dayanıyor; araç açıklamalarının güvenilmeyen içerik sayılmasını ve her araç çağrısından önce kullanıcı rızasını istiyor. |
| [Graphiti README](https://github.com/getzep/graphiti/blob/main/README.md) | "Örnek MCP/REST sunucuları üretim koruması sağlamaz" | **Uyuşmuyor.** Ana README'de böyle bir uyarı bulunamadı; ifade v1.1'de düzeltildi. Aynı sayfa Kuzu desteğinin kullanımdan kaldırılacağını belirtiyor. |
| [LangGraph checkpoint referansı](https://reference.langchain.com/python/langgraph/checkpoints/) | Checkpoint | **Doğrulandı.** v1.0'daki adres yönlendirme sayfasına dönüşmüştü; güncellendi. |
| [Temporal](https://docs.temporal.io/), [Mem0](https://docs.mem0.ai/), [OpenTelemetry](https://opentelemetry.io/docs/), [Cedar](https://docs.cedarpolicy.com/), [OPA](https://www.openpolicyagent.org/docs/latest/), [NIST AI RMF](https://www.nist.gov/itl/ai-risk-management-framework), [Stripe API](https://docs.stripe.com/api) | Aday teknoloji ve referanslar | **Sayfa açılıyor.** Mem0 açık kaynak ve yönetilen sürümü ayırıyor. |
| [OWASP — Prompt Injection](https://genai.owasp.org/glossary/prompt-injection/), [OWASP — Secure Coding with AI](https://cheatsheetseries.owasp.org/cheatsheets/Secure_Coding_with_AI_Cheat_Sheet.html) | Güvenlik referansları | **Doğrulandı.** İkisi de açılıyor ve anılan konuyu işliyor. |
| [Google SRE — Error Budget Policy](https://sre.google/workbook/error-budget-policy/) | Bütçe aşılınca sürüm durdurma | **Doğrulandı.** |
| [Sum Equities](https://www.sumequities.com/) | Arayüz tasarım dili referansı | **Sayfa açılıyor.** Yalnızca görsel referans. |

## GitHub adayları (§22)

| Depo | Sonuç |
|---|---|
| Hope Agent | Mevcut; Rust + Tauri 2 + React; MIT. README'de idempotency'den söz edilmiyor. |
| AGNT | Mevcut; Electron + Vue 3 + SQLite. Lisans "Custom License"; metni okunmadı. |
| Letta Code | Mevcut; Apache-2.0. |
| Kocoro | Mevcut; ağırlıklı Go; MIT. |
| n8n | Lisans adı Sustainable Use License; koşulları okunmadı. |
| Neon Pilot | **Okunamadı** (dört denemede GitHub hız sınırı). |
| Graphiti, Mem0, LangGraph, Temporal depoları | Depo sayfaları ayrıca kontrol edilmedi; lisans ve son commit tarihi `O-24`. |

## Hiç doğrulanmayanlar

- Sağlayıcı fiyatları, kotaları ve kullanım koşulları.
- Depoların son commit tarihleri ve bakım durumu.
- the operating company'nin statüsü ve hesapları (`O-30`); vergi sonuçları (`O-31`).
- Mevcut aboneliklerin tutarı (`O-29`).
- M4 MacBook Air'in bellek ve ısı profili (`O-15`).
