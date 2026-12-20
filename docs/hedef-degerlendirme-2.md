> MENTIS Şartnamesi v1.1 · [Hedef değerlendirmesi (1. bölüm)](hedef-degerlendirme.md) · [Yol haritası](24-yol-haritasi.md) · [Dizin](../README.md)

# Hedef değerlendirmesi — 2. bölüm (11–12 Kasım 2026 gecesi ve sonrası)

[1. bölümün](hedef-degerlendirme.md) devamıdır; bölüm numaraları oradan sürer.

## 4.15. Pazarlama yetkinliği, hesap yetkisi, "birey olarak MENTIS" (11.11.2026 gece)

- **Pazarlama (ADR-070):** 52 ilkelik, kanıt düzeyli bilgi tabanı; görevlere kanıt olarak gider; teklif denetçisi. Gerçek kurulumda bir emir bilgi tabanını kullandı: ilkeleri kimliğiyle andı ve kanıtı olmayan yerleri (dış talep, müşteri sözü, rakip alternatif) kendisi işaretledi. Mevcut iki teklif taslağı taramadan 0 hata, 1 uyarıyla (boş fiyat alanı) geçti. H1 VENTURES + EVOLUTION. H2 `tests/test_marketing.py`; kapı senaryosu yok. H3 uyuyor. H4 CHF 0,25. H5 `functional`; pazarlamanın gerçek etkisi ölçülmedi (gönderim yok).
- **Hesap açma yetkisi (ADR-069):** kullanıcının kendi adına; başkasının kimliğiyle hesap açılmaz. Yetkili temsilcinin kimlik belgeleri sisteme alınmadı; yazılı yetki devri gelmedi (`O-30` açık).
- **Birey olarak MENTIS (ADR-071):** yedi yönerge sıraya alındı. Bu adımda Y4 yapıldı: 3B'de çekirdek merkeze sabit ve belirgin; imlece yakınlaşma, klavyeyle gezinme, "Çekirdek" düğmesi. Tarayıcıda açılıp bakıldı; konsol hatası yok. Gezinme hareketleri elle tek tek denenmedi.

## 4.16. Yetki devri belgesi, 5 kat aspirasyon, gelişme yönergeleri (11.11.2026 gece)

- **Yetki devri (ADR-072):** kullanıcı the operating company adına genel yetkilendirme belgesini verdi; SSD'ye özetle doğrulanmış kopyası alındı. Olağan işler (teklif, olağan sözleşme, fatura taslağı, yazışma) için dayanak; banka, kimlik doğrulama ve sicil işlemleri için yetmez. Belgenin kendi dipnotuna göre imza yerleştirilmiş bir görseldir ve bağımsız doğrulanmamıştır; kayıt düzeyi "beyan".
- **Kazanç hedefi (ADR-073):** `GOAL-VENTURES-PROFIT` v3. Resmî basamaklar CHF 2.000 / 5.000 olarak kaldı; aspirasyon CHF 10.000 / 25.000 eklendi. Harcama tavanı CHF 300 değişmedi.
- **Yönergeler (ADR-073):** dokuz satır, her birinin bugünkü durumu ve sıradaki işiyle. Kullanıcının sözleri üç fikir kaydı olarak hafızada.
- **Hedef denetimi:** H1 üç alan. H2 yok (kayıt adımı). H3: resmî hedef sayıları değiştirilmedi; aspirasyon kullanıcı talimatıyla eklendi. H4 CHF 0. H5 kayıt; hiçbir yeni yetenek `functional` değil.

## 4.17. Sürekli çalışan çekirdek ve ritimler; ikinci yetki belgesi (11.11.2026 gece)

- **Yapılan (ADR-074):** ritim kaydı ve zamanlayıcı (`kernel/rhythm.py`), `rhythm.register` kontrol değişikliği, `mentis rhythm add|list`, `mentis serve` (kontrol süreci + işçi gözetimi), `mentis service install|status|stop|uninstall`. Üç ritim kaydı hazır: günlük keşif, günlük puanlama, haftalık strateji.
- **Gerçek kurulum:** şema 21 → 22 uygulandı (öncesinde şifreli yedek ve göç öncesi kopya). **Ritimler kaydedilmedi ve hizmet kurulmadı:** kalıcı kural ve arka plan hizmeti kurmak kullanıcının işidir (`tools/cekirdek_baslat.sh`). O çalışana kadar sistem gerçek kurulumda kendiliğinden iş başlatmaz.
- **Hedef denetimi:** H1 üç alan (CORE proaktivite, VENTURES keşif). H2 kapı G22 (proaktivite) için senaryo yok; `tests/test_rhythm.py` 15 test, biri gerçek süreçlerle (ritim kendiliğinden koştu, öldürülen işçi yeniden başladı, kapanışta yetim süreç kalmadı). H3 uyuyor: ritmi sistem icat edemez (I-03, I-19); küresel durdurma ritmi durdurur (I-21). H4 CHF 0; kurulursa haftalık strateji koşu başına en çok CHF 0,60. H5 `functional` (test ortamında); gerçek kurulumda **denenmedi**; uyku/uyanma ve günlerce çalışma denenmedi.
- **İkinci yetki belgesi (ADR-072 eki):** kapsam banka, ödeme, pazar yeri, şirket KYC/KYB ve sicil işlemlerine genişledi. Kişisel kimlik doğrulaması belgede de saklı tutuluyor. Dayanma düzeyi değişmedi: beyan.

## 4.18. Kazanç görünürlüğü ve istasyonlar (11.11.2026 gece)

- **Yapılan (ADR-075):** girişim portföyü ve varsayımdan hesaplanan tahmin; `mentis ventures propose|portfolio|accept`; 3B ekranda yeni üst çubuk ve katman paneli; Kazanç ve Gelişim istasyonları.
- **Gerçek kurulum:** şema 22 → 23. Sistem kendi önerilerini üretti: 4 girişim (Meta hesap kurtarma rehberliği, Shopify kâr paneli, SSS yanıt botu, müşteri listesi tekilleştirme), 0 atılan, CHF 0,14. Hepsi "öneri" ve "çok düşük güven". Toplam TAHMİN (aylık kâr, kötümser / beklenen / iyimser): 90. gün CHF −150 / −70 / 8.799; 180. gün CHF −150 / 1.410 / 8.799. Resmî hedef 2.000 / 5.000: beklenen senaryo ikisinin de altında. Bu sayılar gerçekleşmiş gelir değildir; hiçbir fiyat ve müşteri varsayımı gerçek satışa dayanmıyor.
- **Sistemin kendi yazdığı engeller:** gönderim kanalı yok; müşteri verisi model sağlayıcısına gidemez; ödeme niyeti kanıtı yok; bir girişimde teslimat kanıtı yok.
- **Hedef denetimi:** H1 VENTURES (portföy), CORE (arayüz). H2 kapı G28 (kâr hesabı) ve G31 (ekran) için yeni senaryo yok; `tests/test_portfolio.py`, `tests/test_ilerleme.py`. H3 uyuyor: tahmin gerçek gibi gösterilmiyor (I-12); garanti içeren kayıt reddediliyor. H4 CHF 0,14. H5 `functional`; `value_verified` değil.

## 4.19. İlk öz değerlendirme (11.11.2026 gece)

- **Yapılan (ADR-076):** misyon kaydı, `self.bundle`, `mentis gelisim`, dört haftalık "kendi kendine düşünme" ritmi (kayıt kullanıcıyı bekliyor), Gelişim istasyonunda öneriler.
- **Gerçek kurulum:** şema 23 → 24. Sistem ilk kez kendine baktı: 6 öneri, 0 atılan, CHF 0,09. Öneriler (sistemin kendi sırasıyla): (1) müşteri verisiyle çalışma kuralını netleştirmek — üç girişimin ortak engeli; (2) kâr paneli ile tekilleştirmeyi tek teklifte birleştirip ilk teklifi çıkarmak; (3) soğuk gönderim yerine izinli bir gelen kanal kurmak; (4) bütçe tavanlı günlük ritim ve 6 başarısız görevin neden analizi; (5) 82 fırsat adayını yetenek kanıtına göre elemek; (6) bilgi tabanını huniye göre genişletmek (e-ticaret birim ekonomisi, veri koruma).
- **Dikkat çeken:** sistem kullanıcının iki fikrine kanıtla karşı çıktı: "yüzlerce kişilik ekip" maliyet ilkesine ters (önce tek, ölçülen döngü); "hedefi 5 katına çıkarmak teklif sayısı sıfırken anlamsız; önce ilk ödeme niyeti kanıtı". Bunlar model çıkarımıdır; karar kullanıcınındır.
- **Hedef denetimi:** H1 EVOLUTION + CORE. H2 kapı senaryosu yok; `tests/test_selfreview.py` 12 test. H3 uyuyor: sınır gevşeten öneri süzülüyor (I-03, I-14); öneri iş başlatmıyor. H4 CHF 0,09. H5 `functional`; önerilerin isabeti ölçülmedi.

## 4.20. Çekirdek gerçek kurulumda kendiliğinden çalıştı; bir olay; kalite çıtası (12.11.2026)

- **İlk kendiliğinden koşu:** kullanıcı hizmeti kurdu. Yedi ritmin hepsi komut verilmeden koştu: günlük keşif (3 görev tamam), puanlama (82 aday), girişim gözden geçirmesi ve kaydı (4 öneri), öz değerlendirme ve kaydı (6 öneri). Toplam maliyet CHF 0,23. Y1 gerçek kurulumda `functional`; uyku/uyanma ve günlerce çalışma hâlâ denenmedi.
- **Olay: haftalık strateji görevi başarısız (zarar yok).** Model Gateway rezervasyonu ham metinden hesaplıyor, gönderim anında ise güvenilmeyen veri sarmalayıcıları dahil metni ölçüyordu. Kanıt demeti büyüyünce (misyon ve fikir satırları eklendi) fark bir kuruşu aştı: rezervasyon 11, gönderim 12 kuruş; çağrı "rezervasyondan pahalı" diye düştü. Para harcanmadı. Düzeltme: rezervasyon gönderilecek metnin aynısından hesaplanıyor; düzeltme olmadan başarısız olan bir gerileme testi eklendi (`tests/test_G17_model.py`). Bu haftanın strateji koşusu yinelenmedi (ritim aynı dönemi iki kez başlatmaz).
- **Bulgu: yinelenen girişimler.** Haftalık koşu aynı işleri yeni kimliklerle önerdi (4 → 6). Öneri adımı artık mevcut girişimleri görüyor ve aynı kimliği kullanması isteniyor; gerçek kurulumdaki yinelenen kayıtlar duruyor.
- **Kalite çıtası (ADR-077):** kullanıcı önerileri "çok basit, talebi yok" buldu. Çıta yükseltildi; asıl eksik olan pazar araştırması için web okuma yetkisi açık karardır.
- **Hedef denetimi:** H1 üç alan. H2 `tests/test_G17_model.py` gerileme testi; diğerleri gerçek koşu kaydı. H3 uyuyor (fail-closed çalıştı). H4 CHF 0,23. H5 çekirdek `functional`.

## 4.21. İlk gerçek pazar araştırmaları (12.11.2026)

- **Yetki:** kullanıcının isteğiyle web araştırma sağlayıcısı kaydedildi ve 14 günlük izin verildi (ADR-078).
- **Rapor 1 — Shopify kâr takibi pazarı:** kalabalık ve fiyat tabanı düşük. Shopify App Store sayfalarından doğrulanan: TrueProfit USD 35–200/ay (925 yorum), BeProfit ücretsiz–249+ (203 yorum), Profit Calc 39–249 (66 yorum); USD 4,99–9'luk araçlar var. Küçük mağaza şikâyetleri: sürpriz tahsilat, eksik reklam harcaması, ürün maliyeti ve vergi hataları. Kurulum sayısı, pazar büyüklüğü ve arama hacmi bulunamadı. Sonuç: "kâr paneli" girişimi bu hâliyle zayıf; kullanıcının değerlendirmesiyle uyumlu.
- **Rapor 2 — KOBİ'lerin yapay zekâ otomasyon hizmetine ödediği fiyatlar (DACH, UK):** raporun kendi hükmü "kanıt yetersiz": bulunan fiyatlar ajansların ilan ettiği başlangıç fiyatları, gerçekleşmiş ödeme değil. İlan edilen düzeyler: UK'de 277 ajanslık bir taramada proje başlangıç medyanı GBP 1.500, aylık bakım medyanı GBP 250; Almanya'da sabit fiyatlı paketler EUR 1.490–2.900, aylık işletim EUR 390–1.190. Resmî anketler kullanımın arttığını gösteriyor ama hizmete ödeme isteğini ölçmüyor. Öne çıkan nişler: telefon/sesli asistan, idari ve pazarlama iş akışı otomasyonu, web sitesi sohbet botu.
- **Maliyet:** rapor başına 7 rappen (liste fiyatı hesabıyla). Raporlar SSD'de `dokumente/arastirma/`.
- **Sınır:** raporlar model çıkarımıdır; bağlantıların iddiaları desteklediği bu oturumda tek tek açılıp denetlenmedi. Araştırma henüz girişim önerilerine kanıt olarak bağlı değil.
- **Hedef denetimi:** H1 VENTURES. H2 `tests/test_arastirma.py`; iki gerçek rapor. H3 uyuyor (yalnızca PUBLIC sorgu). H4 CHF 0,14. H5 `functional`.

## 4.22. Önce öğrenme: müfredat ve kendi müfredatını büyütme (12.11.2026)

- **Yapılan (ADR-079):** 20 soruluk müfredat; günlük öğrenme ritmi (günde en çok üç araştırma) ve raporları dosyaya yazan işlem; öz değerlendirmenin kendi öğrenme sorularını müfredata eklemesi (kişisel veri denetimi, yineleme denetimi, haftada en çok 6).
- **Hedef denetimi:** H1 EVOLUTION + VENTURES (temel). H2 kapı senaryosu yok; `tests/test_ogrenme.py`. H3 uyuyor: ekleme yetki ya da tavan doğurmaz (I-03, I-19); soru web'e kişisel veri taşıyamaz (I-24). H4 günde en çok CHF 0,90 tavan; araştırma başına yaklaşık CHF 0,07. H5 `functional` (test ortamı); gerçek kurulumda ritim kaydı ve ilk koşu ayrıca kaydedilecek.
- **Açık:** raporlar henüz ilkeye damıtılmıyor ve görevlere kanıt olarak verilmiyor; "öğrendi" demek için bu ve ölçüm gerekir.

## 4.23. İlk öğrenme koşusu gerçek kurulumda (12.11.2026)

- **Koşu:** kullanıcı öğrenme ritmini kaydetti; çekirdek ilk üç soruyu kendiliğinden araştırdı (araştırma yöntemi, talep doğrulama, veri kaynakları). Üç rapor yazıldı; her biri 12–17 ayrı bağlantılı ve "uygulanabilir ilkeler" bölümlü. Maliyet 21 rappen. Müfredatta kalan: 17.
- **Kusur 1 (düzeltildi):** ritimdeki bağlantı sayacı hatalı bir düzenli ifade yüzünden raporlara "0 ayrı bağlantı" yazdı ve üçünü de "üçten az kaynaklı" diye işaretledi. Sayım tek yerde tanımlandı; gerileme testi eklendi. Yazılmış üç dosyanın başlığındaki sayı yanlış kaldı (dosyalar değiştirilmedi).
- **Kusur 2 (iyileştirildi):** ilk rapor kendi yöntem notunda "hiçbir sayfayı tam açmadım; kaynakların çoğu satıcı blogu; birincil kaynak bulamadım" dedi. Öğrenme istemi artık en az dört sayfanın açılıp okunmasını, en az iki birincil kaynağı ve bir yöntem notunu şart koşuyor. Bunun rapor kalitesini gerçekten yükseltip yükseltmediği ölçülmedi.
- **Açık:** raporlardaki ilkeler henüz damıtılıp görevlere kanıt olarak verilmiyor.

## 4.24. Öğrenme döngüsünün damıtma ve kullanma halkaları (12.11.2026)

- **Yapılan (ADR-080):** raporlardan ilkelerin model çağırmadan damıtılması; ilkelerin araştırma, öz değerlendirme ve girişim önerisi görevlerine kanıt olarak verilmesi; topluluk kaynakları için talimat; `mentis ilkeler liste|damit`.
- **Gerçek kurulum:** şema 25 → 26. İlk üç rapordan damıtma yapıldı.
- **Kusur (düzeltildi):** ayrıştırıcı yalnızca ilk raporun biçimini tanıyordu; diğer iki rapor kuralı kalın yazmamış ve "Geçerli değil:" demişti, onlardan sıfır ilke çıktı. Ayrıştırıcı iki biçimi de tanıyor; araştırma talimatı biçimi sabitliyor; gerileme testi eklendi.
- **Hedef denetimi:** H1 EVOLUTION. H2 `tests/test_principles.py`; kapı senaryosu yok. H3 uyuyor: ilke talimat değil kanıt (I-08). H4 CHF 0 (damıtma model çağırmaz). H5 `functional`. Döngünün ölçüm halkası yazılmadı: ilkelerin işi iyileştirdiği **gösterilmedi**.

## 4.25. İlk öğrenme ölçümü: etki gösterilemedi (12.11.2026)

- **Kendiliğinden koşu (12.11):** çekirdek günün üç öğrenme sorusunu araştırdı, üç rapor yazdı ve 30 yeni ilkeyi kendisi damıttı (toplam 60: araştırma 40, düşünme 20). Derinlik şartından sonraki raporlar yöntem notu taşıyor (örnek: "altı arama, sekiz sayfa").
- **Ölçüm (ADR-081):** 4 soru × 2 koşu, CHF 0,60. Puanlar (ilkeli / ilkesiz): 94,1 / 95,6 · 94,4 / 92,9 · 93,9 / 96,8 · 87,2 / 93,1. **Hüküm: `GOSTERILEMEDI`** — ortalama fark −2,2 puan (eşik ±5); ilkeli sürüm 4 çiftin 1'inde daha yüksek.
- **Yorum (çıkarım, kanıt değil):** (1) İki sürüm de tavana yakın (87–97). Ölçüt, talimatın zaten zorunlu kıldığı izleri sayıyor; ilke bloğu bunlara bir şey ekleyemiyor (tavan etkisi). (2) Dünkü raporlar 56–87 puandaydı; yükselişi ilkeler değil, talimata eklenen derinlik şartı açıklıyor olabilir — bu ayrıca ölçülmedi. (3) Dört çift, tek koşu: −2,2 rastgele fark olabilir.
- **Sonuç:** "MENTIS öğrendiği ilkelerle daha iyi araştırıyor" iddiası **kanıtlanmadı**. İlke tabanı görevlerde kalıyor (zarar gösterilmedi) ama "öğrendi" denmiyor.
- **Sıradaki:** tavana takılmayan bir ölçüt — doğruluk denetimi (rapordaki bağlantı gerçekten iddiayı içeriyor mu), ve talimatın izlerini zorunlu kılmadığı bir görev türü; ayrıca düşünme kolu için ayrı set.
- **Hedef denetimi:** H1 EVOLUTION. H2 `tests/test_research_eval.py`; gerçek bir ölçüm kaydı. H3 uyuyor (karar kuralı önceden yazılı; olumsuz sonuç gizlenmedi). H4 CHF 0,60. H5 ölçüm düzeneği `functional`; öğrenmenin etkisi **gösterilemedi**.

## 4.26. Rapor ekranı, doğruluk denetimi ve düzeltme halkası (12.11.2026)

- **Yapılan:** yerel iş raporu ekranı (`/rapor`); doğruluk denetimi (ADR-082); düzeltme halkası (doğruluğu 60'ın altında kalan rapordan damıtılan ilkeler `ZAYIF`'a düşer).
- **İlk gerçek doğruluk denetimi (3 rapor, 18 iddia, CHF 0,06):** DUS-02: 87,5 · DUS-01: 70,0 · ARA-04: 80,0. Toplamda 8 destekliyor, 6 kısmen, 0 desteklemiyor, 4 açılamadı. Hiçbir rapor eşiğin altında kalmadı; ilke düşürülmedi.
- **Okuma:** bu ölçüt tavana takılmıyor (70–87,5) ve "kısmen" payı yüksek: raporlar sayıyı doğru sayfaya bağlıyor ama üçte bir oranında sayfadaki ayrıntı raporla tam örtüşmüyor. Denetçi de bir modeldir; iki denetçinin uyuşması ölçülmedi.
- **Hedef denetimi:** H1 EVOLUTION. H2 `tests/test_research_eval.py`, `tests/test_principles.py`. H3 uyuyor. H4 CHF 0,06. H5 `functional`. Öğrenme döngüsünün altı halkası da yazılı; ilkelerin işi iyileştirdiği hâlâ **gösterilmedi**.

### 4.27 Düzenli kontrol: yeniden deneme ve boşluk önce (ADR-091)

- **Kontrolde görülen:** haftalık strateji koşusu düştükten sonra hafta boyunca yeniden denenmiyordu; öğrenme sırası yetkinlik haritasındaki boşluğu dikkate almıyordu (en zayıf alan: 1 ilke, 0 araştırılmış soru).
- **Yapılan:** başarısız dönem bir kez yeniden denenir (yalnız başarısız görevler, bir saat sonra); öğrenme koşusunda yerlerin yarısı en zayıf alanlara verilir.
- **Hedef denetimi:** H1 CORE + EVOLUTION. H2 `tests/test_rhythm.py`, `tests/test_ogrenme.py`. H3 uyuyor (yetki, tavan, geçit değişmedi). H4 kod değişikliği CHF 0. H5 `built`; gerçek kurulumda ilk yeniden deneme ve ilk boşluk sorusu görülünce `functional`.

### 4.28 Sürekli ölçüm ve kota farkındalığı (ADR-092)

- **Neden:** "ilkeler işi iyileştiriyor mu" sorusu iki kez elle ölçüldü ve iki kez sonuçsuz kaldı (4 çift: gösterilemedi; 3 çift: yetersiz). Sistem daha hedefli, örneklemi önceden belirli bir deney istedi.
- **Yapılan:** 30 soruluk önceden kayıtlı set; ölçüm öğrenme ritminin içinde kendiliğinden yürür ve hükmü kuralla bir kez yazar. Ayrıca öğrenme üreteci günlük çağrı sınırını aşacak görev üretmez (aşan görev düşüyor ve soru kayboluyordu).
- **Hedef denetimi:** H1 EVOLUTION. H2 `tests/test_surekli_olcum.py`. H3 uyuyor (yeni izin, tavan, sağlayıcı yok). H4 tahmini CHF 6, mevcut araştırma izninin içinde. H5 `built`; hüküm yazılınca `functional`. İlkelerin yararı hâlâ **gösterilmedi**.

### 4.29 Çalışma hattı (ADR-093)

- **Neden:** kullanıcı bir içerik üreticisinin bütün videolarının öğrenilmesini, derlenmesini ve işte kullanılmasını istedi; sistem o ana kadar yalnız web sayfası okuyabiliyordu.
- **Yapılan:** altyazı paketleri → notlar ve ilkeler → ara sentez → büyük sentez raporu; hepsi öğrenme ritminde kendiliğinden. `mentis ogren` ile kullanıcı sorusu sıranın başına geçer. Altyazı aracındaki gerçek biçim hatası düzeltildi.
- **Hedef denetimi:** H1 CORE + VENTURES. H2 `tests/test_study.py`. H3 uyuyor (yeni izin yok; dış içerik güvenilmez veri). H4 tahmini CHF 15–20, araştırma izninin içinde [tahmin]. H5 `built`; ilk gerçek rapor yazılınca `functional`; öğrenilenlerin bir girişim kararını iyileştirdiği gösterilince `value_verified`.

