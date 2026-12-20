> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-077: Girişim kalite çıtası ve derin pazar araştırması

**Durum:** KARAR (çıta) + AÇIK (araştırma yetkisi) — 12 Kasım 2026. Kullanıcı talimatı: "İş planları çok basit; talebi olmayan, herkesin kendi yapabileceği şeyler. Piyasayı her koldan derinlemesine araştırsın; müşterisi olan, gerçekten kazandıracak, kazanacağından emin olduğu işler bulsun."

## Bulgu
İlk öneriler zayıftı ve sistem bunu kendisi de "çok düşük güven" diye işaretlemişti. Nedeni üreteçte değil, kanıt tabanında: öneri adımı yalnızca kullanıcının profiline, üç iş ilanı kaynağına ve kendi küçük teslimat kanıtlarına bakıyor; **pazar araştırması yapmıyor**. Ayrıca haftalık koşu aynı işleri yeni kimliklerle yeniden önerdi (4 girişim 6 oldu).

## Karar — çıta
1. Bir girişim ancak üç şeye kanıt gösterebiliyorsa "talep doğrulama" ya da üstü olabilir: ödeyen bir müşteri grubu var; o grup bu sorunu bugün parayla çözüyor ya da çözmeye çalışıyor; sistem bunu teslim edebiliyor. Biri eksikse aşama "fikir"dir ve eksik kanıt engel olarak yazılır.
2. Az ve güçlü öneri, çok ve zayıf öneriden iyidir; güçlü aday yoksa sistem boş liste döndürür.
3. Aynı iş yeniden önerilirken aynı kimlik kullanılır; öneri adımı mevcut girişimleri ve engellerini kanıt olarak görür.
4. **"Yüzde 99 emin" bir iş kaydı yazılmaz.** Hiçbir iş için böyle bir kesinlik kanıtlanamaz ve şartname gelir garantisini yasaklar. Ulaşılabilir en güçlü kanıt, satıştan önce alınmış ödemedir (ön sipariş, depozito, ücretli pilot); güven düzeyi ancak gerçekleşmiş satışla yükselir (ADR-075).

## Açık — derin araştırma için gereken yetki
Gerçek pazar araştırması şunları okumayı gerektirir: rakiplerin fiyat sayfaları, pazar yerlerindeki ilan ve satış sayıları, arama hacmi, yorum ve şikâyetler, sektör raporları. Bugün sistem yalnızca kayıtlı üç kaynağı okuyabiliyor. Seçenekler:
- **(a) Arama sağlayıcısı üzerinden genel web okuma.** Bir arama API'si (ücretli olabilir; CHF 300 tavanının içinde) Source Registry'ye kaydedilir; okunan her sayfa güvenilmeyen içerik sayılır (I-08) ve kaynağıyla kaydedilir.
- **(b) Elle seçilmiş kaynak listesi.** Belirli pazar yerleri ve veri siteleri tek tek kaydedilir; her birinin koşulları okunur. Daha dar, daha denetimli.
Her ikisi de yeni izin gerektirir; yeni yetkiyi kullanıcı verir.

## Sıradaki işler
1. Araştırma dosyası: her girişim için pazar büyüklüğü, rakipler ve fiyatları, müşterinin bugünkü çözümü, erişim kanalı; her satır kaynaklı.
2. Kanıt puanı: üç koşulun her biri için kaynak sayısı ve türü; istasyonda girişim kartında gösterim.
3. Ön satış deneyi: açılış sayfası ve ödeme niyeti ölçümü (kanal açıldığında).

## Kapanma kanıtı
Araştırma dosyası olan ilk girişim ve ilk ödeme niyeti ölçümü.
