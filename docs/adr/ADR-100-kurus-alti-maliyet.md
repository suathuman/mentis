> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-100: Bir rappen'in altındaki model maliyeti birikerek yazılır

**Durum:** KARAR — 12 Kasım 2026.

**Gözlem:** karar modelinin (ADR-095) bir çağrısı yaklaşık 0,004 rappen tutuyor; her çağrı yukarı yuvarlanıp 1 rappen yazılıyordu. İlk gerçek koşuda 160 çağrı CHF 1,60 olarak kaydedildi (gerçeği bir rappen'in altında). Bu hızla 30 günlük CHF 5 izin sınırı 500 çağrıda dolacaktı.

**Karar:** fiyatı milyon belirteç başına CHF 0,10'un altındaki modellerde, bir rappen'in altındaki maliyet sağlayıcı başına biriktirilir; birikim 1 rappen'i geçince 1 rappen yazılır. Toplam hiçbir zaman 1 rappen'den fazla eksik sayılmaz. Öbür modellerde kural değişmez: her çağrı yukarı yuvarlanır (G17). Tahmin ve rezervasyon her durumda yukarı yuvarlanır.

**Testler:** `tests/test_limit.py`, `tests/test_G17_model.py`.
