> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-083: Sistem kendi girişimleri için pazar sorusu üretir; özel ad taşıyan soru web'e gidemez

**Durum:** KARAR — 12 Kasım 2026. ADR-078'in açık bıraktığı nokta: "girişim kayıtlarından otomatik soru üretimi yok".

## Karar
1. Haftalık girişim gözden geçirmesi artık her güçlü aday için eksik kanıtı tamamlayacak en çok üç **genel** pazar sorusu da yazar. Geçerli sorular müfredata eklenir ve günlük öğrenme ritmi onları araştırır. Yeni ritim ya da izin gerekmez.
2. **Süzgeç.** Soru şunlardan birini içeriyorsa reddedilir: e-posta, telefon, hesap numarası; `ops/arastirma/ozel-terimler.yaml` listesindeki özel adlar (kullanıcının, şirketin ve markaların adları); kayıtlı kuruluş adlarının sözcükleri. Aynı süzgeç `mentis arastir` komutunda ve sistemin öz değerlendirmede eklediği sorularda da çalışır.
3. Haftalık ekleme sınırı (6 soru) ve yineleme denetimi aynen geçerlidir (ADR-079).

## Sınırlar
- Süzgeç sözcük listesidir: listede olmayan bir müşteri adı, adres ya da ayırt edici ayrıntı geçebilir. Liste elle bakım ister.
- Model, soruyu genel yazmakla yükümlüdür ama bunu garanti etmez; süzgeç ikinci hattır, kesin koruma değildir. Sağlayıcı kaydı yalnızca `PUBLIC` veri kabul eder; soru metni görev tanımının parçasıdır ve sınıf denetiminden geçmez — bu yüzden süzgeç gereklidir.

## Kapanma kanıtı
`tests/test_ogrenme.py` (özel ad taşıyan soru müfredata girmez).
