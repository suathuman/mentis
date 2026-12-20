> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-119: Odak kuyruğu sürer — sabit profillerle, yalnız kısarak

**Durum:** KARAR — 14 Kasım 2026. Kullanıcı talimatı (13.11 denetimi): "MENTIS'in kendi odak kararları gerçek görev kuyruğunu yönlendirmeli."

## Bağlam
MENTIS iki odak kaydında da "genel öğrenme hacmini bırak" dedi (13.11 03:30 ve 19:02). Üreticiler odak kaydını okumadığı için kuyruk aynı hızla öğrenme üretti.

## Karar
1. Odak kaydının evresi (arastir, gelistir, sina, uygula) `domains/core/focus.PROFILES` içindeki sabit profillerden birini seçer. Profil üç şeyi belirler:
   - koşu başına çalışma notu tavanı;
   - öğrenme sorusu çarpanı (≤ 1);
   - yeni kaynak dalgasının kendiliğinden açılıp açılmayacağı ve öğrenmenin girişim (para) sorularıyla sınırlanıp sınırlanmayacağı.
2. Profil yalnızca **kısar**. Hiçbir profil varsayılan üretimin üstüne çıkamaz, izin ya da bütçe değiştiremez (I-02, I-03).
3. Odak kaydı 36 saatten eskiyse varsayılan profil geçer; kullanıcının eklediği sorular her evrede sıradadır.
4. Kullanıcının doğrudan komutları (`mentis yap`) MENTIS'in kendine koyduğu günlük Claude payına takılmaz. Gerçek hesap limiti beklemesi onlar için de geçerlidir.

**Testler:** `tests/test_odak.py`, `tests/test_limit.py`.
