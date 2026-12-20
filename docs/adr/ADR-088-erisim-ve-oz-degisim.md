> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-088: Erişim ve kendi kendini değiştirme — yön, sınırlar ve aşamalı plan

**Durum:** KARAR (yön) + PLAN — 12 Kasım 2026. Kullanıcı talimatı: "Her yere erişebilmeli; erişemiyorsa kod yazıp yolunu bulmalı. Eksik gördüğünü kendisi kurmalı; geri alma düzeneğini yaz. Programlamayı, otomasyon kurmayı, müşteri bulmayı ve satmayı öğrenmeli."

## Bu adımda yapılan
- Araştırma talimatı, ticari platformların **herkese açık** sayfalarını da tarar: hizmet pazar yerleri, gelirini açıklayan girişim dizinleri, lansman siteleri, otomasyon şablon galerileri, dijital ürün pazarları, uygulama mağazaları.
- Müfredata 11 soru: platformlarda ne satılıyor ve ne kazanılıyor, doğrulanmış gelir örnekleri, satılan otomasyonlar, e-ticaret ve dropshipping kârlılığı, sıfırdan gelen girişimcilerin doğruları ve yanlışları, rakip inceleme, hızlı nakit getiren işler, kodlama ajanlarıyla geliştirme, plan ve belge yazma, müşteri bulma, videolardaki bilgiye erişim.
- Hata düzeltmesi: özel ad süzgeci, keşifte toplanan şirket adlarını (pazar yeri ve araç adları) özel sayıp soruları reddediyordu.

## Erişim: ne açık, ne değil
| Kaynak türü | Durum | Yol |
|---|---|---|
| Herkese açık web sayfaları (pazar yerleri, dizinler, şablon galerileri, forumlar) | Açık | Web araştırma sağlayıcısı (ADR-078) |
| Video içeriği | Kısmen: yalnızca sayfa metni | Sıradaki iş: herkese açık altyazıyı okuyan bir araç; platform koşulları okunup kaynak kaydına yazıldıktan sonra |
| Giriş gerektiren içerik (kullanıcının kendi hesapları) | Kapalı | Kullanıcının kendi hesabı ve o platformun resmî arayüzü (API) ile; her biri ayrı izin |
| Erişimi engellenen ya da ücretli içerik | Kapalı | **Engel aşılmaz.** Bot denetimi, CAPTCHA, ödeme duvarı ya da erişim kısıtını atlatan kod yazılmaz; hesap sahte kimlikle açılmaz |

"Bir yolunu bulur" şu demektir: açık kaynak, resmî arayüz, kullanıcının kendi hesabı ya da aynı bilginin başka bir açık kaynağı. Engeli atlatmak hem platform koşullarını hem bu şartnamenin değişmezlerini (I-02, I-03) çiğner ve kullanıcının hesaplarını ve şirketini riske atar.

## Kendi kendini değiştirme: aşamalı plan
Bugün sistem kendi **verisini** değiştirir (müfredat, ilkeler, öneriler, girişimler); kendi **kodunu** değiştirmez. Kod değişikliğini açmak için sırayla:
1. **Yalıtılmış çalışma alanı.** Her değişiklik ayrı bir Git çalışma ağacında ve dalda yapılır; ana dala doğrudan yazılmaz.
2. **Korunan çekirdek.** Yetki, geçit, sözleşme, izin, bütçe ve denetim kayıtlarına dokunan dosyalar sistemin kendi değiştiremeyeceği listededir (I-14). Bunlar yalnızca kullanıcı oturumunda değişir.
3. **Kabul kapısı.** Değişiklik, şartname denetimi, lint ve bütün testler geçmeden birleştirilmez; yeni davranış için test eklenmemişse reddedilir.
4. **Geri alma.** Her birleştirme tek commit'tir; hizmet yeni kodla başlayamaz ya da ilk koşuda hata oranı artarsa bir önceki commit'e kendiliğinden döner ve olayı kaydeder (G20).
5. **Kapsam.** İlk aşamada yalnızca düşük riskli alanlar: bilgi tabanları, istemler, ayrıştırıcılar, raporlama, arayüz. Kapsam, ölçülen başarıyla genişler.
Bu beş parça yazılıp sınanmadan sistem kendi kodunu birleştiremez.

## Kapanma kanıtı
Herkese açık altyazı aracı ve kaynak kaydı; öz değişim hattının G20 senaryoları.
