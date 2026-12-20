> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-034: Şartname bölünmüş belge seti olarak tutulur

**Durum:** KARAR — kullanıcı, 10 Kasım 2026

## Bağlam
v1.0 tek dosyaydı (143 KB); bir oturumda tek seferde okunamıyordu ve içindekiler bağlantılarının 10'u bozuktu.

## Karar
Şartname kısa bir CLAUDE.md, bölüm başına bir docs/ dosyası, contracts/ altında tek kaynaklı sözleşmeler ve docs/adr/ altında kararlar olarak tutulur.

## Değerlendirilen alternatifler
- Tek dosya v1.1.
- Set + ondan üretilmiş birleşik dosya.

## Sonuçlar
- Claude Code her oturumda yalnızca ilgili dosyayı okur.
- Tutarlılık tools/check_spec.py ile denetlenir; denetim geçmeden değişiklik birleştirilmez.

## Kapanma kanıtı
tools/check_spec.py hatasız çalışır.
