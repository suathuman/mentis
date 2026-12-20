> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-117: İkinci yazan model — Codex CLI (ChatGPT aboneliği) ve abonelikler arası yönlendirme

**Durum:** KARAR (kod) — 13 Kasım 2026. Sağlayıcı kaydı ve izin kullanıcı imzasını bekler (`tools/codex_izni.sh`). Kullanıcı talimatı: "MENTIS Claude'a bağımlı kalmasın; Claude limitleri dolduğunda görevler kaybolmadan uygun modele devredilsin; ChatGPT aboneliğimden mümkün olduğunca yararlan; abonelik ile API ücretlendirmesinin farklı olduğunu dikkate al; yeni ücretli hizmeti onaysız açma."

## Seçenekler
| Yol | Ek ücret | Kalite | Karar |
|---|---|---|---|
| Codex CLI, ChatGPT girişiyle (`codex exec`) | Yok: aboneliğin Codex kotası | Aboneliğin varsayılan kodlama/yazma modeli | **Seçildi** |
| OpenAI API anahtarı | Var (belirteç başına) | Model seçilebilir | Kullanıcı onayı olmadan açılmaz |
| Gemini API ücretsiz katmanı | Yok (kota sınırlı) | Orta–iyi | Sırada: koşulları ve veri kullanımı okunacak |
| Yerel açık model (Ollama) | Yok | Not çıkarmaya yetmeyebilir; Mac belleği ve disk ister (disk 13.11'de doldu) | Şimdilik hayır |

Doğrulanan (13.11.2026): Codex CLI 0.169.0 kurulu, ChatGPT girişi var, API anahtarı tanımlı değil; başsız kip araçsız tek istekte yanıt verdi (çağrı başına ~14,6 bin giriş belirteci, çoğu önbellekten).

## Karar
1. **Dış kafes (zorunlu):** Codex'in kendi "salt okunur" kum havuzu yazmayı engeller ama okumayı engellemez: 13.11.2026'da zararsız bir işaret dosyasıyla denendi; Codex çalışma klasörü dışındaki dosyayı okudu ve yanıtına koydu. Altyazı güvenilmeyen içerik olduğu için bu, kişisel dosyaların sağlayıcıya gitmesi demekti. Bu yüzden Codex bir macOS kafesinde (`sandbox-exec`) çalışır: ev klasörünü, SSD'yi ve /private/tmp'yi okuyamaz (yalnız kendi ~/.codex klasörü ve kurulumu), ev klasörüne yazamaz; bu kafesin içinde komut da çalıştıramaz. Aynı deneme kafesle tekrarlandı: işaret sızmadı, model "dosyayı okumadan yazamam" yanıtını verdi. Kafes kurulamıyorsa Codex hiç çağrılmaz.
2. **Ek önlemler:** boş geçici klasör, kullanıcı ayarları ve kuralları yüklenmez, oturum kaydı tutulmaz, uygulama ve tarayıcı özellikleri kapalı; talimat araç kullanmamasını söyler; yanıtta herhangi bir araç kullanımı görülürse yanıt atılır. Veri sınıfı yalnız PUBLIC ve INTERNAL; CONFIDENTIAL ve RESTRICTED hiçbir zaman gitmez.
3. **Aileler:** limit beklemesi ve günlük pay artık sağlayıcı ailesine göredir (Claude, OpenAI). Bir ailenin limiti dolunca yalnız o aileye giden iş bekler.
4. **Yönlendirme:** iş türü başına tercih sırası; ilk kullanılabilir (kayıtlı, izinli, limitte değil, payı dolmamış) seçilir. Kanal notları ve ara sentezler: önce Codex, sonra Claude. Büyük sentez (derin düşünme): yalnız en güçlü Claude; Codex'in kalitesi karşılaştırılana kadar ona düşmez. Web araştırması, öz değerlendirme ve girişim değerlendirmesi Claude'da kalır (web araçları ya da gizli veri gerekir).
5. **Kayıp yok:** hiçbir sağlayıcı kullanılamıyorsa iş sırada bekler. Hiç başlamamış Claude not görevleri `mentis calis yonlendir` ile iptal edilip yönlendirmeyle yeniden açılır; bu iptal deneme hakkından sayılmaz.
6. **Maliyet:** çağrı başına ücret 0 yazılır; gerçek kısıt aboneliğin kotasıdır ve kullanıcının kendi ChatGPT kullanımıyla paylaşılır. MENTIS'in günlük Codex payı temkinli başlar: 1 milyon giriş belirteci (bir not ≈ 30 bin, yani günde ~30 not) [DOĞRULANACAK: planın Codex kullanım sınırı]; bir gün gözlendikten sonra kullanıcı yükseltebilir.
7. **İlk gerçek not (13.11.2026):** Henrik Wold'un üç videoluk bir paketi Codex'le not edildi: 147 saniye, 29.594 giriş ve 5.844 çıkış belirteci; üç videonun üçü de yöntem kitaplığına, dokuz ilke ilke ayrıştırıcısına uydu.

## Beklenen etki
Claude kotasının en büyük tüketicisi kanal notlarıydı (12–13 Kasım'da 233 çağrı). Bunlar Codex'e geçince Claude payı web araştırması, düşünme ve karar işlerine kalır.

## Sınırlar
- Codex'in not kalitesi Claude'unkiyle karşılaştırılmadı. İlk 10 Codex notu elle okunacak; aynı paket üzerinde kör karşılaştırma sırada.
- Kullanılan model, aboneliğin CLI varsayılanıdır; adı çıktıda görünmüyor.

**Testler:** `tests/test_codex.py`.

## Ek (13.11.2026, 21:00) — kullanıcı kararı
Kullanıcı: "Codex devamlı çalışabilir, saat sınırlaması olmasın, limitinin bitmesi önemli değil. Claude'un limiti bittiğinde yarım kalan her şeyi Codex'le bitir." Buna göre:
- MENTIS'in günlük Codex payı 50 milyon giriş belirtecine çıkarıldı (pratikte sınırsız; ChatGPT aboneliğinin kendi limiti dolarsa iş bekler, kaybolmaz). Değer `meta.openai_budget`.
- Çalışma hattı Codex'le koşu başına 30 görev açar.
- Büyük sentez, rapor sonrası adım ve beceri taslağı: önce Claude, Claude limitte ya da payı doluysa Codex. Codex web'e çıkamadığı için beceri taslağında güncellik "doğrulanamadı" kalır.
- Web araştırması, doğruluk denetimi, öz değerlendirme ve girişim değerlendirmesi Claude'da kalır (web araçları ya da gizli veri gerekir).
- İznin günlük çağrı sınırı (300) kullanıcı imzasıyla yükseltilir: `tools/codex_sinirsiz.sh`.
