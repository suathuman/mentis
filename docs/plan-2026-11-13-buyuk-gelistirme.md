> MENTIS Şartnamesi v1.1 · [Dizin](../README.md) · [Çalışma protokolü](../CLAUDE.md) · [Yol haritası](24-yol-haritasi.md)

# Büyük geliştirme planı — 13 Kasım 2026

**Dayanak:** kullanıcının 13.11.2026 gecesi verdiği 16 maddelik talep. **Kural:** bu belgede "doğrulandı" yazan her şey o gece gerçek kurulumun kayıtlarından ya da testlerden okunmuştur; geri kalanı plan ya da varsayımdır ve öyle işaretlidir. Dokunulmazlar (ADR-001–034, I-01–I-28, ticari hedef sayıları, aylık CHF 300 tavanı) değişmez.

## A. Mevcut sistem denetimi

Ölçek (doğrulandı): 65 test dosyasında 486 test fonksiyonu, hepsi geçiyor; şema sürümü 33; dokuz ritim açık; hizmet Claude Code oturumu olmadan çalışıyor.

| Alan | Durum | Kanıt (13.11.2026 00:40) | Kademe |
|---|---|---|---|
| Guardian: izin, imzalı kontrol değişikliği, veri çıkış matrisi, durdurma | Çalışıyor | Bütün yeni sağlayıcı ve izinler kullanıcı betiğiyle girdi; reddedilen 62 kapsam dışı okuma kayıtlı | `reliable` |
| Görev motoru (Pulse), işçi, geçitler (Model, Fetch, Action) | Çalışıyor | Son 24 saatte yüzlerce görev; limit olayında bekleme çalıştı | `reliable` |
| Şifreli arşiv ve arama | Çalışıyor | 31 kaynak; ChatGPT (2.666 sohbet) ve Claude dışa aktarımı dizinde | `functional` |
| Yedek | Çalışıyor, yeni | Kendiliğinden yedek 12.11'de eklendi; ilk otomatik koşu henüz görülmedi | `built` |
| Öğrenme döngüsü (soru → araştırma → ilke → doğruluk denetimi) | Çalışıyor | 32 araştırma raporu, 849 ilke | `functional` |
| Çalışma hattı (bir kaynağın tamamı) | Çalışıyor | Burhan: kısa videolar bitti ve raporlandı; uzun videolarda 59/72 paket | `functional` |
| Yöntem kitaplığı, işe göre seçim, kullanım izi | Yeni | 237 yöntem; kullanım izi tek işte 13 kayıt | `built` |
| Çakışma uyarısı (karar modeli) | Yeni | 240 bilgi denetlendi, 4 işaretli | `functional` |
| Rapor sonrası adım (kendi soruları ve önerileri) | Yeni | Kod ve test var; gerçek koşusu henüz görülmedi | `built` |
| İlkelerin yararının ölçümü | Sürüyor | 30 soruluk setten 11 çift başladı, 3 kullanılabilir | sonuç yok |
| Fırsat keşfi | Zayıf | 83 aday; kaynakların çoğu iş ilanı, hizmet talebi değil | `functional`, değer düşük |
| Karar modeliyle eleme | Yeniden yapılıyor | İlk 56 etiket yanlış metinle üretildi ve silindi | `built` |
| Pazar radarı | Kod hazır | Kaynak kaydı ve izin kullanıcı imzasını bekliyor; kayıt sayısı 0 | `built` |
| Girişim portföyü (kurucu + eleştirmen) | Çalışıyor | 6 girişim: 3 fikir, 3 durduruldu; günlük gözden geçirme | `functional` |
| Gelir, teklif, müşteri | **Yok** | Gönderilmiş teklif 0, müşteri 0, tahsilat 0; dış iletişim izni verilmemiş | — |
| Öz değerlendirme ve gelişim önerileri | Çalışıyor | 17 öneri; 10'u kullanıcı kararı bekliyor, 5'i yapıldı | `functional` |
| Kendi kodunu değiştirme hattı | Var, elle | Sistem kendi yamasını üretmiyor | `built` |
| Model seçimi | Durağan | Dosyadaki tabloya göre; gerçek görev başarısına bağlı değil | `built` |
| Model sağlayıcıları | İki tane | Claude (kullanıcının aboneliği, kota paylaşımlı) ve Jev; OpenAI, Gemini, yerel model yok | — |
| Ajanlar | Tek rol | Görevlerin hepsi tek ajan kimliğiyle koşuyor; "kurucu/eleştirmen" yalnız talimat farkı | — |
| Beceri (skill) kaydı | Yok | Tek kayıtlı araç var; yöntemler metin, çalıştırılabilir beceri değil | — |
| Arayüz | Salt okunur | 3B görünüm ve rapor ekranı; fikir ya da proje eklenemiyor | `functional` |
| Bilgisayar kontrolü, ses | Yok | Kod yok | — |

Claude Code ortamındaki 10 ajan ve 40 beceri **Claude Code'a aittir**; MENTIS bunları çağıramaz. Çoğu genel amaçlıdır (pazarlama, tasarım, belge); MENTIS mimarisine doğrudan taşınacak olan yoktur. Bunlar akıl hocası oturumunun araçlarıdır.

## B. Boşluk ve uyumluluk analizi

| Talep | Bugün | Yapılacak | Tür |
|---|---|---|---|
| 1. Kendi hedef farkındalığı | Öz değerlendirme 6 saatte bir öneri yazıyor; "şu an en değerli iş" sorusu yok ve öneriler işe dönüşmüyor | **Odak döngüsü** (C1) | Geliştirme |
| 2. Yüksek potansiyelli VENTURES | Tahmin yalnız yazılı varsayımdan; 18 ölçütün çoğu kayıtta yok | **Fırsat kartı** ve deney merdiveni (E) | Geliştirme |
| 3. Eğitim kaynaklarının denetimi | Burhan için kapsam denetimi yapıldı; kaynak başına kayıt yok | **Kaynak sicili** (C2) | Yeni tablo, mevcut hattın üstünde |
| 4. Jev'in güçlü kullanımı | Eleme ve çakışma denetimi | Video ön elemesi, güncellik sorusu, tekrar tespiti (C3) | Geliştirme |
| 5. Beş kanal | Altyazılar iniyor | Ön eleme → not → sentez → rapor sonrası (C4) | Mevcut hat |
| 6. Kendi kaynak keşfi | "Benzer kanallar" sorusu sırada; alma adımı elle | Sicil + aday önerisi + kullanıcı onaylı alma (D) | Geliştirme |
| 7. Öğrenilen → beceri | Yöntem metin olarak duruyor | **Beceri merdiveni** (F) | Yeni kayıt, Capability Factory üstünde |
| 8. Ajan ve beceri denetimi | Tek rol | Rol kayıtları ve göreve göre seçim (F) | Geliştirme |
| 9. Bağımsız çalışma ve model yönlendirme | Hizmet bağımsız; düşünme tek aboneliğe bağlı | Sağlayıcı ekleme ve başarıya dayalı yönlendirme (G) | Kullanıcı onayı gerekir |
| 10. Panelden fikir ekleme | Yalnız komut satırı | **Fikir yaşam döngüsü** ve panel formu (H) | Yeni tablo + arayüz |
| 11. Optimum seçenek ve karar kaydı | Maliyet hesabı tek işte var | **Karar kaydı** (I) | Yeni tablo |
| 12. Zincirin bütünlüğü | Parçalar var, uçtan uca bir kez bile koşmadı | İlk gerçek deney (E4) | Uygulama |
| 13. Kaynak disiplini | Bütçe, izin, limit bekleme var | Araç kabul soruları karar kaydına bağlanır | Geliştirme |
| 14. Yapıyı koru | — | Aşağıdaki her adım mevcut bileşenin içine ya da üstüne oturur | İlke |

**Çakışma riski olan yerler:** (a) "Kaynak sicili" Discovery'nin kaynak kaydıyla karışmamalı: Discovery kaydı *çekme yetkisi*dir (hangi adres, hangi koşul); sicil *bilgi değeri*dir (bu kaynaktan ne öğrenildi, işe yaradı mı). İkisi `source_id` ile bağlanır, ikinci bir yetki doğmaz. (b) "Beceri" Capability Factory'nin araç kaydını çoğaltmamalı: beceri bir *yordam*dır (adımlar + sınama), araç bir *yetki*dir. (c) Fikir kaydı, mevcut `fikir` hafıza kaydının üstüne durum ekler; ikinci bir fikir deposu açılmaz.

## C. Öz farkındalık, eğitim kaynakları ve Jev

### C1. Odak döngüsü (talep 1)
Öz değerlendirmenin girdisine "bugünkü odak" sorusu eklenir: hedefe uzaklık (gelir 0, gün sayısı), en büyük engel, bekleyen kullanıcı kararları, son 24 saatin harcaması ve sonuçları. Çıktı tek bir kayıttır: **şu anki evre** (araştır / geliştir / sına / uygula), **en değerli üç iş**, **bırakılacak iş**, gerekçe ve ölçüt. Kayıt panelde görünür ve bir sonraki koşuda "dün seçtiğin iş ne oldu" diye geri sorulur. Yetki doğurmaz: seçilen iş yine olağan görev yolundan geçer.

### C2. Kaynak sicili (talep 3 ve 6)
Her bilgi kaynağı (kanal, site, kişi, belge) için bir kayıt: tür, uzmanlık, son kontrol, **erişim düzeyi** (yalnız başlık / açıklama / kısmi döküm / tam döküm), işlenen ve işlenmeyen öğe sayısı, çıkarılan ilke ve yöntem sayısı, işaretlenen çelişki sayısı, hangi işlerde kullanıldığı (kullanım izinden), gerçek sonuç (deney kayıtlarından), yeniden araştırma tarihi. Sayılar elle yazılmaz; mevcut tablolardan hesaplanır.

**Burhan denetimi (doğrulandı):** 379 videonun 371'inin tam dökümüne erişildi, 8'inin altyazısı yok. Kısa videoların 240'ı notlarda geçiyor (90'ı yeniden yüklenmiş kopya). Uzun videolarda 59/72 paket yazıldı. Bağımsız doğrulanan bilgi: **yok** (rapor sonrası soruları henüz araştırılmadı). Çalıştırılabilir beceriye dönüşen yöntem: **yok**.

### C3. Jev'in gerçek yetenekleri (doğrulandı, belgeden ve denemeden)
Metin, JSON ve görsel alır; seçim, puan, evet/hayır olasılığı ve görselde kutu döndürür. **Yapamadıkları:** metin yazmak, internette aramak, video ya da ses işlemek, YouTube'a erişmek. İstek başına 64 bin belirteç. Yani Jev "video izleyemez"; dökümü ve kareleri *değerlendirebilir*.

Kullanım (hepsi kuruş altı):
1. **Video ön elemesi:** başlık + açıklama + dökümün başı → konu (17 alan), "somut yöntem anlatıyor mu", "tanıtım mı", değer puanı. Yüksek puanlılar önce not edilir; düşük puanlılar sicilde "işlenmedi: düşük değer" diye durur.
2. **Güncellik:** her yöntem için "bu yöntem belirli bir platform kuralına, fiyata ya da arayüze bağlı mı" sorusu; evet çıkanlar video tarihiyle birlikte "güncelliği doğrulanacak" kuyruğuna girer ve araştırma sorusu olur.
3. **Tekrar tespiti:** yeni yöntem, kitaplıktaki en benzer üç yöntemle "aynı şeyi mi söylüyor" diye karşılaştırılır; tekrar bağımsız kanıt sayılmaz, sayaç olarak tutulur.
4. Mevcutlar: fırsat eleme, çakışma uyarısı.

### C4. Beş kanal
Envanter (doğrulandı): Henrik Wold 224 video; Mark Builds Brands 107 video, 86 canlı yayın, 1.400 kısa video; Samuel Ecom 119 video, 5 yayın, 171 kısa; Iman Gadzhi 492 video, 5 yayın; Faruk İlkhan 161 video, 10 yayın, 72 kısa. Toplam 1.209 uzun içerik.

Sıra: Faruk İlkhan → Samuel Ecom → Henrik Wold → Mark Builds Brands → Iman Gadzhi. Altyazılar 13.11 gecesi inmeye başladı. **Maliyet gerçeği:** Burhan'ın 131 uzun videosu 72 paket tuttu; 1.209 video aynı yolla yaklaşık 650–1.000 paket eder, bugünkü kota payıyla (saatte 12) 55–85 saat. Bu yüzden ön eleme zorunludur: önce en değerli yaklaşık %30 not edilir, kalanı sicilde bekler. Kısa videolar (1.643) şimdilik alınmaz.

## D. Otonom araştırma ve öğrenme
- **Aday önerisi:** sistem "benzer kanallar" türü araştırmalardan ve yöntemlerde adı geçen kaynaklardan sicile *aday* yazar (gerekçe ve beklenen değerle).
- **Alma:** altyazı alma adımı bugün akıl hocası oturumunda elle yapılıyor. Sistemin bunu kendi Fetch Gateway'iyle yapması ayrı bir karardır (platform koşulları): **kullanıcı onayı gerekir**. O zamana kadar aday listesi panelde durur, onaylananlar oturumda alınır.
- **Derinlik kuralı:** araştırma yoğunluğu kararın değerine bağlanır: geri alınabilir ve ucuz karar için tek kaynak yeter; para, dış iletişim ya da mimari kararında en az iki bağımsız kaynak ve yazılı durma koşulu gerekir. "Yeterli" eşiği karar kaydında yazılır; aşılınca sistem sınamaya geçer.
- **Tekrar araştırma yok:** aynı soru norm metniyle zaten engelleniyor; C3.3 anlam tekrarını da yakalar.

## E. Yüksek potansiyelli VENTURES
1. **Fırsat kartı:** talepteki 18 ölçüt girişim kaydının alanları olur (ihtiyaç kanıtı, ödeme isteği, erişilebilir pazar, rekabet, çözülmemiş sorun, farklılaşma, ilk tahsilata süre, müşteri edinme maliyeti, teslim maliyeti, marjlar, tekrar gelir, otomasyonla büyüme, sermaye ve en kötü kayıp, teknik uygunluk, mevzuat, sürdürülebilirlik, fırsat maliyeti, deneyle doğrulama imkânı). Her alan: değer, **kanıt düzeyi** (ölçüm / kaynaklı / tek kaynak iddiası / varsayım) ve kaynak. Boş alan "bilinmiyor"dur; puan boş alanı iyimser doldurmaz.
2. **Erken eleme:** kanıtı "varsayım" olan üç kritik alan (ödeme isteği, ilk tahsilata süre, en kötü kayıp) doldurulmadan girişim "fikir"de kalır. Reddetmek de kanıt ister: "pazar kalabalık" tek başına ret nedeni değildir.
3. **İki sepet:** her girişim "yakın nakit" (90 gün içinde ilk tahsilat) ya da "uzun vade" olarak etiketlenir; kaynak payı yazılı bir oranla ayrılır (öneri: %70 / %30, kullanıcı kararı).
4. **Deney merdiveni:** en çok CHF 0–20'lik basamaklar: talep kartı (pazar radarı) → izinli tek kanaldan 10 görüşme ya da teklif → ön ödeme. Her basamağın başarı ve durma ölçütü önceden yazılır. **İlk gerçek deney için gereken tek şey kullanıcı kararıdır:** hangi ülke ve hangi kanaldan (ör. kendi web formuna gelen talep, tanıdık çevre, izinli e-posta) ileti gönderilebilir.
5. **Talep kartı** (ADR-097): pazar radarı kaynakları eklendikçe beş soru farklı kaynaklardan dolar.

## F. Beceri ve ajan mimarisi
- **Beceri merdiveni:** yöntem (metin) → **hipotez** (ne için, hangi koşulda, başarı ölçütü, durma koşulu, kısıt durumu) → **prosedür** (girdi, adımlar, çıktı; yazan modele verilecek talimat ya da kod) → **sınama** (yalnız iç ortamda, gizli kabul testiyle; mevcut teslimat hattı) → **beceri** (sınamadan geçmiş, sürümlü, çağrılabilir). Bir beceri "öğrenildi" sayılması için en az bir sınama kaydı gerekir.
- **Beceri kaydı** Capability Factory'nin kabul sürecinden geçer; dış ağa ya da paraya dokunan beceri araç manifesti ve izin ister. Dış depo "bulundu diye" kurulmaz (I-15).
- **Roller:** tek ajan kimliği yerine kayıtlı roller (araştırmacı, kurucu, eleştirmen, denetçi, satış hazırlayıcı, geliştirici). Rol = talimat + izinli adımlar + izinli veri sınıfı + model tercihi. Orchestrator görev türüne göre rol atar. Yeni rol açmak karar kaydı ister; kod ile çözülen iş için rol açılmaz.
- **Yetenek eksiği:** öz değerlendirme "hangi eksik yetenek hedefi sınırlıyor" sorusunu odak kaydına yazar; çözüm sırası: mevcut beceri → mevcut araç → kendi yazdığı kod (teslimat hattı) → dış araç (kabul süreci).

## G. Bağımsız çalışma ve model yönlendirme
**Bugün (doğrulandı):** çekirdek, işçi, ritimler ve hafıza Claude Code oturumu olmadan çalışıyor. Düşünme ise iki sağlayıcıya bağlı: Claude (kullanıcının sabit ücretli aboneliği; 5 saatlik limit bu oturumla ve kullanıcının kendi kullanımıyla **paylaşılıyor**, 12.11'de iki kez doldu) ve Jev.

**Hedef:** sağlayıcı kayıtları zaten çoklu sağlayıcıyı destekliyor; eksik olan bağdaştırıcılar ve seçim mantığı.
1. **Bağdaştırıcılar** (her biri ayrı kullanıcı kararı; tüketici aboneliği API erişimi vermez, ayrı anahtar ve ücret gerekir): Anthropic API, OpenAI API, Google Gemini API, yerel model (Ollama; ücretsiz ama indirme ve Mac belleği ister). Fiyatlar ve kullanım koşulları kayıt sırasında resmî sayfadan okunur [DOĞRULANACAK].
2. **Yönlendirme:** her görev türü için sağlayıcı–model ikilisi başına **gerçek başarı** tutulur (kabul testi geçme, doğruluk denetimi puanı, kullanıcı kabulü, maliyet, süre). Seçim: veri sınıfına izinli olanlar arasında, kalite eşiğini geçen en ucuz. Eşik görev önemine göre değişir.
3. **Kota dolunca:** bugünkü davranış beklemek. Yedek sağlayıcı kayıtlıysa ve veri sınıfı izin veriyorsa oraya düşülür (adıyla sağlayıcı isteyen işler hariç).
4. Hassas veri yalnız Guardian'ın izin verdiği sağlayıcıya gider; bu kural değişmez.

**Onaysız yapılabilecek olan:** yönlendirme tablosu ve başarı kaydı (yeni sağlayıcı eklemeden). **Onay gereken:** her yeni sağlayıcı, her API anahtarı, yerel model indirme.

## H. Panelden fikir ve proje ekleme
- **Kayıt:** panelde tek bir giriş kutusu; yazılan şey bir **fikir kaydı** olur: metin, tür (iş fikri, proje, kişisel hedef, araştırma konusu, özellik isteği, kaynak bağlantısı, ham düşünce), **niyet** (sakla / araştır / değerlendir / uygula) ve alan.
- **Fikir ile talimat ayrımı:** niyet "sakla" ise kayıt yalnız durur. "Uygula" bile yetki vermez; olağan görev yoluna girer.
- **Yaşam döngüsü:** yakalandı → anlaşıldı → araştırılıyor → değerlendirildi → önerildi → onaylandı → planlandı → yürütülüyor → doğrulanıyor → tamamlandı / duraklatıldı / reddedildi. Geçişler kayıtlıdır; "onaylandı" yalnız kullanıcıdan gelir.
- **Panelde görünen:** tanım, bağlı hedef, değerlendirme, kaynaklar, potansiyel, gereken beceri, risk, sonraki adım, bağlı görevler, bekleyen onay, geçmiş.
- **Yeniden değerlendirme:** duraklatılmış ve reddedilmiş fikirler 30 günde bir, yeni öğrenilenlerle karşılaştırılır; durum değişikliği önerisi kullanıcıya gider.
- **Teknik:** yerel sunucuya (yalnız 127.0.0.1) yazma uç noktası; çekirdeğe imzasız doğrudan yazmaz, mevcut fikir kaydı yolunu kullanır. Sohbet (soru–yanıt) ikinci adımdır ve model çağrısı gerektirir.

## I. Evolution ve gerçek sonuç ölçümü
- **Karar kaydı:** önemli her karar için: seçenekler, kullanılan kaynaklar, seçilen yol ve nedeni, doğrulanmamış varsayımlar, beklenen maliyet ve fayda, gözden geçirme tarihi; sonra gerçek sonuç ve çıkarılan ders. Öz değerlendirme süresi gelen kararları geri okur.
- **Her yeni özellik için ölçüt** (aşağıdaki tabloda). Ölçüt önceden yazılır; tutmazsa özellik kapatılır (geri alma: özellik bayrağı ya da `git revert`; veri tabloları silinmez).
- **Sürmekte olan ölçüm:** ilkelerin araştırma doğruluğuna etkisi (30 soru). Eklenecek: girişim gözden geçirmesinde bilgi demetli ve demetsiz sürümün eleştirmen tarafından kör karşılaştırması.

## J. Aşamalı uygulama

| # | Adım | Etkilenen | Kabul ölçütü | Onay |
|---|---|---|---|---|
| 0 | Sürenleri bitir: Burhan uzun video raporu; düzeltilmiş eleme; rapor sonrası adımın ilk koşusu | öğrenme ritmi | Rapor SSD'de; 60+ ilan doğru metinle etiketli; en az 5 yeni soru müfredatta | — |
| 1 | Kaynak sicili ve erişim düzeyi kaydı | çalışma hattı | Burhan ve beş kanal sicilde; sayılar tablolardan hesaplanıyor | — |
| 2 | Video ön elemesi (Jev) ve öncelikli not | çalışma hattı, karar modeli | Her videoda konu ve değer puanı; 20 videoluk elle denetimde %85 uyum | — |
| 3 | Fikir yaşam döngüsü ve panel girişi | fikir kaydı, arayüz | Panelden eklenen fikir kayıtta; "sakla" iş başlatmıyor; geçişler kayıtlı | — |
| 4 | Karar kaydı | Evolution | İlk beş karar geriye dönük yazıldı; öz değerlendirme süresi geleni görüyor | — |
| 5 | Odak döngüsü | öz değerlendirme | Günlük odak kaydı; ertesi gün "ne oldu" yanıtı | — |
| 6 | Fırsat kartı (18 ölçüt, kanıt düzeyi) ve iki sepet | portföy | Üç mevcut girişimin kartı dolu; boş alanlar "bilinmiyor" | sepet oranı |
| 7 | Güncellik ve tekrar denetimi | yöntem kitaplığı | Platforma bağlı yöntemler işaretli; tekrarlar sayaçta | — |
| 8 | Beceri merdiveni: ilk üç yöntem hipoteze, biri sınanmış beceriye | Capability Factory, teslimat hattı | Bir beceri gizli kabul testinden geçti | — |
| 9 | Roller ve göreve göre rol atama | Orchestrator | En az dört rol kayıtlı; görev kaydında rol görünüyor | — |
| 10 | Başarıya dayalı model yönlendirme (mevcut sağlayıcılarla) | Model Gateway, politika | Görev türü başına başarı tablosu; seçim tabloya göre | — |
| 11 | Pazar radarı kaynakları ve talep kartı | radar | Dört kaynak; bir girişimin beş sorusundan üçü iki kaynaktan dolu | her kaynak için betik |
| 12 | İlk gerçek deney | VENTURES | İzinli kanaldan 10 temas; sonuç kaydı | **ülke ve kanal** |
| 13 | Yeni model sağlayıcıları | Model Gateway | Seçilen sağlayıcı kayıtlı ve bir görev türünde ölçülmüş | **anahtar ve ücret** |
| 14 | Sistemin kendi altyazı alması; bilgisayar kontrolü; ses | Fetch, yeni modül | Ayrı karar kayıtları | **her biri** |

Bağımlılıklar: 2, 1'e; 7 ve 8, 2'ye; 6 ve 12, 11'e; 10, 4'e dayanır. 0–10 arası mevcut izinlerle ve ek para harcamadan yapılabilir. Bütçe: hepsi mevcut sağlayıcılarla; paylaşılan Claude kotası asıl kısıttır.

## En kritik eksikler ve sıra
1. **Gelir yolu kapalı:** hiçbir dış iletişim kanalı izinli değil ve keşif kaynakları hizmet talebi getirmiyor. Öğrenme ne kadar iyi olursa olsun, bu karar verilmeden ilk tahsilat olamaz. (Adım 11 ve 12; iki kullanıcı kararı.)
2. **Öğrenilen henüz hiç sınanmadı:** 849 ilke ve 237 yöntem var; bağımsız doğrulanan ve çalıştırılabilir beceriye dönüşen yok. (Adım 7 ve 8.)
3. **Düşünme tek ve paylaşılan bir kotaya bağlı:** kota dolunca sistem bekliyor. (Adım 10 ve 13.)
4. **Kullanıcının fikri sisteme komut satırından başka yoldan giremiyor.** (Adım 3.)
5. **Kararlar kayıtsız:** neyin neden seçildiği ve sonucun ne olduğu bir yerde durmuyor. (Adım 4.)

Bu gece sırayla 0, 1, 2, 3, 4, 5 yapılacak; 6–10 ertesi oturumlarda. 11–14 kullanıcı kararlarını bekler.
