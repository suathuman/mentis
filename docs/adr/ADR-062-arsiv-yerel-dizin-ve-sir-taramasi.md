> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-062: Arşivin yerel dizini, sır taraması ve kaynak kademesi

**Durum:** KARAR — 11 Kasım 2026

## Bağlam
Arşiv (ADR-059) yalnızca saklıyordu; içinde arama yapılamıyor, hangi parçanın bir modele gidebileceği de bilinmiyordu. ADR-061 iki kademe kararı verdi; bu ADR onun mekanizmasıdır.

## Karar
1. **Yerel dizin.** Metin, arşivdeki şifreli bloktan çıkarılır (düz metin, HTML/RTF/e-posta, Office belgeleri, PDF) ve SQLite FTS5 dizinine parça parça yazılır. Dizin dosyası arşiv kökünde (FileVault ile şifreli SSD) durur; kontrol veritabanına ve yedeklerine arşiv metni girmez. Dizin yalnızca içerik özetini bilir; dosya yolu sorgu anında çözülür.
2. **Sır taraması.** Her parça sır örüntülerine karşı taranır: özel anahtar bloğu, bulut/API belirteçleri, JWT, parola/anahtar ataması, kimlik bilgili adres, IBAN, kart numarası (Luhn). Sır içeren parça işaretlenir; aramada bulunur ama metni dönmez ve modele gidebilecekler arasında sayılmaz. Tarayıcı örüntü tabanlıdır: kaçırabilir. Sürümlüdür; sürüm artınca içerik yeniden taranır.
3. **Kaynak kademesi.** `archive_sources.egress_tier`: `LOCAL_ONLY` (varsayılan) ya da `EXCERPTABLE`. Değişiklik bir kontrol düzlemi değişikliğidir (`archive.source_tier`). Bir içerik birden çok kaynakta görünüyorsa en kısıtlayıcı kademe geçerlidir.
4. **Modele gidebilirlik** üç koşulun birlikte sağlanmasıdır: içeriğin tüm kaynakları `EXCERPTABLE`, parçada sır yok, ve çıkış matrisi (`I-24`) izin veriyor. Bu ADR ilk ikisini kurar. Üçüncüsü değişmedi: arşiv sınıfı `RESTRICTED`'dir ve matris bugün sağlayıcıya `RESTRICTED` veriye izin vermez. Yani bu adımdan sonra da arşivden hiçbir şey bir sağlayıcıya gitmez.

## Bilinen sınırlar
- Taranmış (resim) PDF'ler ve görsellerden metin çıkmaz; OCR yok.
- PDF'te ilk 150 sayfa, belge başına en çok 400.000 karakter dizinlenir.
- Sır taraması bir güvence değil, bir süzgeçtir; `EXCERPTABLE` kademesi bu yüzden yalnızca kullanıcının kendi ürettiği kaynaklara verilir.

## Kapanma kanıtı
`tests/test_archive_index.py`; gerçek kurulumda dizin sayımları: [değerlendirme](../hedef-degerlendirme.md).
