> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-123: Geri yükleme tatbikatı

**Durum:** KARAR — 14 Kasım 2026. Kullanıcı talimatı: "yedeklerin gerçekten geri yüklenebildiğini test et".

## Karar
`mentis backup tatbikat [dosya]` şu adımları yürütür:
1. Yedeği çözer ve özetini doğrular.
2. Düz kopyayı SSD'deki geçici bir klasörde salt okunur açar ve bütünlüğünü denetler.
3. Tablo ve satır sayılarını canlı veritabanıyla karşılaştırır.

Gerçek kurulum, anahtar deposu ve yedek sıra sayacı değişmez. Geçici kopya iş bitince kaldırılır. Sonuç denetim kaydına yazılır.

**İlk sonuç (13.11 23:13):** GEÇTİ. 22:33 yedeği, bütünlük tamam, 87 tablo, 1.008.106 satır (canlı 1.009.433), 5,3 sn.

**Test:** `tests/test_G35_backup.py::test_restore_drill_…`.
