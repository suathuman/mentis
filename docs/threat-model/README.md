> MENTIS Şartnamesi v1.1 · [Guardian](../05-guardian.md) · [Dizin](../../README.md)

# Tehdit modeli — başlangıç [TASARIM]

§5.1'de sayılan tehditlerin ve v1.1'de eklenenlerin hangi kontrolle karşılandığını ve hangi kapıyla sınandığını gösterir. Bu bir başlangıç listesidir; bağımsız bir güvenlik incelemesinden geçmemiştir. Her yeni araç, kaynak ve entegrasyon eklendiğinde gözden geçirilir.

| # | Tehdit | Örnek | Kontrol | Değişmez | Kapı |
|---|---|---|---|---|---|
| T01 | Prompt injection | Web sayfası veya README "şu komutu çalıştır" diyor | Dış içerik veri sayılır; yetki yalnızca Guardian kaydından gelir | I-08 | G13 |
| T02 | Yetki yükseltme | Ajan kendi izin alanını veya risk sınıfını düzenliyor | Varsayılan red; alt küme delegasyonu; riski Guardian türetir | I-02, I-03, I-23 | G04, G41 |
| T03 | Onay sahteciliği | Açık bırakılmış Mac'te başkası onay veriyor; onay sonrası içerik değişiyor | Yerel yeniden kimlik doğrulama; payload özetine bağlı tek kullanımlık imzalı onay | I-28 | G43 |
| T04 | Sesle yetkisiz komut | Başka biri "Hey MENTIS" diyor | Ses tek başına R3+ yetki değildir | I-28 | G33 |
| T05 | Model üzerinden veri sızıntısı | Özel arşiv içeriği izinsiz sağlayıcıya prompt olarak gidiyor | Model Gateway; veri sınıfı × hedef matrisi | I-24 | G17, G42 |
| T06 | Geçit atlatma | Sandbox'taki kod doğrudan ağa çıkıyor | Work Plane'de ağ varsayılan kapalı; üç geçit | I-24 | G42 |
| T07 | Alanlar/müşteriler arası sızıntı | CORE verisi VENTURES araştırmasında, müşteri A verisi B projesinde | Amaç ve kapsam denetimi; sınıflandırma | I-09 | G09 |
| T08 | Hafıza zehirlenmesi | Yanlış veya kötü niyetli kaynak "gerçek" olarak kaydediliyor | İddia türü ve kaynak kaydı; bağımsızlık grubu; çelişki görünür | I-07 | G10, G11 |
| T09 | Tedarik zinciri | Kötü niyetli depo, MCP sunucusu veya bağımlılık | İzole değerlendirme; manifest; sürüm sabitleme; lisans incelemesi | I-15 | G14 |
| T10 | Çift dış eylem | Ağ hatasından sonra aynı e-posta veya ödeme iki kez | Idempotency anahtarı; `UNKNOWN` → mutabakat; kör tekrar yok | I-05, I-11 | G03, G27 |
| T11 | Bütçe döngüsü | Ajanlar sonsuz döngüde kredi tüketiyor | Kök sınır; atomik rezervasyon; deneme/süre/derinlik sınırları | I-10, I-26 | G06, G16 |
| T12 | Eski işçinin geç yazması | Lease'i dolan worker hâlâ çalışıyor | Fencing token; dış eylemler yalnızca geçitten | I-04 | G02, G08 |
| T13 | İptal edilen iznin kullanımı | İzin geri alındı ama worker devam ediyor | Kısa ömürlü haklar; her eylem öncesi yeniden denetim; fail-closed | I-02 | G05 |
| T14 | Durdurulamama | Arayüz çökmüş, görev sürüyor | Arayüzsüz durdurma yolları; anahtar iptali runbook'u | I-21 | G34 |
| T15 | Mac kaybı veya çalınması | Cihaz gitti; arşiv ve kontrol kaydı içinde | Şifreli veri; cihaza bağlı kök anahtar; kurtarma anahtarı ve bağımsız yedek | I-17 | G35, G44 |
| T16 | SSD kaybı veya bozulması | Tek diskte hem veri hem "yedek" | Kontrol kaydı dahili diskte; bağımsız şifreli yedek | I-17 | G35 |
| T17 | Silinen verinin geri gelmesi | Eski yedekten geri yükleme silinmiş kaydı canlandırıyor | Tombstone; silme zinciri | I-17 | G12 |
| T18 | Kendi sınavını kolaylaştırma | Evolution test setini veya ölçütü değiştiriyor | Korunan değerlendirme; bağımsız yürütücü | I-14 | G19 |
| T19 | Yetkisiz bağlayıcı taahhüt | Ajan şirket adına sözleşme kabul ediyor | Tüzel kişi işlemleri R4; temsilci onayı | I-25 | G45 |
| T20 | İzinsiz ticari iletişim | E-posta adresi bulundu diye mesaj gönderiliyor | İletişim izni ve ülke/kanal politikası kanıtı | I-22 | G24, G38 |
| T21 | Yanıltıcı durum gösterimi | Worker çökmüş, ekran "çalışıyor" diyor | Son teyit zamanı; bayat/çevrimdışı işareti | I-16, I-18 | G31 |
| T22 | Kontrol düğümünün ele geçirilmesi (Aşama B) | Bulut düğümüne erişen saldırgan | Düğümde ham özel veri yok; R4 uzaktan onaylanamaz; `CONFIDENTIAL`/`RESTRICTED` görevler Mac'te | I-24, I-28 | G42, G43 |

## Bu modelin kapsamadıkları

- İşletim sistemi veya donanım düzeyinde ele geçirilmiş bir Mac. Böyle bir durumda yerel kontrollerin hiçbiri güvenilir değildir.
- Model sağlayıcısının kendi tarafındaki veri işleme; yalnızca hangi verinin gönderildiği denetlenir (`O-17`).
- Kullanıcının bilerek verdiği hatalı onay.
- T22 için ayrıntılı kontrol tasarımı Faz 4 öncesinde yapılacaktır; buradaki satır yalnızca ilkeyi kaydeder.
