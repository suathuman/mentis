> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-076: Öz değerlendirme — sistem neyi geliştireceğini kendisi düşünür

**Durum:** KARAR — 11 Kasım 2026 gece. Kullanıcı talimatı: "Sıradaki işi ben söyledim; bunu MENTIS'in kendisi düşünmeli. Nereyi nasıl geliştirebilirim diye sürekli düşünmeli." ADR-071 Y1 ve Y2'yi tamamlar.

## Karar
1. **Misyon kaydı.** `ops/bilgi/misyon.yaml`: misyon cümlesi, üç alan, karakter ilkeleri, sınırlar ve hedefler; kaynağı `docs/01`, `docs/26` ve ADR-071. Bu kayıt her strateji ve öz değerlendirme görevine **kanıt** olarak verilir (Y2: ilkeleri vizyon olarak taşıma). Talimat değildir; sistemin yetkisini değiştirmez.
2. **Kendine dair kanıt.** `self.bundle`: misyon ve sınırlar, görev ve harcama sayıları, keşif durumu, kanıtlanmış yetenekler, bilgi tabanları, ritimlerin durumu, girişimler ve engelleri, önceki öneriler, kullanıcının fikirleri. Hepsi kayıttan okunur.
3. **Öneri.** Sistem bu kanıta bakıp gelişim önerileri yazar: başlık, alan, neden (kanıt etiketiyle), ölçülebilir beklenen etki, efor, kullanıcıdan gereken, ilk adım. `mentis gelisim oner|liste|kabul|reddet|yapildi`.
4. **Süzgeç.** Kanıt göstermeyen öneri atılır. **Sınırları gevşetmeyi öneren öneri kaydedilmez**: izin genişletme, tavan kaldırma, onay ya da kapı atlama, Guardian'ı kapatma, garanti. Sistem kendi korumalarını tartışmaya açamaz (I-03, I-14).
5. **Öneri iş başlatmaz.** Kayıt yalnızca öneridir; yetki, görev ya da harcama doğurmaz. Kullanıcının kabul ve ret işareti korunur; aynı kimlikle yeniden gelen öneri onu ezmez.
6. **Kendi kendine döngü.** Dört haftalık ritim (kullanıcı kaydederse): öz değerlendirme görevi → çıktının denetlenip kaydı; girişim gözden geçirmesi → portföye öneri kaydı. Her model koşusu en çok CHF 0,60.

## Bilerek yapılmayanlar
- Sistem kabul edilen öneriyi kendiliğinden uygulamıyor. Uygulama, önerinin türüne göre ayrı bir iştir (kod değişikliği, yeni kaynak, yeni bilgi tabanı) ve her biri kendi kapısından geçer. Kod değişikliğini kendi kendine birleştirmesi EVOLUTION'ın canary ve geri alma kapısı (G20) yazılmadan açılmaz.
- Önerilerin isabeti ölçülmüyor. Ölçüt, kabul edilip uygulanan önerinin beklenen etkiyi gerçekten verip vermediğidir; bu veri henüz yok.

## Kapanma kanıtı
`tests/test_selfreview.py` (12 test); gerçek kurulumda ilk öz değerlendirme: [değerlendirme](../hedef-degerlendirme.md).
