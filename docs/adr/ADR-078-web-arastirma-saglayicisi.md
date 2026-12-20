> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-078: Web araştırması — mevcut Claude hesabının arama ve okuma araçlarıyla, yalnızca PUBLIC veriyle

**Durum:** KARAR — 12 Kasım 2026. Kullanıcı ADR-077'deki (a) yolunu seçti: "en kaliteli ama en ucuz yolunu bul".

## Karşılaştırma (12.11.2026 web taraması; rakamlar ikincil kaynaklardan, sağlayıcıların kendi sayfalarında doğrulanmadı)
| Yol | Ek maliyet | Hesap / anahtar | Not |
|---|---|---|---|
| **Claude Code'un kendi web araması ve sayfa okuması** | Ek ödeme yok (mevcut abonelik; `O-29` doğrulanmadı) | Gerekmez | Arama, okuma ve sentez tek adımda; denendi ve çalıştı |
| Tavily | Ayda 1.000 ücretsiz kredi; sonrası yaklaşık USD 8 / 1.000 | Yeni hesap ve anahtar | Yalnızca arama sonucu verir; okuma ve sentez ayrıca yazılmalı |
| Brave Search API | Ayda USD 5 kredi (yaklaşık 1.000 sorgu); eski ücretsiz katman kaldırılmış | Yeni hesap, kredi kartı; aşımda tavan yok | Aynı eksik |
| Exa, Serper | Küçük ya da belirsiz ücretsiz kredi | Yeni hesap ve anahtar | Aynı eksik |

## Karar
1. **Ayrı sağlayıcı kaydı:** `claude_code_research`. Aynı yerel Claude Code kurulumu; fark, yalnızca `WebSearch` ve `WebFetch` araçlarının açık olması. Dosya, komut, MCP ve başka araç yok; araç listesi kodda sabit, istekle genişletilemez.
2. **Yalnızca `PUBLIC` veri.** Sorgu metni arama servisine ve okunan sitelere gider; bu yüzden sağlayıcı kaydı yalnızca `PUBLIC` sınıfı kabul eder. Profil, fikir, arşiv alıntısı ya da müşteri verisi taşıyan bir görev bu sağlayıcıyı kullanamaz (I-24; çıkış matrisi `fetch_query`). Araştırma görevi başka veri taşımaz.
3. **Soru denetimi.** `mentis arastir "<soru>"` e-posta, telefon ya da hesap numarası içeren soruyu görev açmadan reddeder. Bu örüntü taramasıdır; ad ve adres gibi bilgileri yakalamaz — soruyu yazan sorumludur.
4. **Güvenilmeyen içerik (I-08).** Okunan sayfalar ve onlardan derlenen rapor güvenilmeyen veridir: rapor "model çıkarımı" olarak saklanır; sayfalardaki talimatlar uygulanmaz; modelin elinde zarar verebileceği araç yoktur.
5. **Kaynak zorunluluğu.** Rapor her iddiayı bağlantıyla verir; "bulunamayanlar" bölümü zorunludur; üçten az bağlantı gösteren rapor uyarıyla işaretlenir.
6. **Sınırlar.** İzin: VENTURES, 14 gün, günde en çok 15 araştırma, toplam en çok CHF 15 (liste fiyatı hesabıyla). Yetkiyi kullanıcı verir (`tools/arastirma_izni.sh`).

## Bilinen sınırlar
- Model çağrısı içindeki web okuması Fetch Gateway'den geçmez; Source Registry'ye sayfa bazında kayıt düşmez. Kayıt düzeyi: görev, soru, rapor ve rapordaki bağlantılar. Sayfa bazında denetim gerekirse ayrı bir arama API'si ve Fetch Gateway yolu yazılmalıdır.
- Raporun doğruluğu makinece denetlenmiyor: bağlantının iddiayı gerçekten desteklediği doğrulanmaz.
- Maliyet tahmini okunan sayfaları bilemez; gerçek belirteç kullanımı tahmini aşabilir (ADR-060). Deneme çağrısı: liste fiyatıyla yaklaşık USD 0,016.
- Girişim kayıtlarından otomatik soru üretimi yok: girişim metinleri profilden türediği için `PUBLIC` değildir. Soruyu şimdilik kullanıcı (ya da onun adına bu oturum) yazar; otomatikleştirme, soruyu kişisel veriden arındıran ayrı bir adım ister.

## Kapanma kanıtı
`tests/test_arastirma.py`; gerçek kurulumda ilk araştırma raporu: [değerlendirme](../hedef-degerlendirme.md).
