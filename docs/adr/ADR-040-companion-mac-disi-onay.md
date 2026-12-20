> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-040: Companion: Mac dışı onay ve durdurma

**Durum:** ÖNERİ [TASARIM] — kullanıcı onayı bekliyor (O-32)

## Bağlam
Mission Control yalnızca masaüstü uygulaması; Mac kapalıyken bulut işi onay beklerse kanal yoktu. 'UI çalışmasa bile stop' için mekanizma tanımsızdı.

## Karar
Aşama A'da Companion yok (Mac kapalıyken iş koşmaz). Aşama B'de kontrol düğümü minimal bir web arayüzü sunar: onay kartları ve stop düzeyleri. R4 uzaktan onaylanamaz; RESTRICTED içerik gösterilmez. Arayüzsüz stop: CLI, Companion, son çare sağlayıcı panelinden anahtar iptali.

## Değerlendirilen alternatifler
- Yerel mobil uygulama: maliyet ve bakım.
- E-posta/mesajla onay: kimlik ve payload bağlama zayıf.

## Sonuçlar
- Companion ikinci otorite değildir; yalnızca Guardian Registry'ye istek gönderir.
- Parolasız kimlik yöntemi aday (O-36).

## Kapanma kanıtı
G34, G43 (uzaktan senaryolar).
