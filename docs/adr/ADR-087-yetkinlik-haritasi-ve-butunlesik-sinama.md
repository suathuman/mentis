> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-087: Yetkinlik haritası ve öğrenilenlerin birlikte kullanılması

**Durum:** KARAR — 12 Kasım 2026. Kullanıcı talimatı: "Ne öğreneceğini sürekli ben söylemeyeyim; kendi ihtiyaçlarını kendi görüp öğrensin. Bir iş düşünürken öğrendiği her bilgiyle analiz etsin, sınasın, hesaplasın. Girişimler hâlâ çok zayıf."

## Karar
1. **Yetkinlik haritası.** `ops/bilgi/yetkinlik.yaml`: amaçlara ulaşmak için hâkim olunması gereken 17 alan (arz-talep, katma değer, müşteri, satış, para akışı, fiyat, pazarlama ve nöropazarlama, kanal, rekabet, trend, girişimcilik, talep doğrulama, araştırma, karar, teslimat, hukuk, elde tutma). Sistem her alan için kaynaklı ilke, zayıf ilke, araştırılmış ve sıradaki soru sayısını kayıtlardan sayar. `mentis gelisim harita`; Gelişim istasyonunda en zayıf alan en üstte.
2. **İhtiyacını kendisi görür.** Harita öz değerlendirmenin kanıtına girer; sistem öğrenme sorularını en zayıf alanlar için kendisi yazar (ADR-079, ADR-085). Kullanıcının söylemesi gerekmez; söylerse soru yine eklenir.
3. **Varlık amacı misyon kaydında.** "Kullanıcının projelerini geliştirmek ve doğrulanmış kâr üretmek; hizmet etmeyen iş yapılmaz." Bu bir kanıt satırıdır; sistemin yetkisini değiştirmez.
4. **Bütünleşik sınama.** Girişim önerisi artık öğrenilmiş bütün ilkeleri (kaynaklılar önce, en çok 160) kanıt olarak alır ve her girişimi dokuz başlıkta sınar: arz-talep, katma değer, müşteri tipi, satış ve para akışı, fiyat, rekabet avantajı, trend, talep doğrulama, en büyük risk. Sonuçlar kayıtta `checks` alanında durur ve Kazanç istasyonunda görünür. Sınamayı geçemeyen girişim önerilmez ya da aşaması düşer.

## Sınırlar
- Harita anahtar sözcük eşlemesidir: bir ilkenin hangi alana ait olduğunu kabaca tahmin eder; alanlar örtüşür.
- Sınama bir model çıkarımıdır; ilkeyi doğru uyguladığı denetlenmez. İlkelerin kendisi web'den derlenmiştir (doğruluk denetimi: ADR-082).
- **Video izlenmez.** Sistem YouTube sayfalarındaki metni okuyabilir; görüntü ve sesi izleyemez, altyazıya güvenilir erişimi yoktur. Videolardaki bilgiyi sistemli öğrenmek için ayrı bir altyazı aracı ve platform koşullarının okunması gerekir; yapılmadı.
- Daha çok ilke daha iyi iş modeli demek değildir. Girişimlerin güçlendiği, ancak gerçek talep kanıtıyla (ön satış, görüşme, ödeme) gösterilebilir.

## Kapanma kanıtı
`tests/test_selfreview.py` (harita), `tests/test_portfolio.py` (bütünleşik sınama); gerçek kurulumda sınamalı ilk girişim gözden geçirmesi.
