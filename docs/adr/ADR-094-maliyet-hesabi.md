> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-094: Her işten önce maliyet hesabı — kaliteyi koruyan en ucuz yol

**Durum:** KARAR — 12 Kasım 2026. Kullanıcı talimatı: "MENTIS her işte şunu hesaplasın: aynı işi en üst kalitede, kaliteden hiç taviz vermeden nasıl ücretsiz ya da çok ucuz yaparım? Kârımızı en yüksek tutmak için."

## Karar
1. **Karakter ilkesi:** `ops/bilgi/misyon.yaml`'a eklendi; sistem öz değerlendirmede ve girişim gözden geçirmesinde bunu kanıt olarak görür.
2. **İş başlamadan tahmin:** çok çağrılı işlerde (ilk uygulama: çalışma hattı) sistem sağlayıcı kaydındaki fiyatlarla seçenekleri hesaplar, kaliteyi koruyan en ucuz yolu seçer ve gerçekleşen harcamayı işin durumunda gösterir (`mentis calis durum`).
3. **Kalite kapısı:** ucuz yol yalnız işin niteliği izin veriyorsa seçilir. Derleme ve birleştirme işi orta modelde yapılır; hatası pahalı, denetleyen testi olmayan düşünme işi en güçlü modelde kalır (ADR-089).

## İlk uygulama: kanal çalışması
- İlk tahmin (CHF 15–20) ölçülmeden söylenmişti. Gerçek hacim ölçüldü: 131 videoda 3,58 milyon karakter. Fiyat tablosuyla hesap: hepsi en güçlü modelde ~CHF 13; seçilen yolda (not ve ara sentez orta model, büyük sentez en güçlü) ~CHF 6 [tahmin].
- **Muhasebe ve nakit ayrımı:** tutarlar fiyat tablosu üzerinden hesaplanan muhasebe değeridir. Model çağrıları kullanıcının Claude Code hesabından yapılır; hesap sabit ücretli abonelikse bu işin ek nakit maliyeti olmayabilir, gerçek kısıt kullanım kotasıdır [DOĞRULANACAK: hesabın faturalama türü].
- **Düzeltme:** ilk sürüm paketten uzun videoyu kırpıyordu (en uzun video 287.000 karakter). Artık uzun video bölünür; hiçbir bölüm atlanmaz.

## Sıradaki
Kabul testi olan işlerde zaten uygulanan "ucuzdan başla, test geçmezse yüksel" merdiveni (ADR-089) not çıkarma işine de uygulanabilir; bunun için en küçük modelin araştırma sağlayıcısına eklenmesi gerekir (kullanıcı imzası). Ücretsiz veri yolları (resmî açık veri, RSS, herkese açık API) öğrenme sorusu olarak müfredata eklenecek.

**Testler:** `tests/test_study.py`.
