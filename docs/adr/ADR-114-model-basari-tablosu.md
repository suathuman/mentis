> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-114: Model seçiminin dayanağı — gerçek başarı tablosu

**Durum:** KARAR — 13 Kasım 2026. [Büyük geliştirme planı](../plan-2026-11-13-buyuk-gelistirme.md) adım 10 (ilk parça). Kullanıcı talimatı: "Ne zaman hangi modelin kullanılacağı sabit ve kör bir seçim olmamalı: kalite, doğruluk, maliyet, hız, gizlilik, gerçek görev başarısı birlikte değerlendirilmeli."

**Karar:** sistem, her iş türü için sağlayıcı ve model başına gerçek sonucu çağrı kayıtlarından hesaplar: çağrı sayısı, yanıt veren pay, sağlayıcıca işlenmeyen (hesap limiti), ortalama maliyet ve süre (`mentis model basari`). Bu tablo model seçiminin dayanağıdır.

**İlk okuma (son iki gün):** karar modeli (Jev) 1.600'den fazla çağrıda çağrı başına bir rappen'in çok altında ve bir saniyenin altında; çalışma notları orta modelde çağrı başına ortalama 11 rappen ve bir dakika, en güçlü modelde 44 rappen ve iki buçuk dakika; hesap limiti 199 çağrıyı işlenmeden bıraktı.

**Bu kararın dışında (sırada):** tablonun seçime bağlanması (kalite eşiğini geçen en ucuz model), çıktı kalitesinin tabloya girmesi (doğruluk denetimi puanı, kabul testi, kullanıcı kabulü) ve yeni sağlayıcılar (kullanıcı kararı: her biri ayrı anahtar ve ücret).
