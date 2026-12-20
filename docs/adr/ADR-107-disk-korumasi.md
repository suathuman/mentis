> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-107: Disk koruması ve anlık kopyaların aktarılması

**Durum:** KARAR — 13 Kasım 2026. Dayanak: aynı gecenin olayı.

**Olay (13.11.2026, 01:00):** Mac'in diskinde 650 MB boş alan kaldı. Testler "disk G/Ç hatası" verdi, altyazı indirmesi durdu. Veritabanı bütünlük denetiminden sağlam çıktı. Nedeni akıl hocası oturumunun bir günlük birikimiydi: 18 veritabanı göçünün anlık kopyaları (4,8 GB), geçici test klasörleri ve altyazı çalışma kopyaları. Çözüm: SSD'de özdeşliği doğrulanan çalışma kopyaları kaldırıldı; en eski 16 anlık kopya SSD'ye kopyalandı, özetleri doğrulandı ve yerlerinde bağlantı bırakıldı. Hiçbir veri silinmedi.

## Karar
1. **Disk koruması:** boş alan 3 GB'ın altına inince çekirdek yeni iş başlatmaz; durum değişikliği kayda düşer ve sistem bunu öz değerlendirmede uyarı olarak görür. Sistem kendiliğinden dosya silmez.
2. **Anlık kopyalar:** her kendiliğinden yedekten sonra, en yeni ikisi dışındaki göç öncesi anlık kopyalar yedek hedefinin yanına kopyalanır, özeti doğrulanır ve yerinde bağlantı bırakılır.
3. **Çalışma verisi SSD'de:** kanal altyazıları doğrudan SSD'ye iner (`daten/kanal-altyazilari/`).

## Ders (akıl hocası için)
Kaynak tüketimini yalnız para ve kota olarak izledim; diski izlemedim. Uzun süren ve veri biriktiren işe başlamadan önce boş alan ölçülür ve çıktı baştan SSD'ye yönlendirilir.

**Testler:** `tests/test_oto_yedek.py`.
