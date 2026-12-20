> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-113: Beceri merdiveni — yöntemden sınanmış beceriye

**Durum:** KARAR — 13 Kasım 2026. [Büyük geliştirme planı](../plan-2026-11-13-buyuk-gelistirme.md) adım 8 (ilk iki basamak). Kullanıcı talimatı: "Yüzlerce video izlemesi tek başına başarı değil. Yeni bir yöntem öğrenirse: neyi amaçladığını anlamalı, hangi işletmeler için uygun olduğunu belirlemeli, hangi koşullarda başarısız olabileceğini analiz etmeli, gerekli araçları tespit etmeli, güvenli bir test hazırlamalı, sonuçlarını değerlendirmeli, işe yarıyorsa yeniden kullanılabilir bir skill oluşturmalı. Bir becerinin öğrenildiğini yalnız bilgi kaydı değil, çalıştırılabilmesi ve sonuçlarının ölçülebilmesi göstermeli."

## Basamaklar
1. **Yöntem:** kitaplıktaki metin (ADR-096).
2. **Taslak:** sistem her öğrenme koşusunda, yürürlükteki girişimlerle en ilgili ve henüz ele alınmamış bir yöntemi beceri taslağına çevirir: amaç, uygun olduğu durum, başarısız olabileceği koşullar, gereken araçlar (maliyet ve kaynakla), en az üç uygulanabilir adım, **yalnız iç ortamda** yapılabilir sınama planı, başarı ölçütü, durma koşulu, kısıt durumu ve güncellik. Taslağı yazan model web'de yöntemin bugün hâlâ geçerli olup olmadığını araştırır.
3. **Sınandı / beceri:** sınama kaydı olan taslak. **Bu basamak henüz kurulmadı**; bugün her kayıt "taslak"tır ve işlere "SINANMAMIŞ TASLAK" notuyla gider.

## Kurallar
- Eksik taslak (adım, sınama planı, ölçüt ya da kısıt durumu olmayan) kaydedilmez. Sonuç garantisi içeren adım taslağa giremez.
- Kısıt durumu üç değerdir: uygulanabilir, izin gerekir (ör. dış ileti), yasak. "Yasak" taslak işe verilmez; çakışma uyarısı taşıyan yöntem taslaklanmaz.
- Taslak yazmak yetki doğurmaz. Sınama ayrı görevdir; dış etkisi olan sınama izin ve onay ister (Capability Factory ve Guardian kuralları aynen geçerli).
- Kaynak sicili "beceri taslağı" ve "sınanmış beceri" sayılarını ayrı gösterir.

## Sırada
Sınama basamağı: taslağın sınama planını mevcut teslimat hattıyla (yalıtılmış ortam, gizli kabul ölçütü) koşturmak ve sonucu kayda yazmak; başarılı olanın "beceri"ye yükselmesi; kullanımdaki sonuçlara göre emekliye ayırma.

**Komut:** `mentis yontem beceri`. **Testler:** `tests/test_beceri.py`.
