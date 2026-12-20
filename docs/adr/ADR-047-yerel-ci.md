> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-047: CI yereldir: `make check` ve commit kancası

**Durum:** KARAR — kullanıcı onayı 11 Kasım 2026

## Bağlam
Faz 1 adım 1 CI ister; kullanıcının kalıcı kuralı onaysız uzak depoya göndermeyi yasaklar.

## Karar
CI yereldir: `make check` sırasıyla `tools/check_spec.py`, `ruff check` ve `pytest` çalıştırır. `make hooks` aynı komutu git pre-commit kancası olarak kurar; denetim geçmeden commit olmaz.

## Değerlendirilen alternatifler
- Uzak CI (GitHub Actions): push gerektirir.

## Sonuçlar
- Bağımsız makinede doğrulama yoktur; temiz hesapta elle tatbikat (adım 14) bunun yerini kısmen tutar.

## Kapanma kanıtı
Bozuk bir örnekle `make check` sıfırdan farklı kodla çıkar.
