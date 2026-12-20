> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-128: Toplu talep ve kanıt düzeyleri; yedi günlük kalite ölçümü

**Durum:** KARAR — 14 Kasım 2026. Kullanıcı talimatı: "İş ilanı, ihale duyurusu, ayrılmış bütçe, kazanılmış sözleşme ve gerçekleşmiş ödeme farklı kanıt düzeyleridir; karıştırma."

## Karar
1. **Kanıt düzeyleri** (güçlüden zayıfa): gerçekleşmiş ödeme > kazanılmış sözleşme > ayrılmış bütçe > ihale duyurusu > iş ilanı. Kartlar hangi düzeye dayandığını yazar. Kazanılmış sözleşme gerçekleşmiş ödeme değildir.
2. **Toplu talep pilotu:**
   - `mentis ventures talep-pilot` mevcut UK Contracts Finder izniyle son 12 günün sözleşme ve ihale kayıtlarını çeker (24 istek, model yok, ücret 0, salt okunur).
   - `mentis ventures talep` kodla CPV kategorisi başına farklı alıcı, düzey dağılımı ve değer toplar.
   - Kâşif bu tabloyu ilk veri bloğu olarak alır. Kamu alımı tek bir pazar türüdür; kartlar ona bağlanmaz.
3. **Kart kalitesi:** her karta alıcı sayısı, talep düzeyi, tekrar, avantaj açığı, kâr tahmini ve doğrulama maliyeti eklenir. "Tam nitelikli kart" ≥3 farklı alıcı, kazanılmış sözleşme ya da gerçekleşmiş ödeme ve tekrarlayan talep demektir.
4. **Yedi günlük ölçüm** (`mentis ventures olcum7`): kart kalite boyutları, hakem v2 beceri sınamaları, günlük yeni ilke, bilgiyi kullanan iş, sağlayıcı başına başarı ve işlenmemiş çağrı, disk koruması olayı. Kart sayısı tek başına başarı değildir.
5. TED ve Stack Exchange için kaynak ve izin dosyaları yalnız **taslak** olarak `ops/radar/taslak/` altında. Kayıtlı ya da etkin değiller.

## Başlangıç (14.11)
- 5 kart, tam nitelikli 0.
- Günde ~430 yeni ilke (yeni sınırdan önce).
- Claude web araştırmasının başarısı %57, Codex'inki %97.

**Test:** `tests/test_talep.py`, `tests/test_kesif.py`.
