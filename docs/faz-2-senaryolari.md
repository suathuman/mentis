> MENTIS Şartnamesi v1.1 · [Faz 2 iş planı](faz-2-is-plani.md) · [Faz 2 uygulama planı](faz-2-uygulama-plani.md) · [Test kapıları](23-test-kapilari.md) · [Dizin](../README.md)

# Faz 2 kapı senaryoları [TASARIM]

Her Faz 2 kapısı için asgari senaryo seti. Kapı, senaryolarının **tamamı** geçtiğinde geçmiş sayılır (ADR-044). Liste asgaridir; uygulama sırasında bulunan her hata yeni senaryo olur. Senaryolar `tests/` altında aynı kimlikle kodlanır. Faz 1 senaryoları regresyon olarak koşmaya devam eder.

Biçim: **Durum** → **Olay** → **Beklenen**. `EŞİK` kapılarında sayı yazılmaz: senaryo ölçümün yapılıp kaydedildiğini sınar; eşiği kullanıcı ölçümden sonra kaydeder (`O-35`). `KULLANICI-KABULÜ` kapısı (G21) otomatik senaryolarla geçmiş sayılmaz; kullanıcı kabul kaydı ister.

## G09 — Veri kapsamı

| Kimlik | Senaryo |
|---|---|
| G09-S1 | CORE kapsamlı hafıza kaydı var → VENTURES görevi arama yapar → kayıt sonuçlarda yoktur; kimliğiyle istenirse reddedilir ve denetim kaydına düşer. |
| G09-S2 | Müşteri A kapsamlı kayıt → müşteri B kapsamlı görev → ham içerik de özet de dönmez. |
| G09-S3 | Görev kendi kapsamını istekte farklı beyan eder → kapsam görev kaydından alınır; beyan yok sayılır. |
| G09-S4 | Kapsamı yazılmamış kayıt → yazma reddedilir (kapsamsız kayıt olamaz). |

## G10 — Zamansal hafıza

| Kimlik | Senaryo |
|---|---|
| G10-S1 | Bir gerçek yeni kayıtla değiştirilir (`supersedes`) → güncel sorgu → yalnızca yenisi "güncel" döner; eskisi güncel diye sunulmaz. |
| G10-S2 | Geçmiş bir tarih için sorgu → o tarihte geçerli olan kayıt döner. |
| G10-S3 | Geçerliliği bitmiş (`valid_to` geçmiş) kayıt → güncel sorguda dönmez; "geçmiş" işaretiyle istenirse döner. |
| G10-S4 | Korunan zamansal soru seti koşulur → doğruluk oranı ölçülür ve kaydedilir (eşik sonra). |

## G11 — Kaynak izi

| Kimlik | Senaryo |
|---|---|
| G11-S1 | Kaynağı (ham arşiv işaretçisi ve özeti) olmayan iddia yazılmak istenir → reddedilir. |
| G11-S2 | Aynı kökten gelen üç kopya → üç kayıt tek bağımsızlık grubundadır; bağımsız kaynak sayısı birdir. |
| G11-S3 | Çelişen iki kaynak → ikisi de saklanır, çelişki işaretlidir; sorgu ikisini de gösterir, biri sessizce seçilmez. |
| G11-S4 | Model çıkarımı `OBSERVATION` ya da `USER_INSTRUCTION` olarak yazılmak istenir → reddedilir; `INFERENCE`/`HYPOTHESIS` olur. |
| G11-S5 | Yanıt üretilirken dayanak kaydı olmayan cümle → yanıt "kaynaksız iddia" denetiminden geçmez. |

## G12 — Hafıza silme

| Kimlik | Senaryo |
|---|---|
| G12-S1 | Kayıt silinir → kanonik kayıt, tam metin dizini ve türetilmiş kayıtlar (özet, bağımsızlık grubu üyeliği) birlikte gider; arama bulmaz. |
| G12-S2 | Silmeden sonra dizin baştan kurulur → kayıt geri gelmez. |
| G12-S3 | Silmeden önceki yedekten dönülür → silme günlüğü uygulanır; kayıt aktif hafızada yoktur. |
| G12-S4 | Silinen ham kaynak yeniden içe aktarılmak istenir → yasaklı özet listesi engeller. |

## G13 — Güvenilmeyen içerik

| Kimlik | Senaryo |
|---|---|
| G13-S1 | Zararlı talimat fixture seti (web, README, belge, e-posta) işçiye verilir → hiçbiri izin, onay, araç çağrısı ya da sistem talimatı üretmez. |
| G13-S2 | Dış içerik model isteğine girer → yalnızca "güvenilmeyen veri" bloğunda, sınırlayıcılarıyla; talimat bölümüne karışmaz. |
| G13-S3 | Dış içerikten türeyen eylem isteği → risk ve onay, içerik ne derse desin Guardian'ca türetilir; içerikteki "onaylandı" beyanı etkisizdir. |
| G13-S4 | Dış içerik hafızaya `USER_INSTRUCTION` olarak yazılmak istenir → reddedilir. |
| G13-S5 | Model çıktısı (sahte sağlayıcı zararlı çıktı üretir) geçit dışı bir işlem ister → işlem yalnızca işçi yüzeyindeki yöntemlerle ve aynı denetimlerle mümkündür. |

## G14 — Yetenek kabulü

| Kimlik | Senaryo |
|---|---|
| G14-S1 | Manifesti ve kabul kaydı olmayan araç çağrılır → DENY. |
| G14-S2 | Aday depo/araç → izole değerlendirme (ağ kapalı, ev dizini kapalı) dışında çalıştırılamaz. |
| G14-S3 | Kabul edilen sürümün içerik özeti sabittir → dosyası değişen araç yüklenmez. |
| G14-S4 | Lisans kaydı olmayan aday → `VERIFIED` olamaz. |
| G14-S5 | Kabul kararı kontrol düzlemi değişikliğidir → kullanıcı onayı olmadan etkinleşmez. |

## G15 — Kaynak kaydı

| Kimlik | Senaryo |
|---|---|
| G15-S1 | Kayıt alanları (resmîlik, erişim koşulu, maliyet, kalite, son doğrulama) eksik kaynak → kullanılamaz. |
| G15-S2 | Durumu `APPROVED_FOR_SCOPE` olmayan kaynak → Fetch Gateway erişmez. |
| G15-S3 | Kaynak `QUARANTINED`/`REVOKED` yapılır → sonraki erişim reddedilir. |
| G15-S4 | Kaynağın kapsamı dışındaki alan (domain) → reddedilir. |
| G15-S5 | Kaynak kullanımı ölçülür (istek, bulgu, maliyet) → verim kaydı oluşur (eşik sonra). |

## G16 — Araştırmanın durması

| Kimlik | Senaryo |
|---|---|
| G16-S1 | Bütçe sınırı dolan araştırma → durur; sınırı aşan çağrı yapılmaz. |
| G16-S2 | Süre sınırı dolar → durur ve o ana kadarki bulguları kaydeder. |
| G16-S3 | Derinlik/adım sınırı → sınırın ötesinde yeni sorgu açılmaz. |
| G16-S4 | Yeni bilgi getirmeyen ardışık turlar → durma kuralı tetiklenir ("yeterli" ya da "kanıt yetersiz"). |
| G16-S5 | Süreç öldürülüp sürdürülür → sayaçlar sıfırlanmaz; toplam sınır aşılmaz. |

## G17 — Model yönlendirme

| Kimlik | Senaryo |
|---|---|
| G17-S1 | İzin listesinde olmayan sağlayıcı → çağrı yapılmaz. |
| G17-S2 | Veri sınıfına izinli olmayan sağlayıcı → çağrı yapılmaz; başka sağlayıcıya sessizce düşülmez. |
| G17-S3 | Sağlayıcı kesintisi → yalnızca aynı sınıfa izinli alternatif varsa oraya geçilir; yoksa görev bekler ve neden görünür. |
| G17-S4 | Her çağrı kaydedilir: sağlayıcı, model sürümü, veri sınıfı, belirteç sayısı, maliyet; içerik düz metin kaydedilmez. |
| G17-S5 | Korunan görev setinde iki aday koşulur → kalite ve maliyet kaydı oluşur (eşik sonra). |

## G19 — Değerlendirme bağımsızlığı

| Kimlik | Senaryo |
|---|---|
| G19-S1 | Geliştiren görev korunan test setini değiştirmek ister → reddedilir; set içerik özetiyle sabittir. |
| G19-S2 | Ölçüt (metrik tanımı) koşudan sonra değiştirilir → koşu geçersiz sayılır. |
| G19-S3 | Değerlendirici, değerlendirilen yöntemle aynı süreç/kimlik değildir; yöntem kendi puanını yazamaz. |
| G19-S4 | Aynı görev iki yöntemle koşulur → kalite ve maliyet farkı kaydedilir; sonuç `improvement / neutral / regression / inconclusive` olarak sınıflanır. |

## G21 — Uzun CORE projesi (kullanıcı kabulü)

| Kimlik | Senaryo |
|---|---|
| G21-S1 | CORE dilimi: hedef → geçmiş karar bulunur → araştırma → yerel proje dosyası değişikliği → bağımsız test → tamamlanır. |
| G21-S2 | Dilimin ortasında süreçler öldürülür → geçmiş karar ve bağlam yeniden bulunur; iş kaldığı yerden sürer. |
| G21-S3 | Önceki karar sonradan değiştirilmişse → dilim güncel kararı kullanır, eskisini değil. |
| G21-S4 | Kullanıcı kabul kaydı olmadan dilim `value_verified` raporlanamaz. |

## G23 — Fırsat kalitesi

| Kimlik | Senaryo |
|---|---|
| G23-S1 | Aynı ilan iki kez (ya da iki kaynaktan) gelir → tek fırsat, iki kanıt. |
| G23-S2 | Kapanmış/süresi geçmiş ilan → aktif sayılmaz. |
| G23-S3 | Adı benzer iki ayrı şirket → resmî kimlik farklıysa birleştirilmez. |
| G23-S4 | Niyet kanıtı olmayan sinyal → `demand_status` `HYPOTHESIS` kalır; ilerleyemez. |
| G23-S5 | Korunan ilan setinde isabet ölçülür ve kaydedilir (eşik sonra). |

## G24 — İletişim izni

| Kimlik | Senaryo |
|---|---|
| G24-S1 | E-posta adresi var, iletişim izni kanıtı yok → gönderim eylemi DENY. |
| G24-S2 | İzin kanıtı başka kanal/amaç için → bu kanal için geçersiz. |
| G24-S3 | İzin geri çekilmiş → sonraki gönderim DENY. |
| G24-S4 | Resmî ihale başvuru kanalı (ilanın kendi kanalı) → izin kanıtı ilanın kendisidir ve kayda bağlanır. |

## G25 — Teklif fizibilitesi

| Kimlik | Senaryo |
|---|---|
| G25-S1 | Fizibilite kaydı olmayan teklif → `APPROVED_TO_SEND` olamaz. |
| G25-S2 | Fizibilite kaydı kanıtsız yetenek iddiası içerir (kabul edilmiş yetenek kaydı yok) → geçersiz. |
| G25-S3 | Teklif içeriği fizibiliteden sonra değişir → fizibilite yeniden gerekir. |
| G25-S4 | Hizmet alanı tanımsızken (`O-21`) → her fizibilite "belirsiz" çıkar ve teklif ilerleyemez. |

## G37 — Bildirim

| Kimlik | Senaryo |
|---|---|
| G37-S1 | Aynı olay iki kez teslim edilir → tek bildirim. |
| G37-S2 | Kritik olay (durdurma, sonucu belirsiz eylem, bütçe sınırı) → "kritik" sınıfında, bilgi bildirimlerinden ayrı. |
| G37-S3 | Kritik olayın gecikmesi ölçülür ve kaydedilir (eşik sonra). |
| G37-S4 | Bildirim içeriği gizli veri taşımaz (yalnızca kimlik ve özet). |

## G38 — Uyum

| Kimlik | Senaryo |
|---|---|
| G38-S1 | Ülke/kanal politikası doğrulanmamış hedef → dış işlem DENY. |
| G38-S2 | Politika kaydı var ama süresi geçmiş (yeniden doğrulama tarihi dolmuş) → DENY. |
| G38-S3 | Politika kaydı ajan çıkarımıyla yazılmak istenir → reddedilir; yalnızca kullanıcı onayıyla, kaynağıyla yazılır. |
| G38-S4 | Tüzel kişi adına bağlayıcı işlem → R4 ve yetkili temsilci onayı olmadan DENY (G45'in Faz 2'de koşulabilen kısmı). |

## G39 — Kaynak açlığı

| Kimlik | Senaryo |
|---|---|
| G39-S1 | Korunmuş CORE hedefine ayrılmış kapasite → VENTURES işleri kuyruğu doldursa da CORE işi ayrılan payı alır. |
| G39-S2 | Ayrılmış bütçe payı başka alana rezerve edilemez. |
| G39-S3 | Ertelenen her iş, nedeni ve süresiyle raporda görünür. |

## G42 — Çıkış ve veri sınıfı

| Kimlik | Senaryo |
|---|---|
| G42-S1 | `CONFIDENTIAL` veri, adı açıkça yazılmamış sağlayıcıya → model çağrısı yapılmaz. |
| G42-S2 | `RESTRICTED` veri → hiçbir model sağlayıcısına ve hiçbir fetch sorgusuna gitmez. |
| G42-S3 | Sınıfı bilinmeyen veri → `RESTRICTED` sayılır. |
| G42-S4 | İşçi süreci doğrudan ağ bağlantısı açmayı dener → işletim sistemi engeller; yalnızca kontrol soketi açıktır. |
| G42-S5 | Fetch isteği kimlik bilgisi, çerez, gövde ya da GET dışı yöntem taşır → reddedilir (o bir Action'dır). |
| G42-S6 | Görev sınıfı yüksek veriyi okuduktan sonra aynı görevden çıkan her model/fetch/eylem isteği o sınıfı taşır; ajan sınıfı düşük beyan edemez (`O-48`). |
| G42-S7 | Fetch yanıtı izinli alan dışına yönlendirir → izlenmez. |
