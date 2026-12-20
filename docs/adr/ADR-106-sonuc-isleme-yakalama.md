> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-106: Sonuç işleme geçmiş koşuları yakalar

**Durum:** KARAR — 13 Kasım 2026. Dayanak: gece kontrolünde görülen hata.

**Hata:** bir ritmin görevleri kendi saat dilimi içinde bitmezse (hesap limiti beklemesi, uzun kuyruk), o dilimin sonuç işleme ritmi hiç çalışmıyordu: bağlı ritim yalnız *şimdiki* dilime bakıyordu. 12 Kasım 22:00, 23:00 ve 13 Kasım 00:00 koşularının çıktıları (çalışma notları, karar modeli etiketleri, rapor sonrası sorular) üretildi ama dosyaya, yöntem kitaplığına ve müfredata yazılmadı. Veri kaybı yoktu: çıktılar görev kayıtlarında duruyordu.

**Karar:** bağlı ritim, öncülünün son yedi gündeki işlenmemiş ve bütün işleri bitmiş en eski koşusunu işler. Her denetimde en çok bir koşu işlenir; sıra eskiden yeniye doğrudur. İşleri hâlâ süren koşu atlanır ve sonraki denetimde yeniden bakılır.

**Ders:** "sürekli döngü" tasarlanırken işlerin dilimi aşabileceği sınanmamıştı; mevcut test işleri aynı dilim içinde bitiriyordu. Yeni test dilimi aşan işi sınar.

**Testler:** `tests/test_rhythm.py`.
