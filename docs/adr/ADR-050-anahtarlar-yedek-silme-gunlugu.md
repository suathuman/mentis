> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-050: Faz 1 anahtar düzeni, şifreli yedek biçimi ve bağımsız silme günlüğü

**Durum:** KARAR (Faz 1) — onaylı uygulama planı adım 11, kararlar K2 ve K3; ADR-039'dan bir sapma içerir

## Karar
- **Kök anahtar** macOS oturum anahtar zincirindedir; veritabanında yoktur.
- **Veri anahtarları** amaç başına rastgeledir (`control_payloads`, `backup`, `tombstones`) ve iki kez sarılır: kök anahtarla ve kurtarma anahtarıyla (AES-256-GCM, `cryptography` kütüphanesi).
- **Kurtarma anahtarı** 256 bit rastgeledir, kurulumda bir kez gösterilir, hiçbir yere yazılmaz. Kurtarmada yeni kök ve yeni kurtarma anahtarı üretilir; eski kökün sardığı kayıtlar ve eski onay cihazları geçersizleşir.
- **Eylem içerikleri** (payload) veritabanında `control_payloads` anahtarıyla şifreli durur.
- **Yedek:** tutarlı anlık kopya → bütünlük denetimi → tek parça AES-256-GCM → hedefe atomik yazma → geri okuyup çözerek doğrulama. Başlık yalnızca sarılı anahtarları taşır. Geri yükleme mevcut dosyayı silmez; ardından silme günlüğü uygulanır, yarım eylemler mutabakata alınır ve GLOBAL durdurma konur.
- **Silme günlüğü** (`O-44`): silmeler ve izin/cihaz iptalleri, veritabanından bağımsız, şifreli ve zincirleme özetli bir günlüğe **önce** yazılır; yerel kopyanın yanında yedek hedefinde ikinci kopya tutulur.

## Sapma (K2)
ADR-039 "kontrol veritabanı ayrı anahtarla şifreli" der. Faz 1'de canlı veritabanı dosyasının durağan şifrelemesi FileVault'a dayanır (bu Mac'te açık); yalnızca payload'lar ve yedekler MENTIS anahtarlarıyla şifrelidir. Görev kayıtları, denetim kaydı ve izinler canlı dosyada düz metindir.

## Bilinen sınırlar
- Anahtar zincirindeki kök anahtarı aynı kullanıcıdaki süreçler okuyabilir (`O-46`).
- Yedek hedefi tektir ve site dışı değildir (`O-14`). Hedef bağlı değilken yapılan silme/iptal yalnızca yerel günlüğe yazılır; Mac o arada kaybolursa o kayıt yedekten geri gelebilir. Komut bunu açıkça bildirir.
- Kaba kuvvet sınırı (üç yanlıştan sonra katlanan bekleme) sayaç dosyasına dayanır; dosyaya erişen biri sayacı sıfırlayabilir. Asıl koruma anahtarın 256 bit oluşudur.
- Yedek tek parça şifrelenir; çok büyük veritabanları için parça parça şifreleme gerekir.

## Kapanma kanıtı
`tests/test_G35_backup.py`, `tests/test_G44_recovery.py`. Ölçüm: [Faz 1 raporu](../faz-1-rapor.md).
