> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-057: Yetenek kabul hattı ve bağımsız değerlendirme düzeneği

**Durum:** KARAR (Faz 2) — uygulama planı adım 8, 13

## Karar
- **Kabul hattı:** aday kaydı → izole değerlendirme (önce bir kanarya yalıtımın gerçekten uygulandığını doğrular; doğrulanamazsa aday hiç çalıştırılmaz) → lisans kaydıyla doğrulama → kullanıcının R4 onayıyla belirli bir içerik özetinin etkinleştirilmesi. Etkin yeteneğin dosyası değişirse yüklenmez ve karantinaya alınır.
- **Değerlendirme:** korunan test seti kullanıcı onayıyla kaydedilir, MENTIS ev dizinine kopyalanır (işçi sandbox'ı erişemez) ve özetiyle sabitlenir. Ölçüt koddur; kod özeti kayda yazılır. Değişen set ya da ölçütle koşu yapılmaz; ölçütü sonradan değişen koşu geçersizdir. Yönteme yalnızca soru verilir; puanı değerlendirici yazar. Karar kuralı (asgari örnek sayısı, marj) koşudan önce kayıtlıdır; sonuç `improvement / neutral / regression / inconclusive` olur.

## Bilinen sınırlar
- Kabul edilen yetenek kontrol sürecinin içinde yüklenir; izole değerlendirme kötü niyetli kodun **sonradan** farklı davranmasını engellemez. Güvenilmeyen üçüncü taraf kodu için süreç ayrımı Faz 3'ten önce ele alınmalı.
- Canary ve rollback Faz 3'tedir (§24.2).
- İki model adayının karşılaştırması sahte sağlayıcılarla yapıldı; gerçek kalite/maliyet verisi yok (`O-23`).

## Kapanma kanıtı
`tests/test_G14_capability.py`, `tests/test_G19_evolution.py`.
