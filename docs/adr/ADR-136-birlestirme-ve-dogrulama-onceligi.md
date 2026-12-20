> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-136: Bileşenleri birleştirme; ticari doğrulama önceliği; lease eşzamanlılık güvencesi

**Durum:** KARAR — 14 Kasım 2026. Kullanıcı talimatı: "Sürekli yeni sınav değil; teknik kapasiteyi ekonomik fırsata hizmet eden üretim sistemine dönüştür. Ana darboğaz ticari doğrulama."

## Karar
1. **Birleştirme görevi (G):** test edilmiş F (lead uygulaması), B (kullanıcı/rol) ve D (Stripe çekirdeği) kodları veri bloğu olarak verilir; MENTIS (Codex) bunları tek ürüne birleştirir.
   - 7 sabit, gizli entegrasyon testinden ilk denemede geçti.
   - Çıktı 9 dosyalı modüler paket (auth, payments, leads, jobs, crm, db, http, şablon).
   - Bileşen satırlarının %35–46'sı aynen yeniden kullanıldı.
   - Durum "entegrasyon testinden geçmiş prototip" (SKL-SINAV-G); üretime hazır DEĞİL (doğrulanmamışlar kartta yazılı).
2. **Ticari doğrulama önceliği:** öğrenme kuyruğunda kullanıcının kendi sorularından hemen sonra ticari doğrulama soruları gelir (gerekçesinde alt segment, ülke başına kanıt, ödeme kanıtı ya da PRB geçenler).
   - Ek takas: dış iletişim izni yokken gereksiz 3 soğuk e-posta sorusu ertelendi (geri alınabilir); yerine 3 ülke başına ödeme kanıtı sorusu girdi.
   - Haftalık sınır ve Claude payı değişmedi.
3. **Lease eşzamanlılık güvencesi:** yenileme yazımı koşullu (fencing token + sahip + RUNNING). İki ayrı bağlantı ve iş parçacığıyla 40 turluk yarış testinde her turda tam olarak biri kazandı (geç yenileme %83–90, devralma %10–18). Devralınan görevde eski işçinin checkpoint ve yenilemesi reddedildi; çift yürütme görülmedi.

## Ölçülen darboğaz
Claude web araştırması çağrı başına yaklaşık 133 bin giriş belirteci kullanıyor; 2 M günlük pay yaklaşık 15 araştırmaya yetiyor. Son 24 saat:
- kullanıcı soruları ~797 bin;
- girişim değerlendirmesi ~311 bin;
- öz değerlendirme ~287 bin;
- ölçüm çiftleri ~420 bin.

Ticari doğrulama soruları bu yüzden bekledi.

## Açık
G21'in GEÇMİŞ düşüşlerinin bu yarıştan kaynaklandığı doğrudan kanıtlanamadı (o koşuların çıktısı yok); artık kanca çıktıyı saklıyor.
