# ADR-140 — Otonomi döngüsü: kendi tespit ettiği eksikliği karar, görev ve doğrulanmış sonuca çevirme

**Durum:** ÖNERİ — yalıtılmış worktree'de uygulandı ve sınandı (`adim/otonomi-dongusu`, 17.11.2026); onaylanmadı, commit ve canlı yok. Ritim kaydı kullanıcı imzası ister.
**İlgili:** ADR-074 (ritim), ADR-076 (öz değerlendirme), ADR-109 (odak ve karar kaydı), MBS-003A.

## Bağlam (canlı kanıt, salt-okuma, 17.11.2026)
- **Öneri kuyruğu.** 12/12 dolu (`selfreview.MAX_OPEN`), en eskisi 5,6 günlük. Öneriyi yalnızca kullanıcı kapatabiliyor (`set_status`). Kuyruk dolunca öz değerlendirme yeni öneri kaydedemiyor ve bunu özetinde göstermiyor ("0 yeni öneri kaydedildi").
- **Odak.** Son üç odak kaydı aynı üç işi tekrarladı; hiçbiri göreve dönüşmedi.
  - Odak ve karar kayıtları yetki doğurmuyor (ADR-109) ve onları göreve çeviren bir yol yok. `decisions` tablosundaki 24 kararın hiçbiri bir göreve bağlı değil.
  - Odak işlerinin ikisi çekirdek kod değişikliği (`kernel/` öz değişimde korunuyor), biri kullanıcı varlığına bağlı. Yani sorun yalnız "çevirici yok" değil, "işi kim yapabilir" sınıflandırması da yok.
- **Görünürlük.** İşleyici (inline) ritimler hangi görevleri işlediklerini kaydetmiyordu (`task_ids_json = []`).
- **Normal sayılan sıfır çıktılar:**
  - `RTM-GIRISIM-HAFTALIK`: kullanıcının 14.11 öneri duraklatması (`ventures_proposals_paused`, 21.11'e kadar);
  - `RTM-OGRENME-ISLE`'nin 13.11 anahtarlı koşuları: görevleri 4 gün gecikmeyle bitmiş, çift işleme yok (görev kümeleri ayrık).

## Karar
1. **Eksiklik kodla tespit edilir** (`domains/core/autonomy.detect`): kendi kayıtlarından, modelin öz bildirimine dayanmadan. İlk iş türü: `oneri_kuyrugu`.
2. **Karar kaydı:** `focus.add_decision` (seçenekler, seçilen, neden, varsayımlar, beklenen ölçüt, 1 gün gözden geçirme). Açık karar varken ya da kapanıştan sonraki 6 saat içinde aynı tür için yeni karar açılmaz; karar kimliği başlık + gün özeti olduğundan pratikte günde en çok bir karar.
3. **Görev olağan yoldan açılır:**
   - ritim `RTM-OTONOMI` (üreteç `otonomi`) görevi pulse'a yazar; hedef kuralı, izin, pay/limit (`_claim_blocked`) ve Model Gateway denetimleri aynen geçerli;
   - etki yalnızca `model_call`; dış iletişim yok;
   - veri sınıfı CONFIDENTIAL (öneriler kullanıcı fikirlerini içeren demetten türedi) → yalnızca adı yazılı sağlayıcı.
4. **Kod doğrular, yalnızca güvenli işaret uygular** (`autonomy.apply`, ritim `RTM-OTONOMI-ISLE`):
   - Modelin önerebileceği etiketler: `KALSIN`, `YINELENEN`, `SURESI_DOLDU`, `KULLANICI_BEKLIYOR`, `GELISTIRICI_BEKLIYOR`.
   - Kod reddeder (görev tamamlanmadıysa hiç işaret uygulanmaz):
     - koşu başına 6, toplamda 12 işaret sınırını aşan;
     - kayıtta kullanıcı ihtiyacı yazılı olmayan "kullanıcı bekliyor";
     - bilinmeyen kimlik;
     - kabul, ret ya da "yapıldı" (bunlar yalnızca kullanıcının);
     - asıl önerisi geçersiz olan "yinelenen";
     - 7 günden genç "süresi doldu";
     - nedensiz işaret.
5. **Yaşam döngüsü göçsüz:**
   - `status` ONERI kalır; kayda `yasam` işareti ve `yasam_gecmisi` eklenir, ve denetim kaydına yazılır.
   - İşaretli öneri silinmez, listede görünür, kullanıcı yine kabul ya da reddedebilir.
   - `clear_lifecycle` işareti geri alır; geçmiş kalır.
   - `open_count`, işaretlileri saymaz.
6. **Sonuç, ders, sonraki karar:** kod tarafından görev kayıtlarından yazılır.
   - Kuyruk öncesi/sonrası, uygulanan ve reddedilen işaretler.
   - Ders, modelin kural ihlallerini kaydeder.
   - Sonraki karar ölçüte göre seçilir: kuyruk açıldıysa "olağan öz değerlendirmeye dön", açılmadıysa "kullanıcı karar paketine taşı".
   - Bir sonraki öz değerlendirme bu kararları kanıt satırı olarak görür (`focus.evidence_lines`).
7. İşleyici ritimler işledikleri görev kimliklerini `rhythm_runs.task_ids_json`'a yazar.

## MBS-003A.2 — kararları yürütme sınıflarına ayırma (eklendi 17.11.2026)
1. **Kaynak.** Son 3 odak kaydının işleri `;` ve "ardından/sonra" ile parçalara ayrılır. Odak kaydı serbest metindir ve yetki doğurmaz (ADR-109 korunur).
2. **Sınıfı kod verir** (`autonomy.classify`). Model ipucu yalnızca daha temkinli yöne çekebilir. Öncelik: **C > B > A**.
   - **C — kullanıcı yetkisi:** kullanıcı varlığı/onayı, izin, harcama, dış ileti, yayın, müşteri verisi, sözleşme. Karar paketine gider (`meta.otonomi_isleri` içindeki açık C işleri; `autonomy.decision_packet`). Panelde gösterim sonraki adım; `close_item` ile kapanır. Açıkken listeden düşmez; görev olmaz.
   - **B — geliştirici:**
     - çekirdek kod, Gateway, pulse, ritim, kota, göç;
     - ya da tanımlı yürütme şablonu olmayan iş.
     - Kayıtta şunlar bulunur: kök neden, önerilen çözüm, kabul ölçütü, bağımlılık (atıf yapılan GEL- önerisinden). Bilgi yoksa `eksik` işaretlenir.
     - Aynı öneriye bağlı iş tek kayıttır.
   - **A — MENTIS:** yalnızca kodda tanımlı bir şablon varsa ve ön koşulları sağlanıyorsa.
     - İlk şablon `ticari_dogrulama`.
     - Ön koşullar: anılan girişim durdurulmamış olmalı; soru PUBLIC olmalı (`research.leaks` ve kişisel veri denetimi); etki yalnızca model çağrısı.
     - **Web'e giden içerik sınırı (MBS-004 §6, MBS-005 §2 ile değişti):**
       - MBS-004'teki "özetin ilk cümlesi" yaklaşımı geri alındı: serbest metin tek başına güvence değildir.
       - Soru yalnız girişim kaydının izinli yapılandırılmış alanlarından üretilir: `name` (kısa hizmet tanımı; baştaki "Etiket:" proje/marka adı atılır) ve `recurring`. Özet, engeller, notlar, varsayımlar ve kanıt bağlantıları hiç okunmaz (`autonomy.ALLOWED_FIELDS`).
       - Giden metin bir **sınıf düşürme ön denetiminden** geçer (`autonomy.guardian_egress`). Soru iç kayıttan türediği için INTERNAL kökenli sayılır; ancak bu denetimi geçerse PUBLIC araştırma görevine girer (web araştırma sağlayıcısı yalnız PUBLIC kabul eder; Model Gateway orada kendi kurallarını ayrıca uygular). Denetim: kabul edilmiş veri çıkış matrisinde `INTERNAL × fetch_query` kuralı; matris yoksa ya da kural `ALLOW`/`NO_PERSONAL_DATA` değilse gönderilmez (fail closed). Ayrıca kişisel veri örüntüsü, `ops/arastirma/ozel-terimler.yaml` ve kayıtlardaki proje/marka etiketleri. Engel varsa iş ENGELLİ olur, neden kaydedilir.
       - Ad alanında iç durum işareti (durdurma, teslim modülü, kayıt kimliği…) varsa soru üretilmez.
       - Kullanıcı kimliği, özel proje özetleri, şirket içi veriler ve erişim bilgileri bu yoldan dışarı çıkmaz. Otonomi onayı bu sınırın dışında bir veri aktarımına izin vermez.
       - Canlı 8 girişimde (salt-okuma, 17.11.2026): 8'i de etiketsiz hizmet tanımı üretti ve Guardian denetiminden geçti; "HUMAN:" ve "Gladsheim Studio:" etiketleri soruya girmedi.
       - Sınır: örüntü ve listeye dayalı denetim her özel adı yakalamaz; `name` alanını yazan model ona özel ad koyarsa yalnız etiket biçimindeyse ya da listedeyse yakalanır `[DOĞRULANACAK]`.
     - Bir maddede birden çok girişim anılırsa her biri ayrı iştir.
3. **Seçim.** En değerli A işi: en çok odakta geçen, odakta en üst sırada olan. Görevde ticari iş varken ikincisi açılmaz. Takip kararı açık kalsa da yeni iş başlar.
4. **Yürütme.** Karar kaydı → `RTM-OTONOMI-TICARI` → VENTURES araştırma görevi (mevcut `research.learning_plan`, `claude_code_research`, PUBLIC) → pulse/izin/pay/Gateway.
5. **Kabul ölçütü kodla:**
   - Her fiyat noktasının bağlantısı raporun anlatı kısmında geçmeli; JSON'a yazmak yetmez.
   - Gerekli: ≥ 3 kaynaklı fiyat noktası ve ≥ 3 bağımsız alan adı.
   - Para birimleri kurla dönüştürülmez (kur doğrulanmadı).
6. **Karar kuralı** (girişimin kendi ölçütleri değişmez, aşaması değiştirilmez):

   | Durum | Karar |
   |---|---|
   | Ölçüt karşılandı ve ödeme kanıtı anlatıdaki bir bağlantıya dayanıyor | DEVAM (geçici: bağlantılar açılıp doğrulanmadı); sıradaki belirsizlik "neden bizden" kodla yeniden sınıflanır |
   | ≥ 3 kaynak incelendi ama hiç kaynaklı fiyat yok | DURDURMA_ONERISI → C paketi |
   | Aksi | YENI_ARASTIRMA (daraltılmış soru, yeni A işi) |
   | Görev başarısız | BAŞARISIZ; iş açık kalır |

   Model hükmü kayda geçer, kararı belirlemez.
7. **Öneri işaretlerinin güvenilirliği:**
   - YINELENEN: asıl öneriyle sözcük benzerliği ≥ 0,25 olmalı.
   - SURESI_DOLDU: son 3 odakta anılan öneriye konamaz.
   - KULLANICI_BEKLIYOR → C paketi; GELISTIRICI_BEKLIYOR → B listesi. İşaret işi gizlemez.
   - En son odakta yeniden anılan "süresi doldu" ya da "yinelenen" öneri otomatik yeniden açılır (`recheck_marks`).
8. İş listesi değişmediyse yazılmaz (I-19).

## Şartname ve ADR karşılaştırması
| Karşılaştırılan | Sonuç |
|---|---|
| ADR-109 | Korunur: sınıf ve yürütme koddadır; odak metni yalnızca girdi. |
| ADR-074 (ritim) | Yeni ritimler kullanıcı imzasıyla kaydedilir; üretilen görev ritmin hedefi ve alanında olmalı (kod bunu zaten reddeder). |
| ADR-076 / ADR-088 (öneri, yardım istekleri) | Öneri durumu yalnızca kullanıcı tarafından değişir. Karar paketi ayrı tutulur, çünkü `help_requests` 30 kayıtta eskiyi düşürür ve onay gizlenebilirdi. |
| ADR-116 / 117 / 098 | Görevler olağan pay ve limit denetiminden geçer (testli). |
| I-02, I-03 | Dış işlem yok, yetki artmaz. C sınıfı iş görev olmaz. |
| I-04 | Kanonik kayıtlara sahibinin işleviyle yazılır: öneri `selfreview`, karar `focus`; girişim kaydına yazılmaz. |
| I-19 | Tür başına günde en çok bir karar; ticari iş tek seferde bir. |
| I-23 | Risk Guardian'da kalır; sınıf yalnızca yürütme yolunu seçer. |
| I-24 | Öneri verisi CONFIDENTIAL → yalnızca adı yazılı sağlayıcı (Gateway reddi testte gözlendi); ticari soru PUBLIC. |
| I-27 | Uyumlu: araştırma teklif ya da vaat üretmez. |
| ADR-139 | **Bağımlılık:** gerçek model çağrısı içeren canlı kullanım, deney muhasebesi ve Gateway pay denetimi olmadan güvenli değildir. |

## Canlı ve sentetik sonuçlar (ayrı)
- **SENTETİK** (testler, sahte model): bütün zincirler uçtan uca geçti. Bu, modelin araştırma kalitesinin kanıtı değildir.
- **CANLI KOPYA** (17.11, canlı kayıtların salt-okuma kopyası, model çağrısı yok):
  - Son 3 odaktan 5 iş çıktı:
    - A: SUREKLI-TEST, GLADSHEIM;
    - B: GEL-IZIN-ONUCUS, GEL-RITIM-ONAR;
    - C: "Kullanıcıdan 3 varlığını alıp 'neden bizden' alanını doldurmak".
  - Seçilen: VEN-SUREKLI-TEST (3 odakta, ilk sırada). Karar ve görev oluştu.
- **CANLI GERÇEK ARAŞTIRMA:** BLOCKED (ADR-139 yok; çağrı canlı defter dışında kalırdı).

## Sınırlar
- Ölçüt "kuyruk açıldı"dır; gözden geçirmenin DOĞRU olduğu ölçülmez. İşaretler geri alınabilir ve kullanıcı görür.
- Canlı belirti (odak işleri göreve dönüşmüyor) bu dilimle DEĞİŞMEDİ; yürütücü sınıflandırması sonraki dilim.
- Tek iş türü. Odak işlerini yürütücü sınıfına (sistem / kullanıcı / geliştirici) göre ayıran ikinci tür sonraki adım.
- Model kalitesi ölçülmedi: uçtan uca test sahte modelle.
- Gerçek Claude çağrısı, ADR-139 (deney muhasebesi) olmadan canlı defter dışında kalacağı için yapılmadı.

## Kabul testleri (`tests/test_otonomi.py`, 8 test, geçti; ilgili 133 test geçti)
- Eksiklik → tek karar + tek görev; yeni dönemde tekrar yok.
- Eksiklik yokken iş yok.
- Görev, Claude payı 0 iken alınmaz; pay açılınca alınır.
- Kod yalnızca güvenli işaretleri uygular:
  - KABUL, genç "süresi doldu" ve bilinmeyen kimlik reddedilir;
  - durumlar ONERI kalır, hiçbir kayıt silinmez;
  - karar sonuç ve dersle kapanır;
  - sonraki karar yazılır;
  - kuyruk açılır ve yeni öneri kaydedilebilir;
  - tekrar işleme yan etki üretmez;
  - işaret geri alınabilir.
- Görev tamamlanmadıysa çıktı olsa bile hiçbir işaret uygulanmaz. Model 12 öneriyi birden işaretlemeye kalkarsa koşu başına 6 sınırı ve "kullanıcı ihtiyacı yazılı" kuralı onu durdurur; model metni denetim kaydına girmez.
- Başarısız görev kararı "BAŞARISIZ" kapatır, sonraki kararı "kullanıcı paketi" yapar, soğuma süresini uygular.
- **Uçtan uca (ayrı süreçler):** `serve` kimse görev açmadan ritmi çalıştırır. Sonra sırayla: pulse → işçi → Model Gateway (izinli, adlı sağlayıcı, CONFIDENTIAL) → kod doğrulaması → kuyruk 12→8 → karar kapanır → sonraki karar. Tek model çağrısı, tek görev.
  - Geliştirme sırasında Gateway, adı yazılı olmayan sağlayıcıya CONFIDENTIAL veri göndermeyi reddetti. Döngü bunu "BAŞARISIZ" sonuç ve dersle kaydetti; başarısızlık yolu da gerçek yolda sınandı.
