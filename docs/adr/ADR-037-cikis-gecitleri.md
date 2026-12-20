> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-037: Tüm çıkış üç geçitten: Action, Model, Fetch

**Durum:** ÖNERİ [TASARIM] — kullanıcı onayı bekliyor (O-32)

## Bağlam
v1.0 diyagramında Cognition (model çağrıları), Discovery (web) ve alan iş akışları Guardian'a bağlı değildi. Özel veriyi model sağlayıcısına göndermek de veri aktarımıdır.

## Karar
Work Plane'deki süreçler ağa doğrudan çıkamaz. Dış etki Action Gateway'den, model çağrısı Model Gateway'den, salt-okuma web erişimi Fetch Gateway'den geçer; üçü de PDP kararına ve veri sınıfı × hedef matrisine bağlıdır.

## Değerlendirilen alternatifler
- Yalnızca 'yüksek etkili' araçları denetlemek (v1.0): veri sızıntısı yolunu açık bırakır.
- Tek birleşik proxy: model çağrılarının maliyet/redaksiyon ihtiyacı farklıdır.

## Sonuçlar
- Her model çağrısı kayıt ve maliyet rezervasyonu taşır.
- macOS'ta sandbox ağ kısıtı yöntemi doğrulanmadı (O-36).

## Kapanma kanıtı
G42.
