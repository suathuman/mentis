> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-110: Fırsat kartı — 18 ölçüt, kanıt düzeyi, erken eleme

**Durum:** KARAR — 13 Kasım 2026. [Büyük geliştirme planı](../plan-2026-11-13-buyuk-gelistirme.md) adım 6. Kullanıcı talimatı: "Her fırsat için gerçek müşteri ihtiyacı, ödeme isteği, erişilebilir pazar, rekabet, ilk tahsilata süre, edinme ve teslim maliyeti, marjlar, tekrar gelir, sermaye ve en kötü kayıp, mevzuat, fırsat maliyeti… araştırılsın. Büyük pazar rakamlarına ya da YouTube'da gösterilen ciroya dayanarak karar verilmesin. Düşük potansiyelli işler erken elensin, ama kanıtsız reddedilmesin."

## Karar
1. **Üçüncü rol: analist.** Girişim gözden geçirmesi artık üç adımlıdır: kurucu önerir, eleştirmen çürütür, analist eleştirmenden geçen her girişimin **fırsat kartını** doldurur.
2. **Kart:** 18 ölçüt; her biri kısa değer, **kanıt düzeyi** ve dayanak taşır. Düzeyler: ÖLÇÜM (sistemin kendi kaydı), KAYNAKLI (bağımsız, kaynağı gösterilen), TEK KAYNAK (tek anlatıcının iddiası), VARSAYIM, BİLİNMİYOR. Analistin yazmadığı ya da tanınmayan düzeyle yazdığı ölçüt **bilinmiyor** sayılır; iyimser doldurulmaz. Bir içerik üreticisinin gelir iddiası en çok "tek kaynak"tır.
3. **İki sepet:** her kart girişimi "yakın nakit" (90 günde ilk tahsilat gerçekçi) ya da "uzun vade" olarak etiketler. Kaynak payının oranı kullanıcı kararıdır (öneri %70 / %30); henüz uygulanmıyor.
4. **En ucuz deney:** kart, en kritik bilinmeyeni en çok CHF 20 ve bir haftada sınayacak tek deneyi başarı ve durma ölçütüyle yazar. İzinsiz dış ileti, sonuç garantisi ve kopyalama deney olamaz.
5. **Erken eleme kapısı:** ödeme isteği, ilk tahsilata süre ve en kötü kayıp ölçütleri kanıtsızken (varsayım, bilinmiyor ya da tek kaynak iddiası) girişim "fikir" aşamasının üstünde duramaz. Kapı yalnız aşamayı düşürür ve nedenini engel olarak yazar; girişimi silmez ya da reddetmez.
6. Kart özeti sistemin öz değerlendirme kanıtına girer; `mentis ventures kart <kimlik>` ile okunur.

## Sınırlar
- Kart yeni bilgi üretmez; var olan kanıtı sınıflar. Boş alanların dolması pazar radarı kaynaklarına ve gerçek deneylere bağlıdır.
- Analist de bir modeldir; düzeyi yanlış atayabilir. Düzeltici: dayanak alanı ve eleştirmenin aynı kanıtı görmesi. Kör karşılaştırmalı ölçüm sırada.
- Günlük gözden geçirmeye bir model çağrısı ekler (en güçlü model).

**Testler:** `tests/test_portfolio.py`.
