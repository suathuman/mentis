> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-038: Onaylar yerel yeniden kimlik doğrulama ve cihaz imzasıyla bağlanır

**Durum:** ÖNERİ [TASARIM] — kullanıcı onayı bekliyor (O-32)

## Bağlam
v1.0 user_identity'yi tanımlıyor ama onayı verenin gerçekten kullanıcı olduğunun nasıl kanıtlanacağını söylemiyordu.

## Karar
R3 onayı yerel yeniden kimlik doğrulama ister; R4 yalnızca Mac'te verilir; ses tek başına R3+ yetki değildir. Onay kaydı payload özetine, politika sürümüne ve süreye bağlıdır, cihaz anahtarıyla imzalanır ve tek kullanımlıktır.

## Değerlendirilen alternatifler
- Yalnızca uygulama oturumuna güvenmek: açık bırakılmış Mac'te herkes onay verebilir.
- Her işlemde kimlik doğrulama: onay yorgunluğu.

## Sonuçlar
- Onay ekranı arka uç kaydıyla kesinleşir (§17.6 ile uyumlu).
- Yerel kimlik doğrulama API'si ve özet standardı aday; doğrulanacak (O-36).

## Kapanma kanıtı
G43.
