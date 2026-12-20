> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-043: Tüzel kişi adına bağlayıcı işlem R4'tür ve temsilci onayı ister

**Durum:** ÖNERİ [TASARIM] — kullanıcı onayı bekliyor (O-32)

## Bağlam
ADR-033 ile sözleşme tarafı, kullanıcının kayıtlı direktörü olmadığı bir şirket oldu. v1.0 kimlik zincirinde şirket yetkilisi yoktu.

## Karar
Kimlik zincirine entity_officer_identity eklenir. MENTIS taslak hazırlar; şirketi bağlayan her işlem R4'tür ve yetkili temsilcinin kayıtlı onayını veya süreli yazılı yetki devrini ister.

## Değerlendirilen alternatifler
- Kullanıcı onayını yeterli saymak: hukuki geçerliliği doğrulanmadı.

## Sonuçlar
- Hangi işlemin hukuken direktör imzası gerektirdiği doğrulanana kadar en katı yorum geçerlidir (O-30).

## Kapanma kanıtı
G45; O-30.
