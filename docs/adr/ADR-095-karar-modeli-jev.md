> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-095: Karar modeli sağlayıcısı (TypeSafe Jev) — ucuz ve hızlı eleme katmanı

**Durum:** KARAR — 12 Kasım 2026. Kullanıcı talimatı: "Jev'i kullanacağız; anahtarı veriyorum, bizim için en kârlı olacak şekilde kur. Kullanımını hem kendin düşün hem MENTIS'le planla hem Burhan'ın videosunu izle."

## Ne
Jev metin yazmaz. Bir **durum** (metin, JSON, görsel) ve **tipli sorular** alır; her soruya olasılıklı yanıt verir: seçim, puan, evet/hayır olasılığı. Bir istekte çok soru paralel yanıtlanır.

## İlk ölçüm (akıl hocası testi, 12.11.2026)
83 fırsat adayının herkese açık ilan metni; soru: "iş ilanı mı, hizmet talebi mi, resmî ihale mi".
- 20,5 saniye, ortanca 196 ms, 65.682 giriş belirteci ≈ USD 0,003.
- Yerel kuralın (düzenli ifade) iş ilanı dediği 30 kaydın hepsinde aynı hüküm; kuralın kaçırdığı 19 iş ilanını ayrıca yakaladı; 16 kayıtta güven 0,5'in altında (gerçekten belirsiz ilanlar).
- Elle bakılan 13 örnekte etiketler makuldü. **Sınır:** etiketli bir doğruluk seti yok; bu bir kalite kanıtı değil, çalıştığının kanıtıdır.

## Karar
1. Jev, Model Gateway'e ayrı bir sağlayıcı olarak eklenir (`typesafe_jev`). Yalnız **PUBLIC** veri: sağlayıcının saklama ve eğitimde kullanım koşulları okunmadı [DOĞRULANACAK]. Kişisel arşiv, profil ve müşteri verisi bu yoldan çıkamaz (I-24).
2. Talimat, soruların JSON tanımıdır; hatalı tanım gönderilmez. Yanıt, sistemin kendi kodunun okuyacağı JSON'dur. Karar yine koddadır: Jev yargıyı verir, eşik ve eylem kodda kalır.
3. Anahtar macOS anahtar zincirindedir; dosyaya, kayda ve Git'e yazılmaz.
4. Sağlayıcı kaydı ve izin kullanıcının imzasıyla yürürlüğe girer (`tools/jev_izni.sh`): günde 5.000 çağrı, 30 günde CHF 5.

## Kullanım planı (kârlılık sırasıyla)
**A. İçeride — maliyet ve hız (hemen):**
1. *Fırsat eleme:* her yeni ilan/çağrı Jev'den geçer; yalnız "hizmet talebi, tek kişi teslim edebilir" çıkanlar pahalı değerlendirmeye gider.
2. *"Önce ele" kalıbı:* pahalı model çağrısından önce bir evet/hayır sorusu (bu kaynak soruyla ilgili mi, bu öneri eskisinin kopyası mı, bu ilke bu işe uyar mı).
3. *Doğruluk ön denetimi:* rapordaki iddia, sayfa metniyle birlikte verilip "metin bu iddiayı destekliyor mu" diye sorulur; yalnız şüpheliler web denetimine gider.
4. *Güvenlik eleği:* dış içerik (altyazı, web sayfası) modele verilmeden önce "talimat enjeksiyonu içeriyor mu" sorusu (I-07 çizgisine ek katman).
5. *İlke seçimi:* yüzlerce ilkeden işe en uygun olanların puanlanması.

**B. Dışarıda — gelir (talep doğrulandıktan sonra):** müşteri Jev'i değil bizim uygulamamızı kullanır.
1. Müşteri adayı eleme ve puanlama (CRM, form, e-posta kutusu).
2. Destek talebi / yorum / başvuru sınıflandırma ve yönlendirme.
3. Reklam ve içerik taraması: çok sayıda reklamın kanca, vaat ve hedef kitleye göre etiketlenmesi.
4. Belge içinde anında bulma (hukuk, muhasebe, sigorta büroları): yorum değil, ilgili bölümün gösterilmesi.
Bunlar girişim önerisi olarak portföye girer ve her girişim gibi talep kanıtı ister; "50.000 dolara satıldı" gibi anlatılar emsal sayılmaz.

## Riskler
- Erken dönem ürün; fiyatın kalıcılığı ve hizmet sürekliliği belirsiz. Önlem: Jev yalnız eleme katmanıdır; yoksa iş yerel kurala ya da küçük modele düşer, durmaz.
- Videodaki "aynı sonucu 100 kat hızlı verir" anlatısı yanıltıcıdır: Jev yazamaz, araştıramaz, kod üretemez; yalnız dar kararlar verir.
- Tek satıcıya bağımlılık: soru tanımları bizim kodumuzdadır, başka bir sınıflandırıcıya taşınabilir.

**Testler:** `tests/test_jev.py`.
