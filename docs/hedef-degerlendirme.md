> MENTIS Şartnamesi v1.1 · [Faz 1 raporu](faz-1-rapor.md) · [Faz 2 raporu](faz-2-rapor.md) · [Yol haritası](24-yol-haritasi.md) · [Dizin](../README.md)

# Hedef değerlendirmesi — yapılanların denetimi ve planın güncellenmesi (11 Kasım 2026)

Kullanıcı talimatı: "şu ana kadar yaptığın parçaları kontrol edip değerlendir, en iyi olduğundan emin ol; her adımda planlara uyduğundan emin ol, gerekirse planları geliştir; Touch ID'ye gerek yok; tüm dijital ayak izimi topla." Bu belge o denetimin sonucudur.

## 1. Bu turda yapılan denetim ve düzeltmeler

| Denetim | Sonuç |
|---|---|
| Faz 2 kodunun bağımsız (ajan) incelemesi | 11 doğrulanmış + 8 olası hata. Hepsi düzeltildi ya da açık karara bağlandı; 18 regresyon testi (`tests/test_review2_fixes.py`). En ciddileri: negatif belirteç sınırıyla ücretli model çağrısının onaysız ve maliyetsiz geçmesi; ajanın başka projedeki kullanıcı talimatını geçersiz kılabilmesi; dış iletişim kapısının gerçek hedefi denetlememesi; sahte kanıtla fırsatın "niyet kanıtlı" olması |
| Tam regresyon | 398 test; her adımdan sonra koşuldu (commit kancası reddederse commit olmaz) |
| Gerçek donanım imzası | Kimlik doğrulamasız Secure Enclave anahtarıyla gerçek imza üretildi ve doğrulandı |
| Gerçek kurulum | `~/Library/Application Support/MENTIS`: özerk kip, gerçek anahtar zinciri, gerçek kontrol değişiklikleri, SSD'ye gerçek şifreli yedek |
| Gerçek model | Claude Opus 5.5 ile uçtan uca bir görev: sandbox'taki işçi → Model Gateway → izin, veri sınıfı, bütçe → yanıt → `COMPLETED`; bütçeye 1 rappen yazıldı |

## 2. Parça parça değerlendirme

> **Not (11.11.2026 akşamı):** §2, §3 ve §6 günün ilk denetimindeki durumu gösterir. Sonradan değişenler §4.x altındadır; güncel uyum durumu §4.12'dedir. Çelişki varsa §4.12 geçerlidir.

Ölçüt: hedefe hizmet ediyor mu, sınandığı şey gerçek mi, bilinen zayıflığı ne.

| Parça | Değerlendirme | En zayıf yeri |
|---|---|---|
| Görev dayanıklılığı, idempotency, outbox | **Sağlam.** 24 çökme noktasında gerçek süreç öldürme | Gerçek uyku/uyanma denenmedi |
| Guardian: izin, risk, onay bağlama, bütçe, durdurma | **Sağlam.** İki bağımsız inceleme; onaysız etki yolu bulunamadı | Özerk kipte koruma izinlerin darlığına bağlı (ADR-058) |
| İşçi sandbox'ı ve veri sınıfı takibi | **Sağlam**, gerçek işletim sistemi kısıtıyla sınandı | `sandbox-exec` kullanımdan kalkmış işaretli |
| Yedek, kurtarma, silme günlüğü | **Yeterli.** Gerçek SSD'ye gerçek yedek alındı | Yedek elle; site dışı kopya yok; ikinci hesapta kurtarma denenmedi |
| Model Gateway | **Yeterli.** Gerçek modelle bir çağrı çalıştı | Tek sağlayıcı; karşılaştırma yok; çıktı sınırı zorlanamıyor |
| Fetch Gateway, Source Registry | **Yeterli (kod), kanıtsız (gerçek).** Hiçbir gerçek kaynağa gidilmedi | Gerçek kaynak bağdaştırıcısı yok |
| Memory | **Yeterli, dar.** Kapsam, kaynak, zaman, silme doğru | Varlık çözümleme, özetleme, arşivden besleme yok |
| Kişisel arşiv | **Yeterli.** Yerel ayak izi şifreli arşivlendi (§4) | Bulut hesapları yok; arşiv ajanlara kapalı (`RESTRICTED`) |
| VENTURES hattı | **İskelet.** Kurallar doğru, veri sentetik | Gerçek ilan, puanlama, fiyat, gönderim, teslimat, fatura yok |
| EVOLUTION ölçümü | **İskelet.** Düzenek doğru | Gerçek görev seti ve gerçek iki yöntem yok |
| Ekran | **Dar.** Faz 1 kayıtlarını gösteriyor | Faz 2 kayıtları, bildirimler, model onayı yok |
| Yetenek kabul hattı | **Yeterli (kod).** | Gerçek üçüncü taraf deposu geçmedi; süreç içi yükleme |

## 3. Vizyona uzaklık — dürüst durum

İstenen: "İnternette yapay zekâyla para kazandıran ne varsa bu sistem hepsini kendi görüp yapabilmeli ve çok yüksek rakamlar kazandırmalı."

**Bugün olan:** bir işin yanlış, izinsiz, çift ya da bütçe dışı yapılmasını engelleyen ve çökse de kaldığı yerden süren bir yürütme zemini; gerçek bir modele bağlı; kişisel verinin şifreli kopyası. **Bugün olmayan:** para kazandıran tek bir döngü. Sistem henüz bir fırsat bulmadı, bir teklif göndermedi, bir iş teslim etmedi, bir fatura kesmedi.

Üç şeyi açık söylemek gerekir:

1. **Hiçbir sistem geliri garanti edemez**; şartnamenin kendi hedef kaydı bunu yasaklar. Ölçülen hedef 90. günde CHF 2.000, 180. günde CHF 5.000 aylık faaliyet kârıdır. "Çok yüksek rakamlar" bir hedef değil, bu ilk iki eşik geçildikten sonra ölçekleme sorusudur.
2. **"Her şeyi kendi görüp yapma" bir özellik değil, bir döngüdür:** fırsat keşfi → küçük, sınırlı deney → ölçüm → tutanı büyüt, tutmayanı kapat (§14.7). O döngünün her halkası ayrı ayrı çalışır hâle gelmeli. Halkaların çoğu yok.
3. **Zemin işinin getirisi azalıyor.** Güvenlik ve dayanıklılık tarafı iki incelemeden geçti; bundan sonra oraya harcanan her gün, geliri bir gün erteler.

## 4. Dijital ayak izi

Yerel dijital ayak izi 11.11.2026'da şifreli kişisel arşive **kopyalandı** (ADR-059). Hiçbir özgün dosya silinmedi, taşınmadı, değiştirilmedi. Arşiv: `/Volumes/MENTIS SSD/MENTIS/privat/arsiv`, sınıf `RESTRICTED`, AES-256-GCM, içerik sha256 ile tekilleştirilmiş.

| Kaynak | Taranan dosya | İçeriği alınan | Sır diye alınmayan | Çok büyük | Yalnızca bulutta | Görülen boyut (GB) |
|---|---|---|---|---|---|---|
| ev (ev dizini, Library hariç) | 121.086 | 116.651 | 43 | 17 | 4.375 | 76,54 |
| ssd-pc-daten | 235.683 | 235.674 | 3 | 6 | 0 | 45,67 |
| mail | 27.640 | 27.640 | 0 | 0 | 0 | 3,62 |
| ssd-projeler | 19.733 | 19.727 | 4 | 2 | 0 | 19,94 |
| chrome | 16.637 | 16.586 | 51 | 0 | 0 | 2,58 |
| ssd-claude | 2.083 | 2.083 | 0 | 0 | 0 | 1,76 |
| icloud | 1.989 | 1 | 0 | 1 | 1.987 | 67,72 |
| claude-uygulama | 289 | 280 | 6 | 3 | 0 | 23,01 |
| notlar | 109 | 109 | 0 | 0 | 0 | 0,05 |
| safari | 68 | 68 | 0 | 0 | 0 | 0,01 |
| mesajlar | 38 | 38 | 0 | 0 | 0 | 0,02 |
| ssd-belgeler | 19 | 19 | 0 | 0 | 0 | 0,03 |
| ssd-bilgi | 2 | 2 | 0 | 0 | 0 | 0,00 |
| takvim | 0 | 0 | 0 | 0 | 0 | 0,00 |
| **Toplam** | **425.376** | **418.878** | **107** | **29** | **6.362** | **240,94** |

"Görülen boyut" dosyaların mantıksal boyutudur (yalnızca bulutta duran ve çok büyük dosyalar dahil). Arşivde saklanan tekil içerik: **317.811 blok, 61,73 GB**. Alımdan sonra 200 rastgele blok açılıp özeti karşılaştırıldı: 200/200 doğru. Bu bir örneklemdir; tam doğrulama koşulmadı.

Bu sayıların **kapsamadıkları**:

- **Yalnızca bulutta duran 6.362 dosya** (iCloud Drive'ın neredeyse tamamı: 1.989 dosyadan 1.987'si; ev dizininde 4.375). Mac'e indirilmedikleri için içerikleri yok. İndirmeye zorlamadım: disk doldurur ve senin kararın.
- **Bulut hesapları**: Google (Gmail/Drive/Fotoğraflar/YouTube), Apple iCloud web verisi, sosyal medya, banka, WhatsApp ve benzerleri. Bunlar ancak senin başlatacağın dışa aktarımla (Google Takeout, Apple "Verilerinin kopyasını iste" vb.) gelir; dosyayı bir klasöre koyduğunda `mentis archive source` + `mentis archive ingest` ile alınır.
- **107 sır dosyası** (anahtar, `.env`, parola/çerez deposu): kuralın gereği bilerek alınmadı. **29 dosya** boyut sınırını aştı.
- **Takvim**: kaynak dizin boş çıktı (0 dosya).

Arşiv bugün yalnızca **saklanıyor**; hiçbir ajan, model çağrısı ya da görev ona erişmiyor. Arşivde başka insanların mesajları (posta, iletiler) var; bunları bir model sağlayıcıya göndermek ayrı bir karar ve çıkış matrisi kuralıdır (O-17, I-24). O karar verilmeden arşiv prompt'a girmez.

### 4.1. Arşivin dizini ve ilk kaynaklı profil (11.11.2026, ADR-062, ADR-063)

- **Yerel dizin:** 107.783 dizinlenebilir belgeden 107.013'ünün metni çıkarıldı (1.602.190 parça). 552 belge boş, 201 belge boyut sınırını aştı, 17 belge okunamadı. 30.006 parça (9.970 belgede) sır örüntüsü taşıdığı için işaretlendi; modele gidemez. OCR yok: taranmış PDF ve görsellerden metin çıkmadı.
- **Kademe:** 14 kaynaktan 5'i alıntıya açık; ev dizininde yalnızca 25 proje klasörü. Posta, iletiler, tarayıcı, uygulama verisi, eski PC verisi, indirilenler ve UZH ders malzemesi kapalı.
- **İlk koşu başarısız oldu:** izin tanımında sözleşmenin kabul etmediği bir risk tavanı vardı (yazım hatası); model çağrıları varsayılan redle durdu, veri çıkmadı. Tanım düzeltilip sözleşmeye karşı doğrulandıktan sonra ikinci koşu geçti.
- **Profil:** dört görev (hedef, yetenek, proje, iş) tamamlandı. Görev başına 40 alıntı verildi; model 92 madde üretti, kaynak göstermeyen 2'si atıldı, 90 madde hafızaya `INFERENCE` olarak yazıldı (proje 30, kısıt 15, varlık 13, yetenek 12, deneyim 8, hedef 6, tercih 6). Maliyet CHF 0,70 (liste fiyatından, üst sınır).
- **Kademe:** `functional`. `reliable` değil: tek koşu; alıntının maddeyi desteklediği makinece doğrulanmıyor; maddelerin bir kısmı kişiyi değil proje kurallarını anlatıyor; Masaüstü/Belgeler (iCloud) ve bulut hesapları yok.

### 4.2. Ek yerel kaynaklar ve bulut dışa aktarımları (11.11.2026)

- Arşive 15 yerel kaynak daha kopyalandı (hepsi yalnızca yerel): WhatsApp 45.572 dosya (22,74 GB), Telegram 8.457 (3,58 GB), Zoom 890, ChatGPT masaüstü uygulaması 495, Discord 277, Firefox 172, Spotify 99, kitaplar 43, kişiler 42, anımsatıcılar 13, takvim 12, haritalar 10, arama kaydı 4, kullanım geçmişi 3, sesli notlar 1. Altı sır dosyası alınmadı. 100 blokluk örneklem doğrulaması: 100/100.
- Bulut: Google Takeout (62 ürün) ve Claude dışa aktarımı kullanıcının tarayıcısından istendi; ChatGPT isteği parola onayında bekliyor. Hiçbiri henüz gelmedi.
- Bu yeni kaynaklar henüz dizinlenmedi.

## 4.3. İlk gerçek keşif koşusu (ADR-064)

- Kaynak: Hacker News resmî API'si, Kasım 2026 "Who is hiring?" başlığı. 280 okuma, hepsi başarılı; 273 ilan ayrıştırıldı; sözleşmeli/serbest/yarı zamanlı/danışmanlık geçen **34 ilan fırsat adayı** oldu (28'i uzaktan, 16'sında ücret anılıyor). Harcama CHF 0; model kullanılmadı.
- Beceri alanı sayımı (anahtar sözcük eşleşmesi, kaba; bir ilan birden çok alana girer): yapay zekâ/ML 23, JavaScript/web 13, arka uç 11, DevOps 9, pazarlama 8, veri 8, otomasyon 7, Python 5, mobil 2, tasarım 2. "AI" sözcüğü ilanların çoğunda geçtiği için ilk sayı şişkin olabilir.
- Sınırlar: tek kaynak, tek ay; bunlar işe alım ilanı, hizmet satın alma talebi değil; hepsi `HYPOTHESIS`. İlk iki deneme başarısız oldu: önce izin tanımı dış okumayı kapsamıyordu (varsayılan red; istek gitmedi), sonra varsayılan "Seeking freelancer" başlığının artık açılmadığı görüldü.

## 4.4. İlk değerlendirme ve ilk deney (ADR-065)

- 34 fırsat adayı değerlendirildi. Her birinde 12 boyutun en çok 6'sı için kanıt var; rekabet, marj, tekrar satılabilirlik, yenileme, pazar büyüklüğü ve sermaye boyutları "kanıt yok". Hepsinde sonuç "KARAR YOK": teslim edilebilirlik kanıtı ve uyum denetimi olmadan teklif hazırlanmaz.
- Talep haritası (ilan sayısı / profildeki kanıt sayısı): yapay zekâ-ML 23/10, JavaScript-web 13/4, arka uç 11/1, DevOps 9/1, pazarlama 8/11, veri 8/10, otomasyon 7/5, tasarım 2/16, Python 5/0, mobil 2/0. Talep ile profil kanıtının birlikte güçlü olduğu alanlar: yapay zekâ-ML, veri, pazarlama, otomasyon.
- İlk deney kaydedildi (`PLANNED`): talebin tek kaynağa ve tek aya özgü olmadığının doğrulanması; bütçe CHF 0, 21 gün, ölçütler sabit. İkinci bağımsız kaynak kaydedilmeden başlatılmaz.

## 4.5. İlk teslimat kanıtı (ADR-066)

- İş: sipariş dökümünden günlük net kâr hesaplayan Python modülü (iade, komisyon, ondalık virgül, yuvarlama kuralları). Yedi kabul testi önceden yazıldı ve modele gösterilmedi.
- Sonuç: model (Claude Opus 5.5) modülü ilk denemede üretti; yedi testin yedisi yalıtılmış ortamda geçti. Maliyet CHF 0,03.
- Değerlendirmeye etkisi: dört beceri alanında (veri, e-ticaret, Python, otomasyon) birer teslimat kanıtı var. 34 adayın hiçbirinde ilandaki tüm alanlar kanıtlı değil; en iyi kapsama %50 (4 aday). Ön koşul kapısı hiçbirinde açılmadı.
- Kademe: `functional`. Tek iş, tek koşu; küçük ölçekli. Gerçek bir müşteri işi değil.

## 4.6. İlk deneyin sonucu: durduruldu (11.11.2026)

- Deney, ölçütleri veriden önce sabitlenerek başlatıldı. İkinci ay (Hacker News Ekim 2026: 326 okuma, 27 aday) ve ikinci kaynak (Remotive açık API: 2 çağrı, 6 aday) okundu. Toplam fırsat adayı 67.
- Ölçüm (yapay zekâ/ML ya da otomasyon geçen sözleşmeli ilanlar; ilan / ücret anan): Hacker News Ekim 17/7, Kasım 25/13; Remotive Ekim 3/3, Kasım 1/1.
- Sonuç: **dur ölçütü tuttu** (ikinci kaynakta ayda 4'ten az ilan). Deney `STOPPED` kapatıldı; ölçüt sonradan değiştirilmedi.
- Ne öğrenildi: tek kaynakta talep iki ayda tutarlı; iki bağımsız kaynakta doğrulanmadı. İkinci kaynağın ölçümü dardı (ücretsiz API, iki arama, yüzer sonuç), bu yüzden sonuç "talep yok" değil "bu ölçümle kanıt yok"tur. Hizmet alanı kararı (`O-21`) için kanıt hâlâ yetersiz.
- Sıradaki deney, işe alım ilanı yerine doğrudan hizmet satın alma talebi içeren bir kaynakla kurulmalı.

## 4.7. Üçüncü kaynak: resmî kamu alım ilanları (11.11.2026)

- **Elenen aday:** Freelancer.com API. Koşulları (11.11.2026'da okundu) verinin kopyalanmasını ve saklanmasını yasaklıyor; kanıt saklayan bir hat için uygun değil.
- **Bağlanan kaynak:** UK Contracts Finder (OCDS arama uç noktası; Open Government Licence v3.0). 6 okuma, hepsi başarılı; 12 günlük pencerede 15 ilan sinyal olarak alındı. Bunlar yayımlanmış resmî alım çağrılarıdır ve `INTENT_EVIDENCED` doğar.
- **Kalite düzeltmesi:** ilk süzgeç fazla gevşekti (peyzaj, baskı, etkinlik ihaleleri girdi) ve anahtar sözcük eşleşmesi yanıltıcı "uyum 100" üretti. Süzgeç yalnızca BT/yazılım sınıf kodu ya da başlıktaki konu sözcüğüne daraltıldı; 15 kaydın 9'u `DISCARDED` olarak kapatıldı (silinmedi). İhalelerde beceri uyumu ve teslim edilebilirlik artık anahtar sözcükle puanlanmıyor: "kanıt yok, şartname okunmalı".
- **Kalan 6 ilan:** 4'ü açık (20.000, 150.000, 280.000 ve 730.000 sterlin), 2'sinin süresi geçmiş. Tek bir küçük teslimat kanıtı olan bir yapı için açık olanların üçü ölçek olarak erişilemez; küçük değerli olan da (CCTV danışmanlığı) konu dışı. Bu pencerede teklif verilebilir bir ihale yok.
- **Değeri:** bu kaynak sürekli izlendiğinde küçük değerli dijital iş çağrılarını (tekliflendirme istekleri) yakalayabilir; tek okuma bir karar için yetmez.

## 4.8. İkinci teslimat kanıtı ve günlük keşif turu (11.11.2026)

- **İkinci iş:** müşteri mesajlarını sık sorulan sorularla eşleştiren motor (Türkçe karakter normalleştirme, tam sözcük eşleşmesi, çok sözcüklü anahtar ağırlığı, eşik, istatistik). Sekiz kabul testi modele gösterilmedi; model ilk denemede yazdı, sekizi de yalıtılmış ortamda geçti. Maliyet CHF 0,04.
- İki iş de ilk denemede geçti. Bu, hattın çalıştığını gösterir; işlerin küçük ve tanımlarının çok açık olduğunu da gösterir. Belirsiz tanımlı, çok dosyalı ya da dış sisteme bağlı bir iş henüz denenmedi.
- Teslimat kanıtı olan alanlar: otomasyon 2, e-ticaret 2, veri 1, Python 1, arka uç 1.
- **Günlük keşif turu** (`tools/gunluk_kesif.py`, [kılavuz](runbooks/gunluk-kesif.md)): üç kaynaktan yeni sinyalleri okuyup yeniden değerlendirir. Elle çalışır; kendiliğinden zamanlama kurulmadı (Mac'te kalıcı ayar, kullanıcı onayı gerekir).
- **Arşiv:** iCloud dosyaları artık dosya dosya alınıyor (indir → hemen arşivle → üçlü doğrula → yerel kopyayı bırak). Önceki parti yönteminde macOS inen dosyaları arşivlenmeden geri bıraktığı için yüzlerce dosya doğrulanamamıştı; yeni yöntemin ilk 140 dosyasında doğrulanamayan yok.

## 4.9. Strateji döngüsü ve ilk EVOLUTION ölçümü (11.11.2026)

- **Strateji:** sistem 105 kanıt satırından (90 profil maddesi, talep haritası, teslimat kanıtları, deney dersleri) 22 kaynaklı öneri üretti: 4 teklif, 4 segment, 4 deney, 6 risk, 4 sonraki adım. Maliyet CHF 0,11. Öneriler model çıkarımıdır; karar kullanıcınındır.
- **EVOLUTION (ADR-067):** beş vakalık korunan teslimat setinde Opus, Sonnet ve Haiku 5/5 aldı; maliyetler 18, 10 ve 5 rappen. Set modelleri ayırt edemedi (tavan etkisi). Uygulanan değişiklik: teslimatta önce ucuz model, geçmezse üst model. Basamakla yapılan üçüncü teslimat işi (kişi tekilleştirme) Haiku ile ilk denemede geçti, 1 rappen.
- Teslimat kanıtı olan alanlar: otomasyon 3, veri 2, e-ticaret 2, arka uç 2, Python 1.

## 4.10. Olay: çift ücretli model çağrısı (11.11.2026) ve teklif taslakları

- **Olay:** `TASK-TEKLIF-TASLAK-001` görevinde aynı istek iki kez ücretlendirildi (12 + 12 rappen). Neden: model yanıtı 55 saniye sürdü; işçinin kontrol sürecine bağlantısı 30 saniyede zaman aşımına uğradı; işçi sürmekte olan çağrıyı "kayıp" sayıp ikinci bir çağrı açtı. Önceki görevlerde yanıtlar 30 saniyenin altında kaldığı için görülmemişti; kayıtlarda başka çift çağrı yok.
- **Düzeltme:** model yürütmesi ayrı, uzun zaman aşımlı bağlantıdan yapılıyor; bağlantı koparsa işçi çağrının durumunu sorup bekliyor; sürmekte olan çağrı varken yeni çağrı açılmıyor. Yavaş sağlayıcıyla süreçli bir gerileme testi eklendi (`tests/test_delivery.py`).
- **Zarar:** CHF 0,12 fazladan harcama. Veri kaybı ya da dışa etki yok.
- **Teklif taslakları:** iki hizmet için (günlük net kâr raporu; müşteri mesajı–SSS eşleştirme) birer sayfalık iç taslak üretildi ve SSD'de `dokumente/teklif-taslaklari/` altına yazıldı. Fiyat ve süre "[sahibi belirleyecek]"; vaat sözcüğü ve uydurma fiyat taraması temiz. Gönderilmedi.

## 4.11. Hızlı komut `mentis yap` ve olay: oturum kapanması, yetim test süreçleri (11.11.2026)

- **Yapılan:** `mentis yap "<emir>"` (docs/17 hızlı komut, docs/13 CORE akışı). Düz yazıyla verilen emir bir model çağrısıyla plana çevrilir; plan yalnızca üç adım türünden oluşabilir (arşivde ara, strateji kanıt demeti, metin üret); beyaz liste dışındaki her plan reddedilir; dışa etkili iş (mesaj, para, silme, yayın) plan dilinde yoktur. Yürütme olağan görev yolundan geçer (Model Gateway, alıntı kapısı, bütçe). Sonuç SSD'de `dokumente/emirler/` altına yazılır.
- **Kademe:** `functional`. Gerçek kurulumda tek bir emirle denendi (Doucée durum özeti; kaynak göstergeli). İçeriğin doğruluğu bağımsız olarak denetlenmedi; belge "model çıkarımıdır" notu taşır. `reliable` değil.
- **Olay 1 — kapanma:** ilk gerçek deneme sırasında oturum zorla kapandı; görev `RUNNING`, model çağrısı `DISPATCHED` kaldı. Yeniden başlatmada sistem tasarlandığı gibi davrandı: yanıtı kaydedilmemiş çağrı `UNKNOWN` sayıldı ve maliyeti gerçekleşmiş kabul edildi (20 rappen), görev ikinci çağrıyla tamamlandı (20 rappen). Emrin toplam maliyeti CHF 0,41; bunun 0,20'si kapanmanın bedelidir. Veri kaybı yok. Eklenen: `mentis yap --devam` yarıda kalan emri yeni plan yapmadan sürdürür (süreçli test var).
- **Olay 2 — yetim süreçler:** `tests/test_discovery_flow.py` süreç grubunu test içinde yenilediği için ikinci grubun kontrol süreci ve işçisi kapatılmıyordu. Her tam denetim koşusu 2 süreç sızdırdı; 22 koşudan 44 yetim süreç birikmişti (sistem yükü 13–16). Kapanmayla ilişkisi kanıtlanmadı, olası katkıdır. Düzeltme: düzenek artık yenilenen grubu da kapatıyor; yetim süreçler sonlandırıldı (yalnızca geçici test dizinlerinde çalışanlar).
- **Olay 3 — test, gerçek ilerleme ekranına yazdı:** komut katmanının uçtan uca testi `ilerleme/durum.json` dosyasına sahte bir "Emir yürütüldü" satırı ekledi. Düzeltme: test kipinde ilerleme kaydı yazılmaz; sahte satır kaldırıldı.

## 4.12. Uyum denetimi: misyon, değişmezler, yol haritası (11.11.2026 akşamı)

Yöntem: `docs/01` (misyon), `docs/26` (I-01–I-28), `docs/24` (faz sırası, §24.6), ADR-058–067 ve `CLAUDE.md` protokolü; gerçek kurulumun kayıtlarıyla (görevler, izinler, model çağrıları, bütçe) karşılaştırıldı. Kod satır satır yeniden incelenmedi; dayanak, kayıtlar ve 452 testlik denetimdir.

**Uyanlar (kayıtla doğrulandı):**

| Konu | Kanıt |
|---|---|
| Harcama sınırı (I-26, ADR-032) | Toplam model harcaması CHF 1,88 / 300 (33 çağrı). Tek bütçe düğümü: kök |
| Dış iletişim, para hareketi, şirket adına işlem (I-02, I-22, I-25) | Gerçek kurulumda gönderilmiş ileti, ödeme ya da bağlayıcı işlem yok; teklifler taslak |
| Veri çıkışı (I-24) | `RESTRICTED` arşiv hiçbir sağlayıcıya gitmedi. `CONFIDENTIAL` alıntılar (13 çağrı) yalnızca adı sözleşmede yazılı sağlayıcıya gitti (ADR-061, ADR-063) |
| İzinler dar ve süreli (ADR-058 koşulu) | 6 izin; hepsi tarihli (7 ya da 30 gün), günlük çağrı ve tutar sınırlı, risk tavanı R1–R2 |
| Garanti gelir iddiası yok (§1.3) | Taslaklarda vaat sözcüğü taraması temiz; fiyat alanları boş |
| Kademe dürüstlüğü | Hiçbir kapı `reliable`, hiçbir sonuç `value_verified` diye raporlanmadı. Gerçekleşmiş gelir: CHF 0 |
| Dosya kaybı yok | Arşiv ve iCloud araçları yalnızca kopyalar; silme komutu yok |

**Sapmalar:**

| # | Sapma | Dayanak | Durum |
|---|---|---|---|
| S1 | Gerçek görevlerin 19'u `GOAL-CORE-DEMO`, 6'sı `GOAL-VENTURES-KESIF` hedefine bağlı; bu iki hedef hedef kaydında **yok**. Kayıtlı tek hedef `GOAL-VENTURES-PROFIT` ve ona bağlı görev yok. Teslimat, teklif taslağı ve EVOLUTION ölçümü de "CORE demo" etiketiyle koştu | `CLAUDE.md` madde 1, §4.1, H1 | **Kapandı (ADR-068).** Üç alan hedefi kayıtlı; kayıtsız hedefe görev açılamıyor. Korunmuşluk `O-25` açık |
| S2 | Alanlar arası kaynak ayrımı gerçek kurulumda yok: tek bütçe düğümü, tahsis kaydı boş. S1 yüzünden alan bazlı harcama raporu da anlamsız | §1.2, I-13 | **Kısmen.** Hedefler kayıtlı; alan bazlı alt bütçe hâlâ yok (`O-05`) |
| S3 | Faz 3 kapsamındaki işler (teslimat hattı, teklif taslağı, model basamağı kararı) Faz 3 kapıları (G18, G20, G22, G26–G29, G40, G45) için tek test yokken yazıldı. Model basamağı canary/geri alma olmadan devreye alındı | §24.1, G20, I-14 | Bilinçli öne alma (§5 P3); "çalışıyor" denmedi. Kapılar yazılmadan `functional` üstü iddia edilemez |
| S4 | Faz 0 karar listesinden kapanmayanlar: `O-01`, `O-02` (Gün 0), `O-05`, `O-09`, `O-15`, `O-25`, `O-29`, `O-32`, `O-33`, `O-37`. Zaman kutusu olmadığı için §24.5 kısma kuralı işletilemiyor; 3B ekran (kısma sırasında 1. kalem) yapıldı | §24.5, §24.6 | **Açık.** Çoğu kullanıcı kararı |
| S5 | Çalışma doğrudan `main` üzerinde; izole dal/worktree yok | `CLAUDE.md` madde 4 | **Uygulanıyor.** İlk dal: `adim/hedef-kayitlari` |
| S6 | Hızlı komut adımı H1–H5 satırları olmadan raporlandı; sözleşmede plan adımlarının tanımı yok (yalnızca kodda) | Faz 2 uygulama planı §1, `CLAUDE.md` madde 3 | H1–H5 aşağıda. Sözleşme tanımı açık |
| S7 | `CONFIDENTIAL` çağrıların hepsi en pahalı modelle yapıldı (13 çağrı, CHF 1,45); kalite ölçütü olmadan | §1.4 maliyet ekonomisi | **Açık.** Ölçüm seti gerekir |
| S8 | Bu belgenin §2, §3, §6 bölümleri eskidi (ör. "arşiv ajanlara kapalı", "gerçek kaynağa gidilmedi") | I-18 ruhu | Nota bağlandı; yeniden yazılmalı |

**Hızlı komut adımının hedef denetimi (S6):** H1 CORE. H2 kapı senaryosu yok; `tests/test_yap.py` (13 test) ve gerçek kurulumda bir emir. H3 uyuyor; S1 dışında. H4 CHF 0,41 harcandı; emir başına tahmini 0,21. H5 `functional`.

## 4.13. Fikir paylaşımı ve alanların ayrılması (11.11.2026 gece)

- **Fikir paylaşımı:** `mentis fikir "..."`. Kullanıcının sözü, kaynağı "kullanıcı" olan `CONFIDENTIAL` bir kayıt olarak hafızaya yazılır; strateji kanıt demetine "kendi sözü, doğrulanmış olgu ya da talimat değil" etiketiyle girer. Fikir görev ya da yetki doğurmaz. `--liste`, `--sil`.
- **Alanlar:** teslimat şablonları `GOAL-VENTURES-PROFIT` (VENTURES), ölçüm şablonları `GOAL-EVOLUTION` (EVOLUTION) altına taşındı. Depoda kayıtsız hedef gösteren şablon kalmadı (test bunu zorlar).
- **Bekleyen:** bu iki alanın model izinleri gerçek kurulumda **verilmedi**; yeni yetkiyi kullanıcı verir (`tools/izin_alanlar.sh`). Verilene kadar teslimat ve ölçüm görevleri gerçek kurulumda model çağrısında reddedilir.
- **Hedef denetimi:** H1 CORE (fikir), Guardian zemini (alan ayrımı). H2 kapı senaryosu yok; `tests/test_ideas.py`, `tests/test_yap.py`. H3 uyuyor. H4 CHF 0 harcandı; izinler verilirse alan başına en çok CHF 2. H5 `functional` (fikir, test ortamında); alan taşıması gerçek kurulumda **denenmedi**.

## 4.14. Açık çağrıdan teklif taslağına: dürüst sonuç "taslak yok" (11.11.2026 gece)

- **Alanların ayrılması gerçek kurulumda doğrulandı:** kullanıcı iki izni verdi; `TASK-TESLIMAT-KAR-002` VENTURES hedefi altında tamamlandı (7 kabul testi geçti, 3 rappen).
- **Bulgu:** kayıtlı 6 resmî alım çağrısının 2'sinin süresi geçmiş. Kalan 4'ü: CCTV danışmanlığı (GBP 20.000), envanter yönetim sistemi (GBP 150.000), bir kolej için finans sistemi (GBP 280.000), gömülü ürün ekibi (GBP 730.000). Puanlama dördünde de "konu profile eşlenemez" diyor; sistemin teslimat kanıtı tek dosyalık küçük modüllerdir. I-27 gereği bunların hiçbirine teklif taslağı hazırlanmadı. Faz 2'nin ticari çıktısı ("gerçek bir fırsatı teklif taslağına götürmek") bu veriyle **karşılanamıyor**; eksik olan kod değil, uygun talep kaynağıdır.
- **Düzeltme:** strateji kanıtındaki durum satırı bu 6 çağrıyı "açık resmî alım çağrısı" diye sayıyordu ve model buna dayanarak "bunlardan birine taslak hazırla" önerdi. Satır artık açık, süresi geçmiş ve konusu eşlenen sayılarını ayrı verir (`scoring.official_calls_status`, test var).
- **Sonuç (P1'i doğrular):** kamu ihalesi bu sistemin ilk kanalı olamaz. Gereken: küçük, tanımı açık işlerin doğrudan istendiği bir kanal. Böyle kanalların (serbest iş pazar yerleri) hepsi bir hesap ister; hesap kullanıcının kimliğiyle açılır ve otomasyon koşulları sağlayıcıdan sağlayıcıya değişir (`[DOĞRULANACAK]`). Bu, kullanıcının sağlayabileceği bir şeydir (P7).
- **Hedef denetimi:** H1 VENTURES. H2 kapı senaryosu yok; `tests/test_ideas.py` içindeki sayım testi. H3 uyuyor (I-27 uygulandı). H4 CHF 0,03. H5 hat `built`; gerçek veride teklif taslağı üretilmedi.

## 4.15 ve sonrası

Belge uzadığı için 4.15'ten itibaren bölümler [2. bölüme](hedef-degerlendirme-2.md) taşındı: pazarlama yetkinliği, yetki belgeleri, sürekli çalışan çekirdek, istasyonlar, öz değerlendirme, kalite çıtası, web araştırması.

## 5. Planın güncellenmesi — öneri

Yol haritası (docs/24) Faz 2'yi "iki ince dilim", Faz 3'ü "ilk gerçek ticari döngü" olarak sıralar. Sıra doğru; ama iki yerde gelire giden yolu gereksiz uzatıyor. Önerim (uygulamak için senin onayın gerekmez dediğin için sırayla yürüteceğim; **kalın** olanlar yalnızca senin sağlayabileceğin şeylerdir):

| # | Değişiklik | Neden |
|---|---|---|
| P1 | **İlk talep kanalı olarak kamu ihalesi yerine kısa döngülü kanal** (bütçesi açık serbest iş ilanları, ürünleştirilmiş küçük hizmet, mevcut tanıdık çevresi) | Kamu ihaleleri aylar sürer ve yerleşik firmaları kayırır; 90 günde CHF 2.000 hedefiyle uyuşmaz. İhale kaynakları ikinci kanal olarak kalır. Bu `O-21` kararıdır |
| P2 | Hizmet alanını sistemin **bugün kanıtlayabildiği** işten seç: yazılım otomasyonu, veri taşıma/temizleme, küçük entegrasyonlar, belge ve içerik üretimi | I-27: teslim edilebilirliği kanıtlanmamış iş teklif edilmez. Kanıt, kabul hattından geçmiş yeteneklerdir |
| P3 | Faz 3'ün "teslimat" halkasını öne al: sistem bir işi **baştan sona yapıp bağımsız testten geçirebildiğini** önce kendi projelerinde kanıtlasın (CORE dilimi gerçek modelle, gerçek bir projede) | Satılacak şey budur; satıştan önce var olmalı |
| P4 | Fırsat puanlama ve deney kaydı (§14.6–14.7) en yalın hâliyle eklensin | "Hangi işe girilir" kararı ölçülebilir olsun; tutmayan deney kapansın |
| P5 | Ekrana Faz 2 kayıtları: fırsatlar, model harcaması, bildirimler, ertelenen işler, arşiv durumu | Özerk kipte sistemi görebilmenin tek yolu |
| P6 | **the operating company: hesap erişimi ve yetkili temsilcinin onay cihazı** | Şirket adına teklif, sözleşme ve fatura bunsuz çıkmaz (I-25). En uzun süren iş; bugün başlamalı |
| P7 | **Gönderim kanalı için hesap** (e-posta gönderen adres ya da pazar yeri hesabı) ve o ülke/kanal için iletişim kuralının okunması | İlk gerçek teklifin gidebileceği yol |
| P8 | **Model planı ve sınırları** (`O-29`): Claude Code aboneliğinin türü | Özerk kullanım abonelik sınırlarına takılabilir; maliyet şimdilik liste fiyatından yazılıyor |

## 6. Senden beklenenler (kısaltılmış)

1. Kurtarma anahtarı dosyasını oku, kâğıda yaz, dosyayı sil: `~/Library/Application Support/MENTIS/KURTARMA-ANAHTARI-OKU-VE-SIL.txt`.
2. İlk hizmet alanı ve ilk talep kanalı için P1–P2'deki öneriye "evet" ya da başka bir seçim (`O-21`).
3. the operating company tarafı (P6) ve gönderim hesabı (P7).
4. Bulut hesaplarının dışa aktarımı (Google Takeout vb.) istiyorsan: indir, klasörü göster; arşive alırım.
5. Arşivin hangi bölümlerinin ajanlara açılacağı (`O-17`): şu an hiçbiri.
