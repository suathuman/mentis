> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-059: Kişisel dijital arşiv — yerel dosyalar şifreli, tekilleştirilmiş ve en katı sınıfta arşivlenir

**Durum:** KARAR — kullanıcı talimatı, 11 Kasım 2026: "tüm dijital ayak izimi de topla, planlardaki gibi" (`O-16`)

## Karar
- Arşivlenen her kaynak **kayıtlıdır**: kök klasör, amaç, saklama politikası, veri sınıfı (§8.2). Kayıt kontrol düzlemi değişikliğidir.
- Dosyalar parça parça AES-256-GCM ile şifrelenir, içerik özetiyle tekilleştirilir ve arşiv kökünde (MENTIS SSD, `MENTIS/privat/arsiv`) durur. Anahtar, veri anahtarından türetilir; kurtarma anahtarıyla geri kazanılır. Dizin kontrol veritabanındadır.
- **Sır dosyaları arşive alınmaz** (özel anahtarlar, `.env`, parola ve çerez depoları, anahtar zincirleri, bulut kimlik dizinleri): yalnızca adı ve "sır" nedeni dizine yazılır. Bu, "gizli dosyalar SSD'ye kopyalanmaz" kuralının uygulamasıdır.
- Yeniden üretilebilir gürültü (bağımlılık klasörleri, önbellekler, `.git` nesneleri, uygulama paketleri) taranmaz. 256 MB'tan büyük dosyaların yalnızca kaydı tutulur.
- Varsayılan sınıf **`RESTRICTED`**: arşiv içeriği hiçbir model sağlayıcısına ve hiçbir web sorgusuna gitmez (I-24). Arşivi ajanların kullanabilmesi için içerik türü bazında yeniden sınıflandırma gerekir; bu `O-17` kararıdır ve verilmedi.
- Alım artımlıdır, yarıda kesilirse sürer, simgesel bağ izlemez, içerik yazdırmaz.

## Kapsam (ilk koşu)
Ev dizini (Library hariç), Posta, Mesajlar, iCloud Drive, Notlar, Takvim, Safari, Chrome profili (parola ve çerez depoları hariç), Claude uygulama verisi ve MENTIS SSD'deki proje, belge ve oturum klasörleri. Sayılar: [değerlendirme](../hedef-degerlendirme.md).

## Kapsamda OLMAYANLAR
- **Bulut hesapları** (Gmail, Google Drive, Shopify, ödeme sağlayıcıları, sosyal hesaplar): yerelde olmayan veri bu bağlayıcıyla alınamaz. Yol: sağlayıcının resmî dışa aktarımı (ör. Google Takeout) → dosya olarak arşive alım. Posta'nın yerel deposu, Mac'e inmiş iletileri zaten içerir.
- Arşivden hafızaya (Memory) aktarım: metin çıkarma, varlık çözümleme ve sınıflandırma yoktur; arşiv şimdilik ham kanıt deposudur.
- Arşivden silme (kaynak iptali ve blob silme) komutu yoktur; silme günlüğüyle birlikte eklenmelidir.

## Riskler
- Arşiv, kullanıcının en hassas verisinin tek yerde toplanmış kopyasıdır. Koruması: şifreleme anahtarı (kök anahtar anahtar zincirinde), SSD'nin kendi şifrelemesi ve işçi sandbox'ının arşive erişememesi. Özerk kipte (ADR-058) Mac oturumuna erişen biri anahtara da erişir.
- Sır dışlama ad kalıplarına dayanır; içeriğinde sır bulunan sıradan adlı bir dosya (ör. bir not içine yapıştırılmış parola) arşive girer — şifreli olarak.

## Kapanma kanıtı
`tests/test_archive.py`; gerçek koşunun sayım ve örneklem doğrulaması.
