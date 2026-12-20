> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-075: Girişim portföyü, varsayımdan hesaplanan tahmin ve 3B'de istasyonlar

**Durum:** KARAR — 11 Kasım 2026 gece. ADR-071 Y3 (kazanç görünürlüğü) ve kullanıcının arayüz yönergesi: "menüler de en üst düzey olsun; kazanç ve gelişim için istasyon mantığı".

## Karar
1. **Girişim kaydı.** Para kazanmanın her yolu bir kayıttır: kim için, ne teslim edilir, nasıl kazanır, aşama, engeller, sıradaki adım ve **beş varsayım** (fiyat, ilk satışa gün, aylık yeni müşteri, satış başına teslim maliyeti, aylık sabit gider). Her varsayım düşük / beklenen / yüksek aralığı, dayanak türü (`EVIDENCE` ya da `ASSUMPTION`) ve gerekçesiyle yazılır. `EVIDENCE` bir kanıt etiketi göstermek zorundadır.
2. **Tahmin model çıktısı değildir.** Üç senaryo (kötümser, beklenen, iyimser) ve altı aylık kâr, yalnızca yazılı varsayımlardan sabit bir hesapla üretilir (`domains/ventures/portfolio.py`). Model sayı toplamı söyleyemez; yalnızca varsayım önerir.
3. **Güven düzeyi kuraldan gelir.** Gerçekleşmiş satış yoksa güven "çok düşük"tür, varsayımlar ne derse desin.
4. **Tahmin ile gerçekleşen ayrıdır (I-12, I-18).** Gerçekleşen gelir ve satış yalnızca kayıtlardan okunur; arayüzde ayrı bölümdedir; her tahmin "TAHMİN" etiketi taşır. Garanti içeren girişim kaydı reddedilir.
5. **Öneriyi sistem üretir, kabulü kullanıcı verir.** `mentis ventures propose`: sistem profil, fikirler, teslimat kanıtları, talep haritası ve pazarlama bilgisinden girişim önerir. Kayıt "öneri"dir: iş başlatmaz, yetki ve harcama doğurmaz. `mentis ventures accept` yalnızca bir işarettir; içerik değişince düşer.
6. **İstasyonlar.** Evren tek sahnedir; iki istasyon aynı uzayda birer duraktır (çekirdeğe bağlı düğümler). İstasyona gidince kamera oraya uçar ve ayrıntı sağdaki bölmede açılır: sayılar 3B'de okunmaz, bölmede okunur; sahne bölmenin yanında görünür kalır.
   - **Kazanç istasyonu:** gerçekleşen (gelir, kâr, alan bazlı harcama), hedefe uzaklık (tahmin aralığı; resmî hedef ve aspirasyon işaretli), satış hattı, girişim kartları (senaryolar, engeller, varsayım tablosu), deneyler.
   - **Gelişim istasyonu:** zihin sayıları, kendiliğinden çalışma (ritimler), kalite denetimleri, yol haritası, kanıtlanmış yetenek alanları, bilgi tabanları, kullanıcıyı bekleyenler.
7. **Üst çubuk ve katmanlar.** Marka, istasyon seçici, durum satırı, simge araçları tek ince çubukta; katman paneli daraltılabilir, arama ve rozet anahtarlarıyla.

## Sınırlar
- Tahminin kalitesi varsayımların kalitesidir. Bugün hiçbir fiyat ve dönüşüm varsayımı gerçek satışa dayanmıyor; bütün girişimlerde güven "çok düşük".
- Girişim başına harcama yalnızca öneri görevinin maliyetini sayar; teslimat ve keşif görevleri henüz girişime bağlanmıyor.
- Gelir kaydı (fatura, tahsilat) yok; "gerçekleşen" şimdilik yapısal olarak sıfırdır (Faz 3, G27–G28).
- Arayüz tarayıcıda açılıp iki istasyon ve konsol denetlendi; fare ve dokunma hareketleri elle tek tek sınanmadı.

## Kapanma kanıtı
`tests/test_portfolio.py` (13 test), `tests/test_ilerleme.py`; gerçek kurulumda sistemin ürettiği dört öneri: [değerlendirme](../hedef-degerlendirme.md).
