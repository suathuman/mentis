> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-102: Öğrenilenlerin kalıcılığı — kapsam denetimi ve kendiliğinden yedek

**Durum:** KARAR — 12 Kasım 2026. Kullanıcı talimatı: "Burhan videolarındaki bilgilerin hepsini kesin kaydettiğinden emin ol; sürekli kullanılacak."

## Kapsam denetimi (12.11.2026, 21:40)
- Kısa videolar: 240 altyazılı videonun 240'ı notlarda bağlantısıyla geçiyor. 150'sinin yöntem kaydı var; kalan 90'ı aynı metnin yeniden yüklenmiş kopyalarıdır ve notlar bunları asıl videonun kaydına bağlar (kayıp değil).
- Uzun videolar: notu yazılan 48 paketteki 78 videonun 78'i notlarda ve yöntem kitaplığında. Kalan paketler sırada.
- Bilgi dört yerde durur: altyazı dökümleri (SSD), notlar ve raporlar (SSD, `dokumente/calisma/`), ilkeler ve yöntemler (kontrol veritabanı), veritabanının şifreli yedeği (SSD).

## Bulunan eksik ve karar
Veritabanı yedeği yalnız elle alınıyordu; son yedek o günün sabahındandı ve gün içinde öğrenilen her şey yedeksizdi. **Karar:** çekirdek, yedek hedefi erişilebilir olduğunda ve uçuşta iş yokken, son yedek altı saatten eskiyse şifreli yedeği kendisi alır ve geri okuyarak doğrular. Hata işi durdurmaz; kayda düşer ve bir saat sonra yeniden denenir.

**Testler:** `tests/test_oto_yedek.py`.
