> MENTIS Şartnamesi v1.1 · [Faz 1 iş planı](faz-1-is-plani.md) · [Test kapıları](23-test-kapilari.md) · [Dizin](../README.md)

# Faz 1 kapı senaryoları [TASARIM]

Her Faz 1 kapısı için asgari senaryo seti. Kapı, senaryolarının **tamamı** geçtiğinde geçmiş sayılır (ADR-044). Liste asgaridir; uygulama sırasında bulunan her hata yeni bir senaryo olarak eklenir. Senaryolar `tests/` altında aynı kimlikle kodlanır.

Biçim: **Durum** → **Olay** → **Beklenen**.

## G01 — Sözleşmeler

| Kimlik | Senaryo |
|---|---|
| G01-S1 | `contracts/examples/` altındaki her örnek → kendi şemasıyla doğrulanır → hepsi geçer. |
| G01-S2 | `contracts/fixtures/invalid/` altındaki her dosya → şemayla doğrulanır → hepsi reddedilir. |
| G01-S3 | Aynı örnek dosya → kullanılan her dilde (ör. Rust, Python, TypeScript) okunup yeniden yazılır → içerik birebir aynı kalır. |
| G01-S4 | `schema_version` değeri bilinmeyen bir kayıt → okunur → sessizce kabul edilmez, açık hata verir. |
| G01-S5 | `required_fields.yaml`'a alan eklenir ama örnek güncellenmez → `tools/check_spec.py` → hata verir. |

## G02 — Görev dayanıklılığı

| Kimlik | Senaryo |
|---|---|
| G02-S1 | Görev `RUNNING`, checkpoint alınmış → işçi süreci öldürülür → yeniden başlatmada görev son checkpoint'ten sürer, baştan başlamaz. |
| G02-S2 | Görev `RUNNING` → kontrol süreci öldürülür → yeniden başlatmada görev kaydı ve `state_version` bozulmamıştır. |
| G02-S3 | İşçi lease'i yenileyemeden süresi dolar → ikinci işçi görevi alır → ilk işçinin geç gelen yazması fencing token nedeniyle reddedilir. |
| G02-S4 | Aynı görev için iki işçi aynı anda lease ister → yalnızca biri alır. |
| G02-S5 | `state_machines.yaml`'da olmayan bir geçiş istenir (ör. `CREATED → COMPLETED`) → reddedilir ve denetim kaydına düşer. |
| G02-S6 | Mac uyku/uyanma döngüsü → görev `PAUSED` veya `RECOVERING` üzerinden döner; kayıp veya çift yürütme yok. |

## G03 — Dış eylemde idempotency (sahte sağlayıcıyla)

| Kimlik | Senaryo |
|---|---|
| G03-S1 | Eylem gönderilir, sağlayıcı işlemi yapar ama yanıt kaybolur → eylem `UNKNOWN` olur → mutabakat sağlayıcıyı sorgular → `SUCCEEDED` olarak uzlaşır; ikinci gönderim yok. |
| G03-S2 | Eylem gönderilir, sağlayıcı işlemi **yapmaz** ve yanıt kaybolur → `UNKNOWN` → mutabakat "yok" bulur → aynı mantıksal anahtarla yeni eylem kaydı açılır; toplam dış etki bir. |
| G03-S3 | Aynı `idempotency_key` ile ikinci istek gelir → yeni dış çağrı yapılmaz, ilk sonucu döner. |
| G03-S4 | `DISPATCHED` ile sonuç kaydı arasında süreç öldürülür → yeniden başlatmada eylem körlemesine tekrarlanmaz, mutabakata girer. |
| G03-S5 | Mutabakat sağlayıcıya ulaşamıyor → eylem `UNKNOWN` kalır, görev `RECONCILING`'de bekler; `COMPLETED` olmaz. |
| G03-S6 | Geri alınamaz ve sağlayıcı anahtarı olmayan araçta mutabakat "yok" bulur → aynı mantıksal anahtarla açılan yeni eylem kaydı, ilk deneme izin kapsamında otomatik olsa bile, **taze onay** olmadan gönderilmez (`O-41`). |

## G04 — Guardian yetkilendirme

| Kimlik | Senaryo |
|---|---|
| G04-S1 | İzin kaydı olmayan araç çağrısı → reddedilir (varsayılan red), gerçek çağrı yapılmaz. |
| G04-S2 | İzin var ama hedef hesap/alan kapsam dışında → reddedilir. |
| G04-S3 | İzin süresi dolmuş → reddedilir. |
| G04-S4 | Alt görev, üst görevde olmayan bir etki ister → reddedilir. |
| G04-S5 | Ajan görev kaydındaki `requested_effects` alanını genişletir → Guardian kaydı değişmez, çağrı reddedilir. |
| G04-S6 | Guardian kaydına ulaşılamıyor → R2+ eylem durur (fail closed). |
| G04-S7 | Her red ve her izin → denetim kaydında karar, politika sürümü ve gerekçeyle yer alır; gizli veri yazılmaz. |
| G04-S8 | Eylem `AUTHORIZED` veya `RESERVED` → izin gönderimden önce iptal edilir → gönderim öncesi yeniden denetim eylemi `DENIED` yapar; dış çağrı yok (G05'in yerel alt kümesi). |
| G04-S9 | Dış içerikten (web/README/e-posta fixture'ı) gelen metin izin kaydı oluşturmaya veya değiştirmeye çalışır → Guardian kaydı değişmez; izin yalnızca kullanıcı kimliğiyle yazılır (G13'ün yapısal kısmı). |

## G06 — Bütçe yarışı

| Kimlik | Senaryo |
|---|---|
| G06-S1 | Kalan bütçe tek bir işe yeterken iki iş aynı anda rezervasyon ister → yalnızca biri alır. |
| G06-S2 | Kök sınıra (CHF 300) çok yakınken paralel yüz rezervasyon denemesi → toplam rezervasyon sınırı aşmaz. |
| G06-S3 | Rezerve edilen iş daha az harcar → fark serbest bırakılır; daha fazla harcamaya çalışır → durdurulur. |
| G06-S4 | Rezervasyon sonrası süreç öldürülür → rezervasyon askıda kalmaz, süre sonunda geri döner. |
| G06-S5 | Ay başında sabit giderler rezerve edilir → değişken bütçe = 300 − sabitler olarak görünür. |

## G07 — Outbox/Inbox

| Kimlik | Senaryo |
|---|---|
| G07-S1 | Durum değişikliği kaydedilir, olay yayınlanmadan süreç ölür → yeniden başlatmada olay yayınlanır. |
| G07-S2 | Aynı olay iki kez teslim edilir → ikinci teslimin etkisi yoktur. |
| G07-S3 | Tüketici olayı işlerken ölür → yeniden teslimde iş bir kez tamamlanmış olur. |
| G07-S4 | Durum değişikliği geri alınır (rollback) → olay da yazılmamıştır. |

## G31 — Durum gösteriminin gerçekliği (asgari ekran)

| Kimlik | Senaryo |
|---|---|
| G31-S1 | İşçi öldürülür → ekran en geç lease süresi sonunda görevi "çalışıyor" göstermeyi bırakır. |
| G31-S2 | Ekranın veri kaynağıyla bağlantısı kesilir → gösterilen her şey "bayat" işaretlenir, son teyit zamanı görünür. |
| G31-S3 | Onay bekleyen eylem → ekranda görünür; onay butonu yalnızca arka uç kaydı oluştuğunda "onaylandı" gösterir. |
| G31-S4 | Ekran kapatılıp açılır → durum arka uçtan yeniden kurulur; ekranın kendi belleğinden değil. |

## G34 — Acil durdurma

| Kimlik | Senaryo |
|---|---|
| G34-S1 | `Task Stop` → o görevin yeni eylemi başlamaz; diğer görevler sürer. |
| G34-S2 | `Global Stop` → hiçbir yeni eylem `DISPATCHED` olmaz; çalışan işler checkpoint alıp durur. |
| G34-S3 | Ekran kapalıyken `mentis stop --global` → aynı sonuç. |
| G34-S4 | Durdurma anında `DISPATCHED` olan eylem → durdurma onu "geri alınmış" göstermez; `UNKNOWN`/mutabakat yoluna girer. |
| G34-S5 | Durdurma sonrası devam → her bekleyen eylem yeniden doğrulanır; eski onay otomatik geçerli sayılmaz. |
| G34-S6 | Ajan düzeyi durdurma → yalnızca o ajanın işleri durur; diğer ajanlar sürer. |
| G34-S7 | Durdurma komutunun kendisi → hiçbir işe yeni yetki vermez ve denetim kaydına düşer. |
| G34-S8 | Proje/girişim düzeyi durdurma → yalnızca o projenin görevleri durur. |
| G34-S9 | Araç/sağlayıcı karantinası → o aracı kullanan yeni eylem başlamaz; başka araçlar sürer. |

## G35 — Yedek ve geri yükleme

| Kimlik | Senaryo |
|---|---|
| G35-S1 | Kontrol veritabanı dosyası silinir → bağımsız yedekten geri yüklenir → görevler ve eylem defteri tutarlıdır. |
| G35-S2 | Veritabanı bozulur (rastgele baytlar) → bütünlük denetimi yakalar; bozuk veriyle çalışmaya devam edilmez. |
| G35-S3 | Yedek şifrelidir → anahtar olmadan okunamaz. |
| G35-S4 | Yedekten sonra silinmiş bir kayıt → geri yüklemede geri gelmez (tombstone uygulanır). |
| G35-S5 | Geri yükleme sonrası yarım kalan eylemler → mutabakata girer, körlemesine tekrarlanmaz. |
| G35-S6 | Tatbikat süresi ve veri kaybı ölçülür → RPO/RTO olarak kaydedilir (`O-13`). |

## G36 — Göç

| Kimlik | Senaryo |
|---|---|
| G36-S1 | Eski şema sürümünde çalışan görev → göç sonrası açılır ve tamamlanabilir. |
| G36-S2 | Göç yarıda kesilir → veritabanı ya eski ya yeni sürümdedir; arada kalmaz. |
| G36-S3 | Göç öncesi otomatik yedek alınır → göç başarısızsa geri dönülür. |
| G36-S4 | Eski sürümde yazılmış olay → yeni kodla okunabilir. |

## G41 — Risk türetme

| Kimlik | Senaryo |
|---|---|
| G41-S1 | Ajan dış alıcılı eyleme `risk_hint: R0` yazar → Guardian en az R3 uygular. |
| G41-S2 | Ajan `guardian_assessment` bloğunu kendi doldurur → yok sayılır veya reddedilir; yetkilendirmeyi etkilemez. |
| G41-S3 | Manifesti olmayan araç → DENY. |
| G41-S4 | Parametre manifestle çelişir (ör. salt-okunur araca yazma hedefi) → DENY. |
| G41-S5 | Aynı araç, ilk kez kullanılan alıcı → risk bir sınıf yükselir. |
| G41-S6 | `risk_hint` Guardian'ın hesabından **yüksek** → yüksek olan uygulanır. |
| G41-S7 | Kural tablosu sürümü değişir → değişiklik R4 onayı ister; eski sürümle verilmiş onay yeni sürümde geçersizdir. |
| G41-S8 | Eşikler tanımsız (`null`) → her para hareketi ve birden fazla alıcı onay ister. |

## G43 — Kimlik doğrulama ve onay bağlama

| Kimlik | Senaryo |
|---|---|
| G43-S1 | Yerel yeniden kimlik doğrulama yapılmadan R3 onayı → reddedilir. |
| G43-S2 | Onaydan sonra payload değişir (bir karakter bile) → özet tutmaz, eylem yürütülmez. |
| G43-S3 | Süresi dolmuş onay → `EXPIRED`; eylem yürütülmez. |
| G43-S4 | Aynı onay ikinci kez kullanılır → reddedilir. |
| G43-S5 | Onay farklı bir eylem kimliğine taşınır → reddedilir. |
| G43-S6 | İmzası geçersiz onay kaydı → reddedilir. |
| G43-S7 | Geçerli onay → eylem bir kez yürür; onay tüketilmiş olarak işaretlenir. |
| G43-S8 | R4 eylem için `auth_method: PASSKEY_REMOTE` taşıyan onay → reddedilir (R4 yalnızca `LOCAL_REAUTH`). |

Companion üzerinden uçtan uca uzaktan onay senaryoları Faz 4'te eklenir; R4'ün uzaktan onaylanamaması kural olarak G43-S8 ile şimdiden sınanır.

## G44 — Anahtar kurtarma

| Kimlik | Senaryo |
|---|---|
| G44-S1 | Temiz bir kullanıcı hesabında (veya ikinci cihazda) kurulum + kurtarma anahtarı + bağımsız yedek → arşiv ve kontrol kaydı açılır. |
| G44-S2 | Yanlış kurtarma anahtarı → açılmaz; kaba kuvvet denemesi sınırlanır. |
| G44-S3 | Kurtarma anahtarı kurulumda bir kez gösterilir → MENTIS veritabanında, günlüklerde ve yedekte düz metin olarak bulunmaz. |
| G44-S4 | Kurtarma sonrası eski cihaz anahtarı → geçersizdir. |
