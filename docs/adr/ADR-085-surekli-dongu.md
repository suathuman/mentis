> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-085: Sürekli döngü — takvim beklemeden öğrenme ve öz değerlendirme

**Durum:** KARAR — 12 Kasım 2026. Kullanıcı talimatı: "Haftada bir, günde bir sınırı olmasın; istediğini her an yapmakta özgür olsun. Müfredatta olması gerekmesin."

## Karar
1. **Aralıklı ritim.** Ritim sıklığına üçüncü tür eklenir: `interval` (10–1440 dakika). Dönem, gün içindeki dilimdir; görev kimlikleri dilime özgüdür.
2. **Yeni düzen:** öğrenme her saat (koşuda 4 soru), öz değerlendirme 6 saatte bir, girişim gözden geçirmesi her gün. Günlük keşif, puanlama ve haftalık strateji değişmedi.
3. **Müfredat bir başlangıçtır, sınır değil.** Çekirdek sorular bitince sistem öz değerlendirmede ve girişim gözden geçirmesinde kendi sorularını yazar (koşu başına en çok 8; haftada en çok 40) ve onları araştırır.

## Gerçek tavanlar — "sınırsız" değildir
- **Aylık CHF 300** (kullanıcının sayısı). Araştırma izni 30 günde CHF 60 ve günde 80 çağrıyla sınırlıdır (ADR-084); bu, ayda yaklaşık 850 araştırma demektir. Bu sayıları ben seçtim; yükseltmek tek bir izin sürümüdür.
- **Claude aboneliğinin kullanım sınırı.** Saatte 4 araştırma ve 6 saatte bir öz değerlendirme, kullanıcının kendi Claude kullanımını etkileyebilir; plan türü doğrulanmadı (`O-29`).
- **Mac açık olmalı.** Uykuda ve kapalıyken döngü durur.
- **Erişim:** sistem açık web'i okur ve kullanıcının kendi belgelerinden izinli alıntı alır. "Her veriye her an erişim" bu demektir; hesap gerektiren, ücretli ya da başkasına ait veri ayrı izin ister (ADR-080, I-24).

## Riskler
- Daha sık koşu, hatalı bir döngünün daha hızlı para harcaması demektir; koruma, izin sınırlarının artık gerçekten sayılmasıdır (ADR-084) ve `mentis stop`.
- Nicelik kalite değildir: ilkelerin işi iyileştirdiği hâlâ gösterilmedi (ADR-081). Sürekli döngü, ölçümü de sürekli yapmadıkça yalnızca daha çok rapor üretir.

## Kapanma kanıtı
`tests/test_rhythm.py` (aralıklı ritim); gerçek kurulumda ritimlerin yeni sürümleri kullanıcının çalıştıracağı `tools/surekli_dongu.sh` ile kaydedilir.
