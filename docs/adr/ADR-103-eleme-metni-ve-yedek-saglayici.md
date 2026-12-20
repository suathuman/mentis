> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-103: Fırsat elemesinde doğru metin; adıyla istenen sağlayıcıda yedeğe düşülmez; limit düşüşü deneme sayılmaz

**Durum:** KARAR — 13 Kasım 2026. Dayanak: 12–13 Kasım gecesi gerçek kurulumdaki kontrol.

## Bulunan hatalar
1. **Eleme yanlış metni okuyordu (akıl hocasının hatası):** karar modeline fırsatın kendi metni yerine çekilen sayfanın tamamı (bazı kaynaklarda yüz ilanlık liste; 234.000 karaktere kadar) gönderiliyordu. Uzun olanlar reddedildi; kısa olanların 56 etiketi geçersizdi. **Etiketler silindi** (türetilmiş, yanlış veri) ve doğru metinle yeniden üretilecek.
2. **İlgisiz sağlayıcıya yedek:** bir sağlayıcı yanıt vermeyince geçit işi izinli başka sağlayıcıya deniyordu; not görevi karar modeline, eleme görevi yazan modele gidiyordu. İstek her seferinde gönderilmeden reddedildi (maliyet yok), ama asıl hata iletisi gizleniyordu.
3. **Limiti ilk fark eden görev** düşüyor ve deneme hakkı harcıyordu; bir not paketi üç hakkını böyle tüketti.

## Karar
1. Elemede durum, fırsat kaydının kendi metnidir (en çok 6.000 karakter). Karar modeline giden durum 60.000 karakterle sınırlıdır.
2. İş sağlayıcıyı adıyla istediyse yalnız o sağlayıcı denenir. Sağlayıcı adı vermeyen çağrılarda G17-S3 yedek sırası değişmedi.
3. Hesap limiti yüzünden düşen deneme, deneme hakkından sayılmaz (en çok 12 kimlik).

## Ders (akıl hocası için)
İlk Jev denemesinde doğru metni (`problem_hypothesis`) kullanmış, döngüye bağlarken farklı bir alan (ilk sinyal öğesi) seçmiştim; ikisinin aynı olduğunu varsaydım, bakmadım. Bir adım gerçek kurulumda ilk kez çalıştığında çıktısından en az beş örnek elle okunmadan "çalışıyor" denmez.

**Testler:** `tests/test_jev.py`, `tests/test_limit.py`.
