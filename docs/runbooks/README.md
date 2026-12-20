> MENTIS Şartnamesi v1.1 · [Dizin](../../README.md) · [Mission Control §17.8](../17-mission-control.md) · [Guardian §5.13](../05-guardian.md)

# Runbook'lar — şablonlar

Bu üç prosedür Faz 1'de doldurulur ve tatbikatla denenir (G34, G35, G44). Komutlar Faz 1 uygulamasına göre dolduruldu (11 Kasım 2026). `PENDING` kalan yerler yalnızca gerçek kurulumdan ve senin yapacağın tatbikattan sonra dolar. Kâğıt çıktısı veya MENTIS'ten bağımsız bir yerde de tutulmalıdır: MENTIS çalışmıyorken gerekecek.

## 1. Acil durdurma

Sırayla dene; biri işe yararsa dur.

1. Ekranda (`bin/mentis ui`) **Global Stop**.
2. Terminalde `bin/mentis stop --global`. Kontrol süreci yanıt vermese de çalışır: durdurma doğrudan veritabanına yazılır.
3. Aşama B'de: telefondan Companion → `Global Stop`. (Faz 1'de yok.)
4. MENTIS süreçlerini işletim sisteminden sonlandır: `pkill -f apps.local_controller.daemon; pkill -f workers.mac_local.worker`. Süreçler yeniden başlasa da durdurma kaydı geçerlidir.
5. Son çare: aşağıdaki tablodaki anahtarları sağlayıcı panellerinden iptal et.

Daha dar durdurma: `bin/mentis stop --task <kimlik>`, `--agent <ad>`, `--project <kimlik>`, `--tool <araç>` (sağlayıcı karantinası: `--tool "sağlayıcı.*"`).

| Sağlayıcı | Panel adresi | İptal edilecek anahtar/erişim | Son deneme tarihi |
|---|---|---|---|
| Faz 1'de dış sağlayıcı yok | — | — | — |

Durdurmadan sonra: `bin/mentis status` ve ekrandaki "Sonucu belirsiz eylemler" `DISPATCHED`/`UNKNOWN` kalanları listeler; kontrol süreci çalışıyorsa bunlar sağlayıcıdan kendiliğinden sorgulanır (§5.5). Dış dünyada gerçekleşmiş bir eylem durdurmayla geri alınmaz.

Devam: `bin/mentis resume --global`. Bekleyen her eylem baştan doğrulanır; eski onaylar geçerli değildir.

Son tatbikat: otomatik, 11.11.2026 (`tests/test_G34_stop.py`, `tests/test_G34_processes.py`). Elle tatbikat: PENDING ([T4](../faz-1-gosterim.md)).

## 2. Geri yükleme (veritabanı bozulması veya dosya kaybı)

Belirti: `bin/mentis status` "VERİTABANI BOZUK" der ya da kontrol süreci açılmaz. Bozuk veriyle çalışmaya devam edilmez.

1. MENTIS süreçlerini durdur (runbook 1, madde 4).
2. Bağımsız yedeğin konumu: PENDING — `bin/mentis backup target <klasör>` ile sen belirlersin; öneri `/Volumes/MENTIS SSD/MENTIS/privat/control-backups`. Son başarılı yedek zamanı: `bin/mentis status` → "Son yedek" (veritabanı açılmıyorsa hedef klasördeki en yeni `mentis-control-*.mbk`).
3. `bin/mentis backup restore "<yedek dosyası>"`. Yedek çözülür, bütünlük denetiminden geçer; mevcut veritabanı silinmez, `control.db.failed-…` adıyla yanına ayrılır.
4. Silme ve iptal kayıtları (hedefteki `tombstones.log`) kendiliğinden uygulanır; silinmiş kayıt ve iptal edilmiş izin geri gelmez (I-17).
5. Yarım kalan eylemler mutabakata alınır. Geri yükleme **GLOBAL durdurma** koyar: durumu gözden geçir, sonra `bin/mentis resume --global`.
6. Komutun yazdırdığı geri dönüş süresini ve yedeğin zamanını aşağıya yaz.

Yedek alma: `bin/mentis backup create` (elle; zamanlanmış yedek Faz 1'de yok).

Hedef RPO/RTO: PENDING (`O-13`; sen belirlersin). Ölçüm (11.11.2026, MENTIS SSD, sentetik veri: 401 görev, 150 eylem, 1.654 olay, 3,3 MB veritabanı): yedek alma 32 ms, geri yükleme 17 ms. Bu yalnızca komutun süresidir; yedeği bulma ve kararı verme süresi ölçülmedi. RPO, son `backup create` ile arıza arasındaki süredir; elle yedekte bunu sen belirlersin. Gerçek kurulumla tatbikat: PENDING ([T5](../faz-1-gosterim.md)).

## 3. Mac kaybı — kurtarma anahtarıyla dönüş

1. Kayıp cihazın erişimlerini iptal et: runbook 1'deki sağlayıcı tablosu ve (Aşama B'de) kontrol düğümündeki cihaz kaydı. Faz 1'de dış sağlayıcı yoktur.
2. Yeni cihazda depoyu kur: `uv sync`.
3. `bin/mentis backup restore "<yedek dosyası>" --recovery` ve kurtarma anahtarını gir. Anahtarın saklandığı yer MENTIS'te, bulutta veya Git'te yazılı **değildir**; yalnızca kullanıcı bilir.
4. Komut bağımsız yedekten geri yükler (runbook 2), yeni cihazda yeni onay anahtarı üretir ve **yeni bir kurtarma anahtarı** gösterir; eskisi artık geçersizdir. Yeni anahtarı kâğıda yaz.
5. Eski cihazın kök anahtarı ve onay anahtarı geçersizdir: eski kök hiçbir veri anahtarını açmaz, eski cihazın imzası reddedilir.

Üç yanlış anahtardan sonra denemeler katlanan sürelerle bekletilir. Kurtarma anahtarı da kayıpsa şifreli yedek geri getirilemez (§5.13). Son tatbikat: otomatik, 11.11.2026 (`tests/test_G44_recovery.py`, geçici dizinde). İkinci macOS hesabında tatbikat: PENDING ([T5](../faz-1-gosterim.md)).
- [Günlük keşif turu](gunluk-kesif.md) — kayıtlı kaynaklardan yeni talep sinyallerinin okunması
