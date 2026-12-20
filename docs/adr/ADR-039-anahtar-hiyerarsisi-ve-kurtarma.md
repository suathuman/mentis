> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-039: Kök anahtar, sarılı veri anahtarları, çevrimdışı kurtarma anahtarı

**Durum:** ÖNERİ [TASARIM] — kullanıcı onayı bekliyor (O-32)

## Bağlam
v1.0 şifreli arşiv ve yedek istiyor ama anahtarların nerede durduğunu ve Mac kaybında ne olacağını tanımlamıyordu.

## Karar
Kök anahtar Mac'in güvenli deposunda; arşiv, kontrol veritabanı ve yedek ayrı veri anahtarlarıyla şifreli ve kök ile sarılı; kurtarma anahtarı bir kez üretilir ve kullanıcı çevrimdışı saklar.

## Değerlendirilen alternatifler
- Anahtarı bulutta emanet tutmak: gizlilik ilkesiyle (ADR-011) çelişir.
- Kurtarma anahtarı olmadan: Mac kaybı = arşiv kaybı.

## Sonuçlar
- Kurtarma anahtarı kaybolursa arşiv geri getirilemez; kurulumda açıkça gösterilir.
- Geri yükleme gerçekten denenir.

## Kapanma kanıtı
G44 tatbikatı.
