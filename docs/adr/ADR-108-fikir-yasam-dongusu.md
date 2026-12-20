> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-108: Fikir yaşam döngüsü ve panelden ekleme

**Durum:** KARAR — 13 Kasım 2026. [Büyük geliştirme planı](../plan-2026-11-13-buyuk-gelistirme.md) adım 3. Kullanıcı talimatı: "Panelden doğal dilde fikir, proje, hedef, araştırma konusu, bağlantı ekleyebilmeliyim; sohbet geçmişinde kaybolmasın. 'Şimdilik sadece aklımda, sakla' dediğimde girişime dönüştürmesin: fikir ile talimat arasındaki farkı bilsin."

## Karar
1. **Tek depo:** fikir, mevcut fikir kaydıdır (hafıza kaydı, CONFIDENTIAL). Üstüne üç bilgi eklenir: **tür** (iş fikri, proje, kişisel hedef, araştırma konusu, özellik isteği, kaynak, düşünce), **niyet** (sakla, araştır, değerlendir, uygula) ve **aşama**.
2. **Aşamalar:** yakalandı → anlaşıldı → araştırılıyor → değerlendirildi → önerildi → onaylandı → planlandı → yürütülüyor → doğrulanıyor → tamamlandı; yan durumlar: duraklatıldı, reddedildi. Her geçiş kimin yaptığı ve notuyla kayıtlıdır.
3. **Fikir talimat değildir:** hiçbir niyet görev ya da yetki doğurmaz. "Sakla" yalnız kayıttır; işlere giden kanıt satırında "YALNIZ KAYIT: bunun için iş başlatma" notuyla görünür. "Araştır" fikri öğrenme sorusu olarak müfredatın başına koyar (kişisel bilgi içeriyorsa koymaz ve bunu kayda yazar). "Uygula" bile olağan görev, izin ve onay yolundan geçer.
4. **Onay kullanıcınındır:** onaylandı, duraklatıldı ve reddedildi geçişlerini yalnız kullanıcı yapar; sistem kendi kendine onaylayamaz.
5. **Niyet tahmini temkinlidir:** tür ve niyet belirtilmezse kod anahtar sözcükle tahmin eder; "uygula" asla tahmin edilmez.
6. **Panel:** yerel ekranda "Fikir ekle" sayfası (`/fikir`): giriş kutusu, niyet ve tür seçimi, kayıtlı fikirlerin aşaması ve geçmişi, onayla / duraklat / reddet düğmeleri.

## Panelin yazma yolu ve güvenliği
Yerel sunucu o güne kadar yalnız okuyordu. Yazma için: (a) sunucu veritabanına kendisi yazmaz, komut satırıyla **aynı** yolu (`mentis fikir`) çağırır; (b) metin komut argümanı olarak değil standart girdiden verilir; (c) istek aynı kökenden gelmeli, JSON olmalı ve sunucunun o oturum için ürettiği belirteci taşımalıdır — başka bir web sayfası yerel adrese istek gönderip fikir ekleyemez; (d) panelden yalnız üç aşama değişikliği yapılabilir. Sunucu yalnız 127.0.0.1'i dinler.

## Sırada (bu kararın dışında)
Sistemin fikirleri kendi değerlendirip "değerlendirildi" ve "önerildi" aşamalarına taşıması (odak döngüsüyle birlikte); duraklatılan ve reddedilen fikirlerin 30 günde bir yeniden değerlendirilmesi; panelde soru–yanıt (model çağrısı gerektirir).

**Testler:** `tests/test_fikir_dongusu.py`.
