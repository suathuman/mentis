> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-131: İki gelir motoru (CASHFLOW / SCALE) — mevcut mimariye en az ekle

**Durum:** KARAR (uygulanan kısım) + PLAN (kalan) — 14 Kasım 2026. Kullanıcının stratejik talimatı.

## Mevcut mimariyle karşılaştırma (yeniden yapılmayanlar)
| İstenen | Zaten vardı |
|---|---|
| İki motor | Fırsat kartının iki sepeti: `yakin_nakit` / `uzun_vade` (ADR-110). CASHFLOW ve SCALE bunlara eşlendi. |
| Problem önce, profil ikinci aşamada | ADR-124 (kâşif profili görmez) |
| Video iddiası ≠ gerçek | Yöntemler "tek anlatıcı"; içindeki gelir sayıları kanıt sayılmaz (CITE); kart düzeyleri (ADR-110) |
| Bilgiden beceriye | Beceri merdiveni (ADR-113), iki aşamalı sınama (ADR-130) |
| CHF 300 = risk sınırı | ADR-130: toplam sermaye fırsatı elemez; ilk adım ≤ CHF 20 |
| Dış iletişim yok | Guardian; outbound kapalı |
| Kota disiplini | Günlük paylar (ADR-116/117), odak profili (ADR-119) |

## Uygulanan (14.11)
1. **Problem kartı:** "motor" alanı (CASHFLOW | SCALE) ve kullanıcının 14 sorusunun alanları: karar verici, gerçekçi fiyat, ilk teslimatın maliyeti ve süresi, en kötü kayıp, ürünleşme, gerekli izinler (alıcı, bütçe, neden biz, erişim ve tekrar zaten vardı).
2. **Kâşif yönergesi:** değer geliştirme kolaylığına değil, müşterinin net ekonomik faydasına, ödeme isteğine, erişilebilirliğe ve gerçekçi kâra göre ölçülür. Kanıtsız, kolay iş seçilmez; küçük ama değerli iş atılmaz; satış süresine kesin vaat yok.
3. **İki ayrı ölçü** (`motor_scores`): ilk satışa yakınlık (CASHFLOW boyutları) ve uzun vade potansiyeli (SCALE boyutları). Birbirine karıştırılmaz.
4. **Beceri seçimi:** yöntemden beceriye dönüşüm artık eski girişim kayıtlarına göre değil, **uçtan uca yetenek zincirine** (segment → problem → değer → rakip → tasarım → prototip → fiyat → edinme → teslim → pilot → ürün) ve son problem kartlarına göre seçilir. Zincir kapsamı ölçülür.
5. **Kanıt merdiveni ölçümü:** anlatıcı iddiası → bağımsız kaynak → teknik test → müşteri davranışı → kendi ölçümümüz.
   - Düzeltme: eski kuralla "kaynaklı" yazılmış **2.536 video notu ilkesi ZAYIF**'a çekildi (silinmedi). Geri alma listesi: `dokumente/ilke-yeniden-siniflama-2026-11-14.json`.

## Yalnız planlanan (izin ya da gerçek sonuç gerektirir)
- **Kendini finanse eden büyüme:** tahsil edilmiş nakit, vergi, iade, yükümlülük ve rezerv ayrıldıktan sonra yeniden yatırım. Bugün gelir 0 olduğu için uygulanacak bir şey yok. Tahmin edilen ya da tahsil edilmemiş kâr kullanılabilir nakit sayılmaz. Her yeniden yatırım kullanıcı onayı ve Guardian bütçesiyle olur.
- **Müşteri edinme:** strateji, segment, değer önerisi, teklif ve sayfa taslakları iç ortamda hazırlanabilir. Soğuk e-posta, mesaj, reklam, yayın ve satış ülke kuralları doğrulanmadan ve kullanıcı izni olmadan yapılmaz.
- **Gerçek pilot, tahsilat ve tekrar satış ölçümü:** dış iletişim ve sözleşme izni gerekir.

## Değişmeyenler
Guardian yetkileri, bütçe, dış iletişim yasağı, yedi günlük öneri duraklatması.

**Test:** `tests/test_kesif.py`, `tests/test_beceri.py`, `tests/test_principles.py`.
