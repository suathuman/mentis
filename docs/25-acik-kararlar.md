> MENTIS Şartnamesi v1.1 · Bölüm 25 · [Dizin](../README.md) · [Çalışma protokolü](../CLAUDE.md)

# 25. Açık kararlar, bilinçli varsayımlar ve uygulama öncesi kapılar

Aşağıdaki maddeler **mimari vizyon eksikliği değil**; kullanıcı yetkisi, gerçek hesap durumu veya testle seçilecek teknik parametrelerdir. MENTIS/Claude Code bunları uyduramaz. Bunların tamamı yapılmadan büyük dış işlemlere geçilmez; güvenli dahili prototipler sürdürülebilir.

| ID | Durum | Açık konu | Varsayılan/öneri | Kapanma kanıtı |
|---|---|---|---|---|
| O-01 | [KULLANICI İZNİ] | 90/180 gün resmî dönem | Rolling 30-day ve takvim ayını birlikte raporla; tek resmî gösterge için açık karar | Kullanıcı tanımlaması |
| O-02 | [KULLANICI İZNİ] | Ticari Gün 0 | Öneri: Guardian onaylı ilk gerçek teklifin gönderildiği an (Faz 3 başlangıcı); geliştirme başlangıcı ayrı kaydedilir, gecikme sınırı `O-37` | Kesin olay ve tarih kaydı |
| O-03 | [KARAR ADR-033] | Sözleşme ve fatura tarafı | **the operating company** seçildi (10.11.2026). Kalan doğrulama `O-30` ve `O-31`'e taşındı | — (kapandı) |
| O-04 | [KULLANICI İZNİ] | Gerçek outbound/publishing kapsamı | Varsayılan kapalı; kanal/ülke/segment/tutar/mesaj limiti ayrı | Guarded permission grant |
| O-05 | [KULLANICI İZNİ] | Harcama/transfer/alıcı sayısı eşikleri | Toplam üst sınır CHF 300 her şey dahil (ADR-032). İşlem bazlı eşikler tanımlanana kadar her para hareketi ve her çoklu alıcı onay ister (§5.10) | Kullanıcıya bağlı yetki politikası |
| O-06 | [DOĞRULANACAK] | Şirket kâr muhasebesi, gidere dağıtım | İşletme bazlı gerçek ledger; profesyonel gereklilik kontrolü | Mali politika + reconciliation test |
| O-07 | [ADAY] | Tauri/SwiftUI/Electron kıyaslaması | Tauri 2 güçlü başlangıç önerisi | M4 Mac performance + security benchmark |
| O-08 | [ADAY] | Rust/Python/TypeScript süreç sınırları | Dar trusted Rust; araştırma Python | Testli process/RPC/schema |
| O-09 | [ADAY] | Temporal / hafif Pulse / LangGraph | Durability + operasyon maliyeti benchmark | Fault/complexity benchmark |
| O-10 | [ADAY] | Graphiti / Mem0 / Letta / SQL yaklaşımı | MENTIS Memory API sabit | Memory retrieval/security benchmark |
| O-11 | [ADAY] | Cedar / OPA policy engine | İlke: deterministic fail closed | Policy expressivity/latency/test |
| O-12 | [DOĞRULANACAK] | SQLite/cloud PostgreSQL sahiplik topolojisi | Tasarım önerisi: ADR-035 (§19.7) — önce Mac-tek, sonra kontrol düğümü; görev başına `authority_location` | Network partition/recovery test (G08) |
| O-13 | [DOĞRULANACAK] | RPO/RTO, backup retention, restore | Veri sınıfına göre gerçek limit | Kullanıcı değeri + restore drill |
| O-14 | [DOĞRULANACAK] | SSD şifreleme ve off-site yedek sağlayıcısı | APFS görünümü şifreleme kanıtı değil; bağımsız disk ve B2+Arq aday | Şifreleme kontrolü + restore testi |
| O-15 | [DOĞRULANACAK] | Mac RAM, GPU, termal ve disk ölçümleri | RAM uydurma, önce profil çıkar | Fiziksel M4 Air benchmark |
| O-16 | [KULLANICI İZNİ] | İzinli kişisel dijital arşiv kapsamı | Connector bazlı minimizasyon ve amaç sınırı | Açık account/data scope Durum (11.11.2026): kullanıcı "tümü" dedi; yerel kaynaklar arşivlendi (ADR-059). Bulut hesapları ve arşivin ajanlara açılması (yeniden sınıflandırma, `O-17`) açık. |
| O-17 | [KULLANICI İZNİ] | Bulut/LLM sağlayıcılarına hassas veri aktarımı | Varsayılan minimum ve uygun sağlayıcılar; ADR-061: iki kademe (üçüncü kişi içeren kaynaklar yalnızca yerel) | Açık privacy policy + test |
| O-18 | [ADAY] | 3D render/graph motoru ve UI performans bütçesi | React Three Fiber güçlü aday | Gerçek graf FPS/RAM/UX test |
| O-19 | [DOĞRULANACAK] | Wake-word engine/uyku/yanlış tetikleme | Yerel algılama önceliği | Mic izni ve Mac davranış testi |
| O-20 | [DOĞRULANACAK] | Kaynak sağlayıcı gerçek API planı/kredileri | Ücretsiz/resmî başlayan waterfall | Maliyet/izin/kapsam testi |
| O-21 | [DOĞRULANACAK] | İlk gerçek müşteri segmenti/teklif/fiyat | Açık talep ve kısa teslimat hipotezleri; ADR-061: ilk hipotezi sistem üretir | Ücretli müşteri/pilot kanıtı |
| O-22 | [DOĞRULANACAK] | Ticari deney stop-loss ve büyüme eşikleri | Küçük pilot + rezerv + veri bazlı eşik | Deney ön kayıt ve tekrar sonucu |
| O-23 | [DOĞRULANACAK] | Yeni modellerin sürüm ve fiyatları | Sabit model varsayma, per-task benchmark | Güncel sağlayıcı tarifesi/kalite testi |
| O-24 | [DOĞRULANACAK] | GitHub adaylarının lisans ve bakım durumu | Bileşen bazlı inceleme, doğrudan kopyalama yok | Commit-pinned audit + integration test |
| O-25 | [KULLANICI İZNİ] | Korunmuş CORE hedefleri ve özel öncelikler | Yalnızca açık verilmiş hedefleri protected yap | User goal policy |
| O-26 | [DOĞRULANACAK] | Olay/audit/finans kayıtları saklama süreleri | Sınıfa ve hukukî gerekliliklere göre | Retention matrix + deletion/restore |
| O-27 | [DOĞRULANACAK] | Gerçek sistem maliyeti ve bütçe sürdürülebilirliği | Token/API/compute/backup/uğraş maliyetleri ayrı | Bir aylık ölçülmüş run-rate |
| O-28 | [DOĞRULANACAK] | Çok tenant/ülke/birden fazla şirket ölçeği | Önce dar güvenilir kapsam, ardından çoğaltma | Contract/privacy/tax/ops tests |

| O-29 | [KULLANICI İZNİ] | Mevcut aboneliklerin tutarı ve CHF 300 içindeki payı | Gider envanteri çıkar; sabit giderleri ay başında rezerve et | Kayıtlı envanter |
| O-30 | [DOĞRULANACAK] | the operating company: şirket statüsü, banka/ödeme hesabı erişimi, yetki devri belgesi, hangi işlemin direktör imzası gerektirdiği | Doğrulanana kadar tüm bağlayıcı işlemler R4; ADR-061: yetkili the company director (kullanıcı beyanı); ADR-072: yazılı yetki devri 11.11.2026'da alındı (beyan düzeyi; imza ve sicil doğrulaması açık) | Resmî kayıt + yazılı yetki devri |
| O-31 | [DOĞRULANACAK — uzman] | UK şirketinin İsviçre'den işletilmesinin vergi ve muhasebe sonuçları | Ajan çıkarımıyla karar üretilmez | Uzman görüşü kaydı |
| O-32 | [KULLANICI İZNİ] | ADR-035–044 tasarım önerilerinin onayı | Onaya kadar başlangıç tasarımı | Kullanıcı kararı, ADR durumu güncellenir |
| O-33 | [KULLANICI İZNİ] | Faz zaman kutuları ve haftalık ayrılabilir süre | Uydurulmaz; kullanıcı belirler | Kayıtlı takvim |
| O-34 | [DOĞRULANACAK] | Kontrol düğümünün (Aşama B) aylık maliyeti CHF 300'e sığıyor mu | Sığmıyorsa Mac-tek sürer | Ölçülmüş bir aylık gider |
| O-35 | [DOĞRULANACAK] | `EŞİK` türündeki kapıların ilk ölçüm değerleri ve kayıtlı eşikleri | Ölçümden önce eşik yazılmaz | Eşik kaydı |
| O-36 | [DOĞRULANACAK] | macOS'ta sandbox ağ kısıtı yöntemi; yerel kimlik doğrulama API'si; passkey; payload özet standardı | Adaylar §5.11–5.12 ve §17.8'de | Çalışan prototip Durum (11.11.2026): ağ kısıtı `sandbox-exec` ile bu Mac'te doğrulandı (ADR-053); yerel kimlik doğrulama Secure Enclave ile (ADR-049, gerçek imza tatbikatı bekliyor); passkey açık. |
| O-37 | [KULLANICI İZNİ] | Gün 0 gecikme sınırı (geliştirme başlangıcından sonra zorunlu gözden geçirme süresi) | Uydurulmaz; kullanıcı belirler | Kayıtlı süre |
| O-38 | [DOĞRULANACAK] | v1.1'de teyit edilemeyenler: ABD ticari iletişim kuralı, Neon Pilot deposu, SIMAP API dokümanı, Zefix, G2 ve TrustMRR sayfaları, sağlayıcı fiyat ve koşulları. Tam liste: [kaynak doğrulama kaydı](kaynak-dogrulama.md) | Teyit edilene kadar dayanak sayılmaz | Resmî kaynaktan okuma kaydı |
| O-39 | [KAPANDI — Faz 1, ADR-052] | İzin ↔ araç eşlemesi: Permission `actions_allowed` ile Action `operation.tool` arasında bağ yok; Permission'da alıcı/yol/ülke kapsamı alanı yok (§5.4, G04-S2) | Tool Manifest'e izin eylem adı ve sağlayıcı alanı; Permission'a hedef kapsamı. Sözleşme değişikliği kullanıcı onayıyla | Güncel şema + G04 senaryoları |
| O-40 | [KAPANDI — Faz 1, ADR-052] | Onay gerekliliği kuralı makinece okunur değil: hangi risk sınıfı hangi koşulda onay ister (§5.3 düzyazı; Faz 1 gösterimi "R2 → onay" diyor); `risk_rules.yaml`'da `null` eşiğin sınıfı ve `at_least`/`raise_by` uygulama sırası | Kural tablosuna açık karar matrisi; `null` eşik için tek yorum; sıra: önce en yüksek `at_least`, sonra `raise_by`, üst sınır R4 | Güncel `risk_rules.yaml` + G41, G43 |
| O-41 | [KAPANDI — Faz 1, ADR-052] | Idempotency anahtarı: G03-S2 aynı mantıksal anahtarla yeni eylem kaydı ister, G03-S3 aynı anahtarla yeni çağrıyı yasaklar; şemada tek anahtar var ve eylem sonucunu tutan alan yok | Mantıksal anahtar + deneme numarası ayrımı; ayrı sonuç alanı | Güncel action şeması + G03 |
| O-42 | [KAPANDI — Faz 1, ADR-052] | Şema sürümleme düzeni: `schema_version` sabit 1, şema dosyaları sürümsüz; G36 ikinci sürüm ve dizin kuralı ister | Sürüm başına şema dizini veya eşdeğeri | G36 senaryoları |
| O-43 | [KAPANDI — Faz 1, ADR-052] | `PENDING_…` değerli limitlerin çalışma zamanı anlamı (ör. `calls_per_day: PENDING_USER_LIMIT`) | Fail closed: tanımsız limit red sayılır | G04, G06 senaryosu |
| O-44 | [KAPANDI — Faz 1, ADR-052] | Silme kayıtlarının (tombstone) yeri: G35-S1 (veritabanı tümüyle kaybı) ile G35-S4 birlikte, kayıtların kontrol veritabanından bağımsız saklanmasını gerektirir | Tombstone günlüğü yedek hedefine ayrıca ve anında yazılır | G35 tatbikatı |
| O-45 | [KAPANDI — Faz 1, ADR-052] | `risk_rules.yaml` kurallarının `when` alanı düzyazı; yüklemler kodda yazılmak zorunda | Kural kimliği ↔ kod yüklemi birebir eşleşme testi | G41 |
| O-46 | [DOĞRULANACAK] | Faz 1'de süreç ayrımı: Guardian ve işçi aynı macOS kullanıcısında çalışırsa işçi kontrol veritabanına doğrudan yazabilir | Faz 1'de deterministik işçiyle bilinen sınır olarak kabul; Faz 2'den (model, güvenilmeyen içerik) önce ayrı süreç/kimlik sınırı (`O-08`) | ADR + geçit atlatma testi Faz 1 durumu: işçi ayrı süreçtir ve veritabanını açmaz (ADR-046); aynı kullanıcıdaki süreçlere karşı yalıtım yoktur, açık kalır. Faz 2: işçi sandbox'ta veritabanını ve anahtar tutamacını okuyamaz (ADR-053); kontrol süreci ve aynı kullanıcıdaki başka süreçler için açık kalır. |
| O-47 | [DOĞRULANACAK] | Onay imza anahtarının korunması: anahtar işçi sürecinden erişilebilirse onay taklit edilebilir | Anahtar kullanıcı varlığı şartıyla korunur (macOS güvenli anahtar deposu, `O-36`); otomatik testte sahte kimlik sağlayıcı, gerçek kimlik doğrulama elle tatbikat | G43 + tatbikat kaydı Faz 1 durumu: anahtar Secure Enclave'de, her imza kullanıcı varlığı ister (ADR-049); gerçek imzanın uçtan uca doğrulaması elle tatbikat bekliyor. |
| O-48 | [KAPANDI — Faz 2, ADR-053] | Veri sınıfını ajan beyan ediyor: payload'daki `data_class` düşük yazılırsa `restricted_data_leaves` kuralı ve iznin veri sınırı atlanır; içerikten doğrulayan bir şey yok (bağımsız inceleme, 11.11.2026) | Veri sınıfı kaynağından taşınmalı (Memory/Source Registry etiketleri) ve Guardian beyanı yalnızca yükseltici saymalı; Faz 2'de Model Gateway ile birlikte | G41'e yeni senaryo; Faz 2 başlamadan |
| O-49 | [DOĞRULANACAK] | Yedek geri sarma algılanmıyor: yedek hedefine yazabilen biri en yeni yedeği silip eskisini bırakabilir; geri yükleme sessizce eski duruma döner (silme günlüğü yalnızca iptal ve silmeleri korur) | Tekdüze artan yedek sayacı ya da imzalı "en yeni" işaretçisi; site dışı ikinci kopya (`O-14`) | G35'e yeni senaryo Durum (11.11.2026): aynı Mac'te geri sarma algılanıyor (tekdüze yedek sırası, anahtar deposunda en yüksek değer); yeni cihazda kurtarmada algılanamaz, açık kalır. |
| O-50 | [DOĞRULANACAK] | Silme zinciri köken kenarlarını izlemiyor: silinen kaynaktan türeyen model çıktıları, çağrı kayıtları ve fetch günlüğü kalır; yasaklı özet yalnızca birebir içeriği yakalar (ikinci inceleme, 11.11.2026) | İçerik öğeleri arasında "türetildi" kenarı; silme bu kenarlar boyunca yayılır | G12'ye yeni senaryo; arşiv ajanlara açılmadan önce |
| O-51 | [DOĞRULANACAK] | Fetch: alan adı denetimi ile bağlantı arasında DNS yeniden bağlama aralığı; kabul edilen yetenek kontrol sürecinin içinde yüklenir ve sınamada farklı davranabilir (ikinci inceleme) | Çözülen IP'ye bağlan; yetenekleri ayrı süreçte çalıştır | G42 ve G14'e yeni senaryo; ilk gerçek dış kaynak ve ilk üçüncü taraf yetenekten önce |

**User approval olmadan yapılamayacaklar:** yeni özel hesap bağlantısı, kimlik bilgisi aktarımı, ücretli servis aboneliği ve beklenen sınır dışı harcama, müşteri adına dış iletişim/kamu yayınlama, önemli sözleşme, banka transferi, yüksek riskli silme veya yeni hassas bulut sağlayıcısı. Belgedeki açık noktalar bir güvenlik açığı olarak gizlenmez; uygun alanlarda `PENDING_AUTHORIZATION` kalır.
