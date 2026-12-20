> MENTIS Şartnamesi v1.1 · [Dizin](../README.md)

# Sözlük

Sette geçen terimlerin kısa ve sade karşılıkları.

## MENTIS'e özgü adlar

| Terim | Anlamı |
|---|---|
| **CORE** | Kişisel taraf: hedefler, projeler, zaman, öğrenme. |
| **VENTURES** | Ticari taraf: fırsat bulma, teklif, satış, teslimat, tahsilat. |
| **EVOLUTION** | Sistemin kendini ölçerek ve geri alınabilir biçimde iyileştirmesi. |
| **Guardian** | Yetki bekçisi. Kimin neyi yapabileceğine ajan değil, bu katman karar verir. |
| **Pulse** | Görev motoru. Görevleri kaydeder, sıraya koyar, kesintiden sonra sürdürür. |
| **Orchestrator** | Hedefi görevlere bölen ve doğru işçiye dağıtan katman. |
| **Mission Control** | Kullanıcının durumu gördüğü ve onay verdiği arayüz. |
| **Companion** | Mac başında değilken telefondan onay ve durdurma için küçük arayüz (Faz 4). |
| **Capability Factory** | Yeni araç ve becerilerin denenip kayda alındığı hat. |
| **Kontrol düzlemi** | Yetkilerin, görev durumlarının ve eylem kayıtlarının tutulduğu güvenilir çekirdek. |
| **Work Plane** | Ajanların ve kodun kısıtlı ortamda çalıştığı yer. Ağa doğrudan çıkamaz. |
| **Aşama A / B** | A: her şey yalnızca Mac'te. B: tek bir bulut kontrol düğümü eklenir. |
| **Gün 0** | 90 günlük ticari saatin başladığı an. |

## Yetki ve güvenlik

| Terim | Anlamı |
|---|---|
| **PDP** | Karar noktası: "bu eyleme izin var mı?" sorusunu yanıtlayan kod. |
| **PEP** | Uygulama noktası: kararı fiilen uygulayan, izinsiz çağrıyı engelleyen yer. |
| **Fail closed** | Emin olunamıyorsa dur. Karar verilemeyen eylem yapılmaz. |
| **R0–R4** | Risk sınıfları. R0 zararsız iç okuma; R4 para, sözleşme, silme, yetki değişikliği gibi en yüksek etki. |
| **Tool Manifest** | Bir aracın kimlik kartı: ne yapar, dışarıya dokunur mu, geri alınır mı, en az hangi risk sınıfında. |
| **Geçit (Gateway)** | Dışarıya açılan tek kapı. Üç tane var: eylem, model çağrısı, web okuma. |
| **Veri sınıfı** | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED`. Verinin nereye gidebileceğini belirler. |
| **Prompt injection** | Bir web sayfası veya belgenin içine gizlenmiş, ajanı kandırmaya çalışan talimat. |
| **Kurtarma anahtarı** | Mac kaybolursa arşivi açmanın tek yolu. Yalnızca kullanıcıda durur. |
| **Sarılı anahtar** | Başka bir anahtarla şifrelenmiş anahtar. |
| **Tombstone** | "Bu kayıt silindi" işareti. Eski yedekten geri gelmesini engeller. |

## Görev ve eylem

| Terim | Anlamı |
|---|---|
| **Görev (Task)** | Sistemin içindeki iş birimi. Bir hedefe ve bir kabul testine bağlıdır. |
| **Eylem (Action)** | Dış dünyada bir şeyi değiştiren tek çağrı: e-posta, ödeme, dosya yazma. |
| **Checkpoint** | İşin kaydedilmiş ara durumu. Kesintiden sonra buradan devam edilir. |
| **Lease** | Bir işçinin bir görev üzerindeki süreli hakkı. Süresi dolarsa görev başkasına geçer. |
| **Fencing token** | Lease'i dolmuş eski işçinin geç gelen yazmasını reddetmeye yarayan sayaç. |
| **Idempotency** | Aynı isteğin iki kez gelmesinin tek etki üretmesi. Çift e-postayı ve çift ödemeyi önler. |
| **`UNKNOWN`** | Eylemin gerçekleşip gerçekleşmediği bilinmiyor. Tekrar denenmez; önce sağlayıcıya sorulur. |
| **Mutabakat (reconcile)** | Kendi kaydını dış sağlayıcının kaydıyla karşılaştırıp uzlaştırma. |
| **Outbox / Inbox** | Durum değişikliği ile olayın birlikte kaydedilmesini ve olayın bir kez işlenmesini sağlayan kalıp. |
| **Split-brain** | Mac ve bulutun aynı görevi aynı anda "benim" sanması. Tek yazma otoritesi bunu önler. |
| **Kanonik kayıt** | Bir verinin tek doğru kaynağı. Diğer kopyalar ondan türetilir. |
| **Projection** | Kanonik kayıttan üretilmiş, silinip yeniden kurulabilen görünüm (arama dizini, grafik). |

## Kanıt ve ölçüm

| Terim | Anlamı |
|---|---|
| **Değişmez (invariant)** | Hiçbir koşulda bozulmaması gereken kural. `I-01`–`I-28`. |
| **Kabul kapısı (gate)** | Bir özelliğe "çalışıyor" demeden önce geçilmesi gereken test. `G01`–`G45`. |
| **`SIFIR-İHLAL`** | Güvenlik kapısı türü: tanımlı senaryolarda tek bir ihlal bile kapıyı kapatır. |
| **`built / functional / reliable / value_verified`** | Dört olgunluk kademesi: kod var → akış çalışıyor → hataya dayanıklı → gerçek değer kanıtlandı. |
| **Bağımsızlık grubu** | Aynı kökten gelen kaynaklar. On kopya tek kanıt sayılır. |
| **Champion / Challenger** | Mevcut yöntem ile aday yöntemin aynı testte yarıştırılması. |
| **Canary** | Yeni sürümü önce küçük bir kısımda deneme. |
| **Rollback** | Önceki çalışan sürüme geri dönme. |
| **RPO / RTO** | Bir felakette en fazla ne kadar veri kaybedileceği / ne kadar sürede geri dönüleceği. |

## Belge etiketleri

| Terim | Anlamı |
|---|---|
| **ADR** | Mimari karar kaydı. `ADR-001`–`034` karar, `ADR-035`–`044` onay bekleyen öneri. |
| **Açık karar** | Henüz kapanmamış konu. `O-01`–`O-47`. |
| **[ADAY]** | Seçilmemiş, denenecek teknoloji. |
| **`PENDING_…`** | Değeri henüz belirlenmemiş alan. Sayı uydurmak yerine bu yazılır. |
