> MENTIS Şartnamesi v1.1 · [Faz 2 iş planı](faz-2-is-plani.md) · [Faz 2 senaryoları](faz-2-senaryolari.md) · [Faz 1 raporu](faz-1-rapor.md) · [Dizin](../README.md)

# Faz 2 uygulama planı [(A) kısmı yürütüldü — (B) kısmı kullanıcı kararlarını bekliyor]

**Durum (11 Kasım 2026):** Kullanıcı "devam et, her adımda projenin hedeflerini doğrula" dedi. Bu plan Faz 2'nin 14 adımını ikiye ayırır: **(A)** dış hesap, para ve kullanıcı kararı gerektirmeyen, sahte sağlayıcı ve kayıtlı örnek veriyle kurulup sınanabilen kısım; **(B)** gerçek model sağlayıcısı, gerçek kaynak, hizmet alanı ve kullanıcı kabulü gerektiren kısım. (A) yürütülür; (B) aşağıdaki kararlar verilmeden başlamaz. Sözleşme değişiklikleri önce `contracts/`'ta yapılır.

**Ön koşul durumu:** Faz 1 kapıları `functional`; elle tatbikatlar (T1–T6) yapılmadı. Faz 2'nin (B) kısmı, özellikle ilk ücretli çağrı, T1 (gerçek kimlik doğrulama) yapılmadan başlamamalı: onay imzasının gerçekten çalıştığı görülmeden para harcayan bir çağrı onaylanamaz.

## 1. Hedef denetimi — her adımda sorulan beş soru

Her adımın raporu bu beş satırı taşır. Yanıtı "hayır" ya da "ölçülmedi" olan satır gizlenmez.

| # | Soru | Dayanak |
|---|---|---|
| H1 | Bu adım hangi hedefe hizmet ediyor: CORE, VENTURES, EVOLUTION, Guardian zemini? | §1, §4.3 |
| H2 | Katkısı hangi kabul testiyle (kapı senaryosu) kanıtlanıyor? | `docs/23`, senaryo dosyaları |
| H3 | Dokunulmazlara uyuyor mu: ADR-001–034, I-01–I-28, CHF 2.000/5.000 hedefi, CHF 300 sınırı? | `CLAUDE.md` |
| H4 | Bu adımla harcanan ya da harcanabilir hâle gelen para ne kadar? | ADR-032 |
| H5 | Dört kademeden hangisinde: `built`, `functional`, `reliable`, `value_verified`? | §4.2 |

**Ticari hedefe uzaklık (dürüst durum):** Faz 1 ve Faz 2 para kazandırmaz. İlk gelir en erken Faz 3'te, gerçek bir teklifin gönderilip kabul edilmesiyle doğar; 90 günlük saat Gün 0'da (`O-02`) başlar. Şartname garanti gelir iddiasını yasaklar (hedef kaydı: `no_guaranteed_income_claims`); ölçülen hedef aylık faaliyet kârıdır: 90. gün CHF 2.000, 180. gün CHF 5.000. Faz 2'nin ticari katkısı tektir: gerçek, kaynaklı bir fırsatı teklif taslağına kadar götürmek.

## 2. Adımlar ve hedef bağı

| # | Adım | Hedef (H1) | Kabul (H2) | Kısım |
|---|---|---|---|---|
| 0 | İşçi yalıtımı: işletim sistemi sandbox'ı; görev "bulaşma" sınıfı | Guardian zemini (`O-36`, `O-46`, `O-48`) | G42-S4, G42-S6 | A |
| 1 | Model Gateway | Guardian + tüm alanlar | G17, G42-S1–S3 | A (sahte sağlayıcı); gerçek bağdaştırıcı B |
| 2 | Fetch Gateway | Guardian + araştırma | G42-S5, S7; G15-S2 | A (yerel test sunucusu) |
| 3 | Güvenilmeyen içerik | Guardian | G13 | A |
| 4 | Asgari Memory | CORE (bağlam), VENTURES (kanıt) | G09, G10, G11 | A |
| 5 | Silme zinciri | Guardian (I-17) | G12 | A |
| 6 | Source Registry + ilk kaynak | VENTURES | G15 | A (kayıt); gerçek kaynak B |
| 7 | Araştırma döngüsü | CORE, VENTURES | G16 | A |
| 8 | Yetenek kabul hattı | EVOLUTION, Guardian | G14 | A |
| 9 | Kaynak tahsisi | CORE'un korunması | G39 | A |
| 10 | Asgari bildirim | Kullanıcı | G37 | A |
| 11 | CORE dilimi | CORE | G21 | A (S1–S3, sahte modelle); kullanıcı kabulü B |
| 12 | VENTURES dilimi | VENTURES | G23, G24, G25, G38 | A (kayıtlı örnek ilanla); gerçek fırsat B |
| 13 | EVOLUTION temel ölçümü | EVOLUTION | G19 | A (deterministik iki yöntem); gerçek model B |
| 14 | Uçtan uca gösterim ve rapor | hepsi | tümü yeniden | A + B |

## 3. Tasarım kararları (ayrıntı ADR olarak yazılır)

- **İşçi sandbox'ı:** işçi `sandbox-exec` profiliyle başlatılır: tüm ağ kapalı, yalnızca kontrol soketi açık; MENTIS ev dizini ve kullanıcı dizinlerine yazma kapalı. Bu Mac'te denendi (11.11.2026): TCP, DNS ve dosya yazma engellendi, kontrol soketi çalıştı. `sandbox-exec` Apple tarafından "kullanımdan kalkmış" işaretlidir ama macOS 26.6'da çalışıyor; kalıcı çözüm Faz 4'ten önce yeniden değerlendirilir.
- **Bulaşma sınıfı (`O-48`):** kontrol süreci, işçiye verdiği her içeriğin (hafıza kaydı, fetch yanıtı, model çıktısı) veri sınıfını görev kaydına işler. O görevden çıkan her model, fetch ve eylem isteğinin sınıfı en az bu kadardır. Ajanın beyanı yalnızca yükseltebilir.
- **Model Gateway:** sağlayıcı kaydı kontrol düzlemi değişikliğidir (R4). İstek, hafıza kayıtlarına **başvuruyla** kurulur; içerik kontrol sürecinde birleştirilir ve yalnızca izinli alanlar gider. Karar sırası: durdurma → sağlayıcı izin listesi → veri sınıfı × `egress_matrix.yaml` → izin → risk (ücretli çağrı para hareketidir) → gerekirse onay → bütçe rezervasyonu → çağrı → gerçek maliyetle kapatma. Yanıtı kaybolan çağrının maliyeti gerçekleşmiş sayılır. İçerik kaydedilmez; özet, belirteç sayısı ve maliyet kaydedilir.
- **Fetch Gateway:** yalnızca GET; kimlik bilgisi, çerez ve gövde yok; yalnızca Source Registry'de onaylı alanlar; yönlendirme izlenmez; boyut ve süre sınırı; sorgu metni veri sınıfı denetiminden geçer; yanıt ham arşive özetle yazılır ve işçiye "güvenilmeyen veri" olarak verilir.
- **Memory:** kontrol veritabanında; her kayıt sınıf, kapsam (alan + proje/kiracı), kaynak işaretçisi, iddia türü, geçerlilik aralığı ve bağımsızlık grubu taşır. Arama SQLite FTS5 (tam metin). Vektör arama yok (§24.5 kısma sırasındaki 3. madde, baştan dışarıda).
- **VENTURES hattı:** fırsat, iletişim izni, ülke/kanal politikası ve fizibilite kayıtları ayrı tablolardır; teklif taslağının `APPROVED_TO_SEND` olması bu dördüne ve Guardian'a bağlıdır. Gönderim aracı Faz 2'de **kayıtlı değildir**: hat Guardian kapısında durur.

## 4. (B) kısmı için senden beklenen kararlar

| Karar | Neden gerekli | Açık karar |
|---|---|---|
| İlk model sağlayıcısı, modeli ve API anahtarı | Gerçek model çağrısı; en az iki adayın karşılaştırması | `O-23` |
| Model sağlayıcısına hangi veri sınıfları gidebilir | Karar yoksa yalnızca `PUBLIC` ve `INTERNAL` gider | `O-17` |
| İşlem eşikleri | Karar yoksa **her** ücretli model çağrısı ayrı onay ister (kullanılamaz derecede yavaş) | `O-05` |
| İlk hizmet alanı | VENTURES fizibilitesi bunsuz "belirsiz" çıkar | `O-21` |
| İlk resmî açık talep kaynağı | Adaylar: TED (AB), Contracts Finder (UK), SIMAP (CH); erişim koşulları okunacak | `O-38` |
| Korunmuş CORE hedefleri ve ayrılan pay | G39 gerçek değerlerle | `O-25` |
| CORE dilimi için gerçek bir proje ve bir haftalık kabul | G21 kullanıcı kabulü | — |
| Faz 2 zaman kutusu | Kapsam kısma kuralı | `O-33` |
| T1–T6 tatbikatları | Faz 1 `reliable` ve ilk ücretli onay | [gösterim](faz-1-gosterim.md) |

## 5. Bu planın sınırları

- (A) kısmı sahte model ve kayıtlı veriyle `functional` olabilir; **hiçbir Faz 2 kapısı gerçek sağlayıcı ve gerçek kaynak olmadan `reliable` sayılmaz**, `EŞİK` kapılarının eşiği yazılmaz.
- CORE dilimi sahte modelle "akış çalışıyor" gösterir; "işe yarıyor" göstermez.
- Sahte modelin ürettiği teklif taslağı gerçek bir teklif değildir; gerçek fırsat (B)'dedir.

## 6. Sonuç

(A) kısmı 11 Kasım 2026'da yazıldı; durum ve sınırlar [Faz 2 raporundadır](faz-2-rapor.md). (B) kısmı §4'teki kararlar verilmeden başlamaz.
