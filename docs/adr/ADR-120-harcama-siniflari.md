> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-120: Harcama sınıfları — nakit, abonelik payı, işlenmemiş

**Durum:** KARAR (yalnız raporlama) — 14 Kasım 2026.

## Karar
Kazanç İstasyonu harcamayı üç sınıfta ayrı gösterir. Defter ve toplam değişmez.
- **nakit:** gerçekten cepten çıkan para (bugün yalnız karar modeli, CHF 1.78);
- **abonelik payı:** Claude/Codex liste fiyatıyla muhasebe, nakit değil (CHF 30.14);
- **işlenmemiş:** yanıtı hiç gelmemiş çağrı — limit, yeniden başlatma, disk (CHF 21.89).

İç teklif taslağı görevleri satış hattının "teklif taslağı" sayısına girer.

## Açık (kullanıcı kararı)
CHF 300 tavanına hangi sınıfların sayılacağı bir dokunulmazın yorumudur; değiştirilmedi. Bugün üçü birden sayılıyor.

**Test:** `tests/test_finans_ayrim.py`.
