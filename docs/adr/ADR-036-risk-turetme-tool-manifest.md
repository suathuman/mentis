> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-036: Riski yalnızca Guardian türetir; Tool Manifest

**Durum:** ÖNERİ [TASARIM] — kullanıcı onayı bekliyor (O-32)

## Bağlam
v1.0 Action örneğinde risk.level alanı isteği yapan ajanın nesnesindeydi. Ajan kendi riskini beyan ederse deterministik PDP anlamsızlaşır.

## Karar
Her araç sürümlü bir Tool Manifest ile kayıtlıdır. Risk = max(manifest tabanı, gerçek parametrelere uygulanan kural tablosu). Ajanın risk_hint'i yalnızca yükseltebilir. Manifestsiz araç çağrılamaz.

## Değerlendirilen alternatifler
- LLM tabanlı risk sınıflayıcı: deterministik değil, kandırılabilir.
- Araç adına sabit risk: aynı aracın farklı parametrelerle çok farklı etkisi olur.

## Sonuçlar
- Yeni araç eklemek manifest yazmayı gerektirir.
- Eşikler tanımlanana kadar en katı yorum uygulanır (O-05).

## Kapanma kanıtı
G41.
