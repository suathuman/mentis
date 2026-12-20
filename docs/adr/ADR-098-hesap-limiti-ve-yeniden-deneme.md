> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-098: Hesap kullanım limiti — bekle, düşürme, ücret yazma; düşen iş üç kez denenir

**Durum:** KARAR — 12 Kasım 2026. Dayanak: aynı günkü olay.

## Olay (12.11.2026, 17:00–19:10)
Kanal çalışması koşu başına 24 not görevi başlatınca kullanıcının Claude hesabının 5 saatlik kullanım limiti doldu. Sistem model çağrılarını bu hesaptan yapar; hesap kullanıcının kendi kullanımıyla **paylaşılır**.
- Limit hatası "istek gönderildi, yanıt kayıp" sayıldı: 150'den fazla çağrı hiç işlenmediği hâlde tahmini maliyetle giderleştirildi (yaklaşık CHF 14 hayalî gider).
- Görevler düştü; tek yeniden deneme hakkı da aynı limite çarptı: 47 not paketi, 8 öğrenme sorusu ve ölçüm kolları iki kez düştü.
- Üç saat boyunca hiçbir öğrenme yapılmadı; sistem bunu fark edip durmadı.
- Ayrı hata: karar modeliyle fırsat eleme görevleri yanlış projeye bağlandığı için ilan metnine erişemedi (62 görev reddedildi; maliyet yok).

## Karar
1. **Limit hatası gönderilmemiş sayılır:** bağdaştırıcı limit iletisini tanır; maliyet yazılmaz.
2. **Bekleme:** limit görülünce açılacağı ana kadar (ileti söylüyorsa o an, yoksa 30 dakika) Claude'a giden işler alınmaz; sırada bekler, düşmez. Başka sağlayıcının işleri (karar modeli) sürer.
3. **Üç deneme:** düşen öğrenme sorusu, çalışma paketi ve eleme görevi en çok üç kez açılır. Çalışma hattı, notu eksik paket varken senteze geçmez.
4. **Paylaşılan hesap:** çalışma hattı koşu başına 12 görevle sınırlandı (24'ten). Hesabın kullanım yüzdesi dışarıdan okunamıyor; bu bir tahmindir ve kullanıcının kendi kullanımına yer bırakmak içindir.
5. **Faturalama türü netleşti:** hesap sabit ücretli aboneliktir (5 saatlik limit bunun göstergesi). Model çağrılarının ek nakit maliyeti yoktur; gerçek kısıt kotadır. Bütçe kayıtları liste fiyatıyla muhasebe değeri olarak tutulmaya devam eder (O-29 bu yönde kapanabilir; kullanıcı onayı bekler).

## Düzeltilmeyen
Hayalî giderler defterden silinmedi: defter yalnız eklenir (I-12 çizgisi). Aylık tavan açısından temkinli yönde bir hatadır; raporlarda "yaklaşık CHF 14'ü işlenmemiş çağrıdır" notu düşülür.

**Testler:** `tests/test_limit.py`, `tests/test_study.py`, `tests/test_surekli_olcum.py`.
