> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-042: Bütçe rezervasyonu Guardian'da, gerçekleşen gider Finance Ledger'da

**Durum:** ÖNERİ [TASARIM] — kullanıcı onayı bekliyor (O-32)

## Bağlam
Bütçe üç yerde geçiyordu (Budget Governor, Portfolio Allocator, Finance) ama rezervasyon defterinin sahibi §3.3 tablosunda yoktu. Finance yalnızca ventures/ altındaydı, oysa Guardian ve Evolution da kullanıyor.

## Karar
Limitler ve rezervasyonlar Guardian Budget Governor'da kanoniktir; gerçekleşen gider ve gelir Finance Ledger'da kanoniktir; ikisi uzlaştırılır. Portfolio Allocator yalnızca öneride bulunur. Finance Ledger ortak çekirdektedir.

## Değerlendirilen alternatifler
- Tek defter: yetkilendirme (önce) ile muhasebe (sonra) farklı tutarlılık ister.

## Sonuçlar
- CORE ve EVOLUTION giderleri de aynı deftere düşer; sistem maliyeti VENTURES kârından ayrı görülür.

## Kapanma kanıtı
G06, G27, G28.
