> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-060: İlk gerçek model sağlayıcısı Claude Code'un başsız kipidir

**Durum:** KARAR (ilk sağlayıcı; karşılaştırma `O-23` açık) — 11 Kasım 2026

## Bağlam
Faz 2'nin (B) kısmı gerçek bir model ister. Yeni bir API anahtarı ve ayrı faturalama yerine, bu Mac'te zaten kurulu ve oturumu açık olan Claude Code'un başsız kipi denendi ve çalıştı.

## Karar
Model Gateway'in ilk gerçek bağdaştırıcısı `claude -p` çağrısıdır: araçlar kapalı (`--tools ""`), MCP ve ayar dosyaları yüklenmez, oturum kaydı tutulmaz, boş bir geçici dizinde ve daraltılmış ortamla çalışır. Model yalnızca metin üretir; dosyaya, ağa ya da komuta erişemez. Talimat sistem isteminde, içerik (güvenilmeyen veri blokları dahil) standart girdide gider.

Sağlayıcı kaydı: `PUBLIC` ve `INTERNAL` veri; modeller Claude Opus 5.5 (varsayılan), Sonnet 5.5, Haiku 5.5. Fiyatlar Anthropic liste fiyatlarıdır (USD/milyon belirteç); CHF kuru uydurulmadı, USD rakamı CHF olarak yazıldı (temkinli üst sınır). Abonelik kapsamındaki kullanım da liste fiyatından bütçeye yazılır.

## Bilinen sınırlar
- Çıktı belirteç üst sınırı komut satırından zorlanamıyor; istemle sınırlanır. Gerçek maliyet tahmini aşarsa rezervasyon kadar yazılır ve aşım denetim kaydına düşer.
- Kullanıcının planının türü ve kullanım sınırları doğrulanmadı (`O-29`); yoğun otomatik kullanım abonelik sınırlarına takılabilir.
- Başsız çağrı başına birkaç saniyelik başlatma yükü vardır; yüksek hacim için doğrudan API daha uygundur.
- İkinci bir sağlayıcıyla kalite/maliyet karşılaştırması yapılmadı (`O-23`).

## Kapanma kanıtı
`tests/test_claude_cli_adapter.py`; gerçek kurulumda uçtan uca bir çağrı: [değerlendirme](../hedef-degerlendirme.md).
