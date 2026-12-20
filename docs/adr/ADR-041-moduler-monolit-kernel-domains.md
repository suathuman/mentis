> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-041: Modüler monolit; kernel/ ve domains/ ayrımı

**Durum:** ÖNERİ [TASARIM] — kullanıcı onayı bekliyor (O-32)

## Bağlam
§21.1 'own core / modular monolith'i [KARAR] olarak anıyor ama ADR kaydı yoktu. Repo yapısında core/ klasörü CORE alanıyla karışıyordu; docs/contracts ile contracts/ çiftti.

## Karar
İlk sürüm modüler monolittir; ortak çekirdek kernel/, alanlar domains/ altındadır; sözleşmeler yalnızca contracts/'tadır.

## Değerlendirilen alternatifler
- Mikroservisler: tek geliştirici için işletme yükü.
- v1.0 adlandırmasını korumak: sürekli karışıklık.

## Sonuçlar
- Monolit kararı v1.0'da zaten vardı; bu ADR yalnızca kaydeder ve adlandırmayı düzeltir.
- Kritik dış etkiler için ayrı süreç sınırı hâlâ mümkündür.

## Kapanma kanıtı
Repo iskeleti §21.2 ile eşleşir.
