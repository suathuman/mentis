> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-134: Üretim sınavları — öğrenilenin çalışan sisteme dönüşmesi, yöntemli/yöntemsiz karşılaştırma

**Durum:** KARAR — 14 Kasım 2026. Kullanıcı talimatı: "Milyonlarca bilgi kaydı yerine ölçülmüş ve yeniden kullanılabilir üretim kapasitesi istiyorum." "Testler önceden tanımlanmalı ve sonradan gevşetilmemeli."

## Bağlam (ölçüldü)
- Yöntem kitaplığında 652 yöntem var; 293'ü Burhan Kocabıyık'ın uzun ve kısa videolarından.
- Bunlardan yalnız 10'u beceri taslağına dönüştü. Tam ölçek sınanmış beceri yok (0).
- Kod ya da konfigürasyon içeren yöntem yalnız 14: altyazı, ekranda gösterilen kodu ve ayarı taşımıyor.

## Karar
1. **Yeni modül yok.** Mevcut teslimat hattı (`kernel/delivery.py`, I-27) kullanılır:
   - kabul testleri görev kaydında sabittir ve modele gösterilmez;
   - kod ağsız, kullanıcı klasörlerine erişemeyen sandbox'ta koşar ve yalıtım önce kanaryayla doğrulanır;
   - başarısız denemede modele yalnız test çıktısı döner (en çok 3 deneme);
   - her sonuç bir teslimat kanıtıdır.
2. **Üç sınav**, testleri sınavdan ÖNCE yazıldı (`ops/sinav/`):
   - **A — işletme otomasyonu** (11 test): CSV ve CRM birleştirme, doğrulama ve gerekçeli ret, Decimal yuvarlama, SQLite kaydı, idempotent yeniden çalıştırma, geçici/kalıcı hata ayrımı, üstel geri çekilmeli sınırlı yeniden deneme, API anahtarının ve ham e-postanın sızmaması.
   - **B — tam uygulama** (9 test): WSGI uygulaması, SQLite, ilk kullanıcının admin olması, PBKDF2 parola, HMAC imzalı token, roller (admin/staff), CRUD, doğrulama, SQL enjeksiyonuna dayanıklılık, 401/403/404/405/409, kalıcılık.
   - **C — ticari hazırlık** (9 test): ekonomik değer, kanıt türüne göre fiyat hipotezi (satıcı fiyatı ≠ ödeme), brüt marj, geri ödeme, "git" kuralı (yalnız güçlü ödeme kanıtı + marj + geri ödeme), garantisiz ve varsayımı etiketli teklif metni.
3. **Geçerlilik:** her sınavın sabit testleri, modele hiç verilmeyen bir referans çözümle geçilebilir olduğu gösterildi (`tests/test_sinav_gecerlilik.py`; A 11/11, B 9/9, C 9/9). Testler sınav sonucuna göre değiştirilmez.
4. **İki kol:** "yöntemli" (yöntem kitaplığından sınavla ilgili 12 yöntem + beceri taslakları veri bloğu olarak) ve "yöntemsiz" (yalnız iş tanımı). Aynı model (Codex), aynı testler. Ölçülenler: geçti mi, kaçıncı denemede, süre, model çağrısı.
5. Sonuçlar: `mentis ventures sinav sonuc`.

## İlk sonuçlar (14.11)
| Sınav | yöntemli | yöntemsiz |
|---|---|---|
| A otomasyon (11 test) | geçti, 1. deneme, 62 sn | geçti, 1. deneme, 60 sn |
| B uygulama (9 test) | geçti, 1. deneme, 69 sn | geçti, 1. deneme, 62 sn |
| C ticari hazırlık (9 test) | geçti, 1. deneme, 27 sn | geçti, 1. deneme, 27 sn |
| D SaaS ödeme çekirdeği (9 test, alan bilgisi) | geçti, 1. deneme, 45 sn | geçti, 1. deneme, 43 sn |

**Yorum:** sistem (Codex) bu dört üretim işini bağımsız gizli testlerle **yapabiliyor**. Ama yöntem kitaplığı **ölçülebilir fark yaratmadı**: iki kol da ilk denemede geçti. Bu bir tavan etkisidir; yetenek temel modelden geliyor, videolardan öğrenilen yöntemlerden değil. Yöntemlerin katkısı kodda değil, ticari kararda (müşteri, fiyat, kanal) aranmalı ve orada ölçülmeli. Geçen çözümler SSD'de yeniden kullanılabilir bileşen (\`dokumente/bilesenler/\`).

## Sınırlar
- C'nin pazar tarafı (rakip araştırması, satış kanalı) sandbox'ta sınanamaz; web araştırması ve kullanıcı izni gerektirir. Sınav yalnız ticari hesap ve teklif disiplinini ölçer.
- Tek bir koşu istatistik değildir; tekrarlanırsa güvenilirlik artar.
- Sandbox'ta harici paket yok (n8n, Stripe, gerçek API). Bunlar resmî dokümantasyonla ve ayrı izinle sınanır.

**Test:** `tests/test_sinav_gecerlilik.py`.
