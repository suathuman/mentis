> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-099: Çakışma uyarısı — kısıtla çelişen öğrenilmiş bilgi "KULLANMA" notuyla gider

**Durum:** KARAR — 12 Kasım 2026. Dayanak: sistemin kendi önerisi. "Öğrendiklerini nasıl daha iyi kullanırsın" sorusuna verdiği ilk yanıt: öğrendiği bir ilke teklife "garanti" yazmayı öneriyor; bu "sonuç garantisi verilmez" kuralıyla (I-27) çelişiyor ve çakışmayı işaretleyen bir mekanizma yok.

## Karar
1. Her öğrenilmiş ilke ve yöntem bir kez karar modeline sorulur (ADR-095): dört kısıt için ayrı evet/hayır olasılığı — sonuç/gelir garantisi önerme, izinsiz dış ileti önerme, sahte kanıt ya da kıtlık önerme, başkasının ürününü kopyalama önerme.
2. Olasılığı 0,70 ve üstü olan bilgi, işe verilen kanıt satırında "KISIT UYARISI — bu hâliyle KULLANMA" notuyla ve ilgili kuralla birlikte görünür. Bilgi silinmez: içindeki geçerli kısım (ör. teklifin öbür ögeleri) kullanılabilir.
3. Sözcük eşleşmesi kullanılmaz: "garanti" geçen 11 ilkenin çoğu tam tersini ("garanti verme") söylüyor.
4. Sistem öz değerlendirmede kaç bilginin denetlendiğini ve kaçının çeliştiğini görür.

## Sınırlar
- Uyarı ek bir katmandır. Asıl kapılar değişmedi: dış ileti izni Guardian'dadır, teklif metni `marketing.check_offer` ile denetlenir.
- Karar modelinin bu dört soruda doğruluğu ölçülmedi; ilk koşudan sonra işaretlenenler elle gözden geçirilecek ve eşik gerekirse değişecek.
- Denetlenmemiş bilgi işaretsiz gider (denetim koşu başına 120 kayıtla ilerler).

**Testler:** `tests/test_jev.py`.
