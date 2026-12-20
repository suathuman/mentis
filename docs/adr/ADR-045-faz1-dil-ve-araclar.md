> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-045: Faz 1 yalnızca Python ile yazılır

**Durum:** KARAR (yalnızca Faz 1 için) — kullanıcı onayı 11 Kasım 2026, [uygulama planı](../faz-1-uygulama-plani.md) K1

## Bağlam
§21.1'deki yığın [ADAY]'dır; Faz 1 iş planı her katman için en basit çalışan seçeneği ister. Bu Mac'te Python 3.14 kurulu, Rust kurulu değil, dahili diskte 12 GB boş alan var.

## Karar
Faz 1 kodu yalnızca Python 3.14 ile yazılır; tek istisna adım 10'daki küçük Swift kimlik doğrulama yardımcısıdır. Ortam uv + `pyproject.toml` + `uv.lock` ile sabitlenir; test pytest, biçim/lint ruff. G01-S3'teki "kullanılan her dil" Faz 1'de Python demektir.

## Değerlendirilen alternatifler
- Rust çekirdek + Python: iki dil, iki sözleşme doğrulayıcı, kurulum ve disk maliyeti; Faz 1 kapıları bunu gerektirmiyor.
- TypeScript arayüz: Faz 1 ekranı derleme zinciri gerektirmeyecek kadar küçük.

## Sonuçlar
- Güvenilir çekirdeğin Rust'a taşınması (`O-08`) açık kalır. Sözleşmeler dilden bağımsızdır ve testler senaryo kimliğiyle yazıldığı için taşıma yolu kapanmaz.
- Python süreçleri bellek güvenliği sağlar ama süreç içi yalıtım sağlamaz (`O-46`).

## Kapanma kanıtı
`make check` temiz geçer; `tests/test_G01_contracts.py`.
