> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-049: Onay imzası Secure Enclave anahtarıyla, küçük bir Swift yardımcısı üzerinden atılır

**Durum:** KARAR (Faz 1) — onaylı uygulama planı adım 10; gerçek imzanın uçtan uca doğrulaması **elle tatbikat bekliyor**

## Bağlam
ADR-038 onayın yerel yeniden kimlik doğrulama ve cihaz imzasıyla bağlanmasını ister; yöntem [DOĞRULANACAK] idi (`O-36`, `O-47`). İmza anahtarı Python süreçlerinden okunabilirse onay taklit edilebilir.

## Karar
`apps/local_controller/mentis-auth` (Swift, yalnızca Command Line Tools ile derlenir) CryptoKit üzerinden Secure Enclave'de bir P-256 imza anahtarı üretir. Anahtar `.userPresence` erişim denetimi taşır: her imza için Touch ID ya da oturum parolasını donanım ister. Diskteki dosya yalnızca bu Mac'in Secure Enclave'inin kullanabileceği sarılı bir tutamaçtır. Guardian yalnızca kayıtlı açık anahtarla doğrular (ECDSA P-256 / SHA-256); özel anahtar hiçbir MENTIS sürecinde bulunmaz.

Onayın bağlandığı özet (RFC 8785 kanonik biçim üzerinden SHA-256): eylem kimliği, araç, manifest sürümü, hesap, hedef, **saklanan içerikten yeniden hesaplanan** payload özeti, isteyen görev/ajan ve türetilen risk sınıfı. Denetim sırası: biçim → cihaz → imza → eylem kimliği → içerik özeti → süre → politika sürümü → geçerlilik aralığı → yöntem ve kullanıcı varlığı → tek kullanım.

## Bu Mac'te doğrulananlar (11.11.2026)
- Yardımcı derleniyor; Secure Enclave ve biyometri kullanılabilir (`mentis-auth check`).
- Anahtar üretimi ve açık anahtarın okunması yetkilendirme (entitlement) gerektirmeden çalışıyor; var olan anahtar dosyasının üzerine yazılmıyor.
- İmza isteği kullanıcı varlığı olmadan imza **üretmedi** (sekiz saniye bekledi, zaman aşımıyla sonlandırıldı).

## Doğrulanmayanlar [DOĞRULANACAK]
- Touch ID ile atılan gerçek imzanın Guardian'da doğrulanması (kullanıcı başında olmalı).
- Oturum parolasına geri düşüş davranışı ve kapak kapalıyken davranış.

## Değerlendirilen alternatifler
- Anahtar zincirinde saklanan anahtar + `security` aracı: aynı kullanıcıdaki her süreç okuyabilir.
- Yalnızca `LAContext` ile kimlik doğrulayıp yazılım anahtarıyla imzalamak: imza anahtarı yine süreçte olur.

## Sonuçlar
- Otomatik testler sahte kimlik sağlayıcı (yazılım anahtarı, yalnızca test kipinde) kullanır.
- Yardımcı imzalanmamış bir ikilidir; aynı kullanıcıdaki kötü niyetli süreç yardımcıyı çağırabilir ama imza için kullanıcının parmağına yine ihtiyaç duyar. Kullanıcıya gösterilen neden metni yardımcıya çağıran tarafından verilir (`O-47` açık kalır: imzalanan içeriğin güvenilir gösterimi).

## Kapanma kanıtı
`tests/test_G43_approval.py` (sahte sağlayıcıyla 14 test); gerçek cihazla tatbikat: [gösterim kılavuzu](../faz-1-gosterim.md).
