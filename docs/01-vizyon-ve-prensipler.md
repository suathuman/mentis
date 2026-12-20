> MENTIS Şartnamesi v1.1 · Bölüm 1 · [Dizin](../README.md) · [Çalışma protokolü](../CLAUDE.md)

# 1. Vizyon, misyon, kapsam ve çekirdek prensipler

## 1.1. Misyon [KARAR]

**MENTIS**, kullanıcıya ait ve kullanımına açıkça izin verilmiş dijital ayak izini anlayan; geçmişini ve hedeflerini kaynaklı biçimde hatırlayan; olayları dört zaman ufkunda değerlendiren; araştıran, fikir üreten, planlayan, kod geliştiren, araçları kontrol eden, gerçek dünyadaki izinli işleri yürüten; sonuçlardan öğrenen; kendisini güvenli ve ölçülebilir biçimde iyileştiren **kişisel dijital zihin**dir.

MENTIS yalnızca sohbet botu, tek bir araştırma ajanı, satış otomasyonu, 3D görselleştirme veya mevcut bir GitHub reposunun yeniden markalanmış hâli değildir. Tam mimari **kendi modüler çekirdeğine** sahiptir; diğer projelerin yalnızca güvenli, lisanslı, faydalı ve test edilmiş parçaları uyarlanır (**C yaklaşımı**).

## 1.2. Üç eşdeğer stratejik alan [KARAR]

1. **CORE:** Kullanıcının kişisel hedef, plan, proje, zaman ve izinli hesaplarını yöneten; gerekirse işleri gerçekleştiren, proaktif, uzun süreli dijital asistan/zihin.
2. **VENTURES / Zero-to-Capital:** Sürekli yeni ve yüksek değerli gelir fırsatları ve iş modelleri bulan, kanıta dayalı doğrulayan, yazılım/ürün/hizmet geliştiren, müşteri kazanan, teslimatı yöneten, gerçek tahsilat ve faaliyet kârı üreten, yeniden yatırım ve ölçeklemeyi kontrol eden girişim işletim alanı.
3. **EVOLUTION:** CORE, VENTURES ve MENTIS'in ortak motorlarının bilgi/kalite/hız/maliyet/güvenilirlik/güvenlik/gerçek sonuç düzeylerinde ölçülmüş iyileşmesini sağlayan sürekli deney ve sürüm yönetim alanı.

Üç alanın **değeri eşittir**; kaynakları her an matematiksel olarak eşit dağıtılmaz. Kullanıcının korunmuş öncelikleri, güvenlik, kritik işletim, veri bütünlüğü ve yerine getirilmesi gereken müşteri taahhütleri kaynakla güvenceye alınır. Geri kalan kaynaklar kanıt, aciliyet, fırsat maliyeti ve stratejiyle dinamik ayrılır. VENTURES'ın ekonomik potansiyeli CORE'u otomatik olarak ezemez; CORE'un kişisel faydası da sırf para ile ölçülmez.

## 1.3. Ticari amaçlar [KARAR]

- **90. gün:** Aylık **CHF 2.000 faaliyet kârı** *hedefi*.
- **180. gün:** Aylık **CHF 5.000 faaliyet kârı** *hedefi*.
- İkisi de **garanti değildir** ve büyümenin üst sınırı değildir. MENTIS bu basamakların ötesinde çok daha yüksek **sürdürülebilir, doğrulanmış ve risk ayarlı** faaliyet kârı fırsatları keşfetmeye devam eder.
- **Aylık toplam harcama üst sınırı [KARAR ADR-032]:** **CHF 0–300, her şey dahil.** Model/API, bulut, yedekleme, veri sağlayıcıları, abonelikler ve ticari deneyler bu tek sınırın içindedir; harcama zorunluluğu değildir. Mevcut aboneliklerin tutarı bu sette doğrulanmadı (`O-29`).
- **Yeniden yatırım hedefi:** vergiler, yükümlülükler, müşteri taahhütleri, yeterli likidite ve rezervler ayrıldıktan sonra **dağıtılabilir kârın yaklaşık %50'sini** kanıtlı girişim fırsatları için değerlendirmek. Harcama yetkisi bundan ayrı verilir; oran koşulsuz otomatik harcama değildir.
- Gelir, sözleşme tutarı, faturalama, tahsilat, katkı kârı, faaliyet kârı, net nakit, MRR, iadeler, vergi ve operasyon sermayesi **ayrı** izlenir. Gerçekleşmemiş gelir raporda kazanılmış gibi gösterilmez.
- **Gün 0** ve 90/180 günün resmî muhasebe dönemi, ilk çalışır VENTURES operasyonu ile ürünün geliştirme başlangıcını ayrı tutan kayıtlar üzerinden netleştirilecektir; 'operasyonel ilk sürüm' mantığı önceki öneridir, henüz takvim tarihi seçilmemiştir. Varsayılan analiz hem son tamamlanan 30 gün hem takvim ayı olarak raporlanır; hedef hesabının tek resmî dönemi kullanıcıyla bağlanmalıdır.

## 1.4. Kısıtlar ve amaçlar

- **Otonomi:** Düşük riskli, geri alınabilir, yetkili dahili araştırma, prototip, kod, test otomatik yapılabilir. Harcama, müşteri iletişimi, yayımlama, sözleşme, veri aktarımı gibi dış işlemler ancak **önceden açıkça tanımlanmış araç/eylem/hedef/bütçe/süre kapsamıyla** otomatik; bunun dışı onay bekler. Kanunsuzluk, güvenlik atlatma ve kendi yetkisini yükseltme yok.
- **Sürekli araştırma:** Kullanıcı tarafından örneklenen kaynaklarla sınırlı kalmaz. Yeni kaynak, pazar, yöntem, araç ve iş modellerini keşfeder; bunları kayda alır, kaynak/izin/lisans/maliyet/güvenlik değerlendirir, izole test eder, uygun olanları sürümlü beceriye dönüştürür.
- **Sürekli öğrenme:** Geçmiş hata ve sonuçlardan ölçülebilir iyileşme; yararsız değişiklik yapmamak da başarılı karar olabilir.
- **Hibrit yerel/bulut:** Mac hassas işlemlerin ve özel arşivin öncelikli konumudur. Sadece açıkça yetkilendirilmiş uygun görevler ve minimum gerekli veri bulut worker'larına taşınır. Mac kapalıyken yerel görevlere erişim varsayılmaz.
- **Kaynaklı gerçeklik:** Doğrulanmış olay, kaynaklı iddia, çıkarım, hipotez ve tahmin ayrılır. Ajan kendi kendine “başarılı” demekle yetinemez.
- **Maliyet ekonomisi:** Çok ajan, büyük model, API veya bulut kullanımı kendi başına değer değildir. En düşük **toplam** maliyetle gerekli kalite, güvenilirlik ve güvenliği sağlamak esastır.
- **Kullanıcı hâkimiyeti:** Onay, iptal, acil durdurma, izin iptali, veri kullanım amacı, şeffaf sonuç/karar açıklamaları ve uygun düzeltme/silme hakları.
- **Gelecek teknolojileri:** J.A.R.V.I.S./F.R.I.D.A.Y. filmlerindeki pratik, teknik olarak yapılabilir ve hukuka uygun işlevler hedef yol haritasına çevrilir; kurgusal sınırsızlık, hazır hologram/AR/VR veya mevcut sistemde otonom fiziksel kontrol vaat edilmez. İleride ayrı bir JARVIS persona/interface projesi MENTIS'i zekâ altyapısı olarak kullanabilir.
