> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-109: Odak döngüsü ve karar kaydı

**Durum:** KARAR — 13 Kasım 2026. [Büyük geliştirme planı](../plan-2026-11-13-buyuk-gelistirme.md) adım 4–5. Kullanıcı talimatı: "MENTIS sürekli şu sorulara cevap aramalı: şu anda en değerli iş nedir, araştırmaya mı geliştirmeye mi test etmeye mi uygulamaya mı geçmeli, hangi görevler gereksiz zaman tüketiyor… Bu sorgulamalar yalnız metin üretimi olarak kalmamalı. Her önemli kararın dayanağı kaydedilmeli; gerçek sonuç ne oldu, ne öğrenildi."

## Odak döngüsü
Her öz değerlendirmede (altı saatte bir) sistem bir **odak kaydı** yazar: evre (araştır / geliştir / sına / uygula), en değerli en çok üç iş, bırakılacak ya da ertelenecek iş, kanıta dayalı gerekçe, ölçülebilir ölçüt ve **önceki odağa ne olduğu**. Önceki odak bir sonraki değerlendirmenin kanıtına girer; sistem hesabını vermek zorundadır. Ölçütsüz ya da gerekçesiz odak kaydedilmez ve bu, koşu özetinde görünür.

Odak **yetki doğurmaz ve iş başlatmaz**: seçilen iş olağan yoldan (öğrenme sorusu, gelişim önerisi, girişim önerisi, kullanıcıdan karar isteme) yürür. Değeri, sistemin dikkatini ve kullanıcının göreceği özeti tek yere toplamasıdır.

## Karar kaydı
Önemli bir seçim için: başlık, en az iki seçenek, seçilen yol, neden, doğrulanmamış varsayımlar, beklenen maliyet ve fayda, gözden geçirme tarihi. Süresi gelen karar öz değerlendirmenin önüne gelir; sistem gerçek sonucu ve dersi yazar; kapanmış kararların dersleri sonraki değerlendirmelerde görünür. Karar kaydını sistem (öz değerlendirmede, en çok iki) ya da kullanıcı ve akıl hocası (`mentis karar ekle`) yazar. Tek seçenekli "karar" kaydedilmez.

## Sınırlar
- Odak bir model çıktısıdır; "en değerli iş" yanlış seçilebilir. Düzeltici: önceki odağın hesabı ve kullanıcının panelde görmesi.
- Karar kaydı disiplin ister; her küçük seçim yazılmaz. Ölçüt: para, dış iletişim, mimari ya da bir günden uzun iş doğuran seçimler.
- Odak kaydının panelde gösterimi henüz yok (`mentis karar odak` ile okunur).

**Testler:** `tests/test_odak.py`.
