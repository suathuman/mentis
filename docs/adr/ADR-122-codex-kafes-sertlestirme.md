> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-122: Codex kafesinde süreç başlatma yasağı ve başlangıç kanaryası

**Durum:** KARAR — 14 Kasım 2026. Kullanıcı talimatı: "Codex izolasyonunu daha kapsamlı testlerle doğrula."

## Bağlam
13.11 kafesi `(allow default)` ile çalışıyordu. Komutların çalışamaması kafesin bir kuralı değildi; Codex'in iç sandbox'ının kafes içinde kırılmasının yan etkisiydi.

## Karar
1. Kafes süreç başlatmayı açıkça yasaklar. Yalnız Codex'in kendi kurulum klasöründeki ikililer çalışır; kabuk, `security` (Keychain) ve `cat` çalışamaz.
   - 14.11'de doğrulandı: üç komut da "Operation not permitted".
   - Canlı Codex çağrısı yanıt verdi ve ev klasörü ile TMPDIR'deki işaret dosyalarını okuyamadı.
2. Servis her başladığında ücretsiz bir kanarya koşar: kafes içinde kabuk ve dosya okuma denenir. Biri başarılı olursa Codex sağlayıcısı kapalı kurulur (ProviderDown) ve iş Claude'a ya da beklemeye düşer.

## Sınırlar
TMPDIR okuma yasağı Codex'in başlamasını engelledi (14.11 denemesi), bu yüzden eklenmedi. Okuma yolu olan kabuk zaten yasak. Ağ erişimi Codex'in kendisi için gerekli olduğundan açıktır.

**Test:** `tests/test_codex.py`.
