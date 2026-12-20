> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-066: Teslimat hattı — gizli kabul testleri, yalıtılmış koşu, kanıt kaydı

**Durum:** KARAR — 11 Kasım 2026

## Bağlam
`I-27`: teslim edilebilirliği kanıtlanmamış iş teklif edilmez. Kanıt, işi üretenin kendi beyanı olamaz.

## Karar
1. **Kabul testleri önce yazılır ve görev kaydında sabitlenir.** Modele yalnızca iş tanımı gider; testler ne modele ne işçiye verilir.
2. **Üretilen kod güvenilmeyen içeriktir.** Ağsız, kullanıcının klasörlerini (Belgeler, Masaüstü, İndirilenler, Kitaplık, Resimler, bağlı diskler) okuyamayan, yalnızca geçici dizine yazabilen bir sandbox'ta koşar. Yalıtım her koşudan önce bir kanaryayla doğrulanır; doğrulanamazsa kod çalıştırılmaz.
3. **Sınırlı yeniden deneme.** Testler geçmezse modele yalnızca test çıktısı (güvenilmeyen veri bloğu olarak) geri gider; en çok 4 deneme. Hiçbiri geçmezse görev başarısız kapanır.
4. **Kanıt kaydı.** Her deneme `delivery_proofs` tablosuna yazılır: tanım, test ve kod özetleri, deneme numarası, yalıtım doğrulaması, geçti/kaldı. Yalnızca geçen ve yalıtımı doğrulanmış kayıt kanıt sayılır.
5. **Değerlendirmeye bağlanma.** Fırsat değerlendirmesinde "teslim edilebilirlik" ayrı bir boyuttur: ilandaki beceri alanlarının kaçında kanıt olduğu. Ön koşul kapısı yalnızca ilandaki TÜM alanlar kanıtlıysa açılır.

## Bilinen sınırlar
- Kanıt, o işin o testlerden geçtiğini gösterir; alanın tamamında yetkinliği göstermez. Bugünkü tek kanıt küçük bir veri işleme modülüdür.
- Beceri alanı etiketini görevi yazan belirler; etiketin doğruluğu makinece denetlenmez.
- Kabul testlerinin kalitesi kanıtın kalitesidir; zayıf test zayıf kanıttır.
- Yalnızca tek dosyalık Python işleri desteklenir.

## Kapanma kanıtı
`tests/test_delivery.py`; gerçek kurulumda ilk teslimat koşusu: [değerlendirme](../hedef-degerlendirme.md).
