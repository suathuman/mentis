> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-046: Faz 1 kontrol veritabanı SQLite; kontrol süreci ve işçi ayrı süreçlerdir

**Durum:** KARAR (yalnızca Faz 1 için) — kullanıcı onayı 11 Kasım 2026

## Bağlam
ADR-035 Aşama A tek Mac'tir. Görev dayanıklılığı (G02), idempotency (G03) ve outbox (G07) gerçek süreç öldürme testleri ister.

## Karar
Kontrol veritabanı Python standart kütüphanesindeki SQLite'tır: WAL kipi, `synchronous=FULL`, yabancı anahtarlar açık; dosya dahili diskte `~/Library/Application Support/MENTIS/` altındadır. Veritabanını yalnızca kontrol süreci (`mentisd`) ve `mentis` komutu açar. İşçi ayrı bir süreçtir, veritabanını açmaz, kontrol süreciyle Unix soketi üzerinden konuşur ve her yazmasında fencing token taşır. Canlı veritabanının durağan şifrelemesi Faz 1'de FileVault'a dayanır; yedekler ayrıca şifrelenir (uygulama planı K2 — ADR-039'dan bilinen sapma).

## Değerlendirilen alternatifler
- PostgreSQL: sunucu işletimi; tek Mac için gereksiz.
- SQLCipher: canlı dosyayı ayrı anahtarla şifreler ama derleme bağımlılığı getirir; Faz 2 öncesi yeniden değerlendirilir.
- Tek süreç: öldürme testleri anlamsızlaşır, işçi veritabanına doğrudan yazabilir.

## Sonuçlar
- Tek makine, tek yazıcı. Aynı macOS kullanıcısındaki kötü niyetli bir süreç dosyaya erişebilir (`O-46` açık kalır).

## Kapanma kanıtı
G02, G07, G36 senaryoları gerçek süreçlerle geçer.
