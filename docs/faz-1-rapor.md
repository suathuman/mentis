> MENTIS Şartnamesi v1.1 · [Faz 1 iş planı](faz-1-is-plani.md) · [Uygulama planı](faz-1-uygulama-plani.md) · [Gösterim ve tatbikatlar](faz-1-gosterim.md) · [Dizin](../README.md)

# Faz 1 raporu — yürüyen iskelet (11 Kasım 2026)

**Özet:** 14 adımın tamamı yazıldı (`built`). 13 kapının 78 senaryosunun hepsi otomatik testlerde geçiyor (`functional`). Hiçbir kapı için `reliable` iddia edilmiyor: gerçek kimlik doğrulama, gerçek uyku, temiz hesapta kurtarma ve temiz hesapta gösterim senin başında olmanı gerektiriyor ve **yapılmadı**. `value_verified` Faz 1'de iddia edilmez.

Faz 1'in "Bitti" tanımındaki dört maddeden üçü karşılandı; "gösterim temiz bir kullanıcı hesabında baştan sona çalışıyor" maddesi **açık**.

## Ne var

| Parça | Yer |
|---|---|
| Sözleşme yükleme, sürümleme, RFC 8785 özeti | `kernel/contracts` |
| Kontrol veritabanı (SQLite), göç düzeneği | `kernel/storage`, `infrastructure/migrations` |
| Görev durum makinesi, lease, fencing, checkpoint, olay outbox/inbox, kanıt | `kernel/pulse` |
| Guardian: kayıt, PDP, risk türetme, onay doğrulama, bütçe, durdurma, anahtarlar, kontrol düzlemi | `kernel/guardian` |
| Action Gateway ve Action Ledger | `kernel/gateways/action.py` |
| Araç bağdaştırıcıları; gerçek araç `fs.write_project_file` | `kernel/capability_factory` |
| Gerçekleşen gider kaydı | `kernel/finance_ledger` |
| Şifreli yedek, geri yükleme, silme günlüğü | `infrastructure/backup` |
| Kontrol süreci `mentisd`, onay imzalayıcısı `mentis-auth` (Swift) | `apps/local_controller` |
| Deterministik örnek işçi | `workers/mac_local` |
| `mentis` komutu | `apps/cli`, `bin/mentis` |
| Asgari ekran | `apps/desktop`, `kernel/observability` |

Yaklaşık 4.400 satır Python, 100 satır Swift, 3.800 satır test; beş veritabanı göçü. Dış bağımlılıklar: PyYAML, jsonschema, rfc8785, cryptography; geliştirme için pytest, ruff, playwright.

## Kapı durumu

`functional` = senaryoların tamamı otomatik testte geçiyor. `reliable` sütunu, o kapıyı `reliable` saymak için eksik olanı söyler.

| Kapı | Senaryo | Test | functional | `reliable` için eksik |
|---|---|---|---|---|
| G01 Sözleşmeler | 5 | 21 | evet | — (tek dil: Python, ADR-045) |
| G02 Görev dayanıklılığı | 6 | 15 | evet | Gerçek uyku/uyanma tatbikatı (T3) |
| G03 Idempotency | 6 | 13 | evet | Gerçek sağlayıcı yok (Faz 3); sahte sağlayıcı ayrı süreçte |
| G04 Yetkilendirme | 9 | 32 | evet | — |
| G06 Bütçe yarışı | 5 | 16 | evet | Gerçek sabit gider listesi (`O-29`) |
| G07 Outbox/Inbox | 4 | 7 | evet | — |
| G31 Ekran | 4 | 8 | evet | — (başsız Chrome ile sınandı) |
| G34 Durdurma | 9 | 16 | evet | Elle tatbikat (T4) |
| G35 Yedek | 6 | 14 | evet | Gerçek kurulumda tatbikat ve RPO/RTO hedefi (T5, `O-13`) |
| G36 Göç | 4 | 9 | evet | — |
| G41 Risk türetme | 8 | 23 | evet | — |
| G43 Onay bağlama | 8 | 14 | evet | **Gerçek Touch ID imzası hiç doğrulanmadı** (T1) |
| G44 Anahtar kurtarma | 4 | 12 | evet | İkinci macOS hesabında tatbikat (T5) |
| Uçtan uca gösterim | — | 23 | evet | Temiz hesapta elle gösterim (T6) |

Toplam 233 test (sekizi inceleme bulgularının regresyonu); `make check` yaklaşık iki dakika sürer. Her senaryonun kendi kimliğiyle bir testi olduğunu `tests/test_scenario_coverage.py` denetler.

## Gösterim (adım 14)

`tests/test_E2E_demo.py` kurulumun tamamını kullanıcı yolundan (`mentis init`, `project add`, `permission grant`, `task create`) yapar; onayı yazılım anahtarlı sahte kimlik sağlayıcı imzalar.

- Onaysız: dosya yazılmaz.
- Onayla: dosya bir kez yazılır, kanıt kaydedilir, görev `COMPLETED` olur.
- Kontrol süreci 12, işçi 6 ayrı noktada `SIGKILL` ile öldürülüp yeniden başlatıldı; hepsinde dosya **tam bir kez** yazıldı, hesap adımlarında kayıp ya da çift yok, askıda rezervasyon yok, denetim zinciri sağlam.
- İzin kapsamı dışındaki hedef reddedildi; simgesel bağla proje kökünden çıkış, onay verilse bile reddedildi.

Gönderim kaydı ile dosya yazımı arasında ölen süreçte mutabakat "yazılmamış" bulur ve yeni deneme için **yeniden onay ister**. Bu bilinçli bir sonuçtur (ADR-052).

## Bu Mac'te gerçekten denenenler

| Deneme | Sonuç |
|---|---|
| `mentis-auth` derleme, Secure Enclave ve biyometri uygunluğu | Çalışıyor |
| Secure Enclave'de anahtar üretimi, açık anahtarın okunması | Çalışıyor; yetkilendirme gerekmedi |
| Kullanıcı olmadan imza | Üretilmedi (bekledi, zaman aşımı) |
| macOS anahtar zincirine kök anahtar yazma/okuma/güncelleme | Çalışıyor (deneme kaydı kaldırıldı) |
| MENTIS SSD'ye şifreli yedek ve geri yükleme (sentetik veri, 3,3 MB) | Yedek 32 ms, geri yükleme 17 ms; kayıt sayıları aynı |
| Ekranın başsız Chrome'da çizimi | Çalışıyor |

SSD'deki tatbikat dosyaları `/Volumes/MENTIS SSD/MENTIS/privat/tatbikat-2026-11-11/` altındadır; içerik sentetik verinin şifreli yedeğidir.

## Yapılmayanlar (senin yapman gerekenler)

Sıra ve komutlar: [gösterim ve tatbikatlar](faz-1-gosterim.md).

| # | Tatbikat | Neden ben yapamadım | Tarih / sonuç |
|---|---|---|---|
| T1 | Gerçek kimlik doğrulamayla gösterim | Touch ID senin parmağını ister | PENDING |
| T2 | Elle çökme ve sürdürme | T1'in devamı | PENDING |
| T3 | Gerçek uyku/uyanma | Mac'i uyutmak bu oturumu da keser | PENDING |
| T4 | Elle durdurma | T1'in devamı | PENDING |
| T5 | Gerçek yedek hedefi, geri yükleme, ikinci hesapta kurtarma | Yedek hedefi R4 onayı ister; ikinci hesabı sen açarsın | PENDING |
| T6 | Temiz hesapta gösterim | Aynı | PENDING |

**Gerçek kurulumu (`mentis init`) bilerek çalıştırmadım:** kurtarma anahtarı bir kez gösterilir; bu oturumda çalıştırsaydım anahtar oturum kayıtlarına düşerdi.

## Plandan sapmalar

| Sapma | Neden |
|---|---|
| Anahtar hiyerarşisi adım 9'dan önce yazıldı | Eylem içerikleri baştan şifreli saklansın diye |
| Kontrol düzlemi değişiklikleri ayrı bir yol oldu (ADR-048) | Planda "izin yazımı kullanıcı kimliğiyle" deniyordu; yol tanımlı değildi |
| Onay imzası Secure Enclave anahtarıyla (ADR-049) | Prototip tuttu; planın öngördüğünden güçlü: anahtar hiçbir süreçte yok |
| İptaller de silme günlüğüne yazılıyor | Yedekten dönüşte iptal edilmiş izin geri gelmesin diye |
| Geri yükleme GLOBAL durdurma koyuyor | Eski veriyle kendiliğinden işe dönülmesin diye |
| R3 her zaman işlem onayı ister | §5.3'ten bilinçli sıkılaştırma; Faz 3'ten önce yeniden ele alınmalı |
| Tarayıcı otomasyonu için playwright eklendi (geliştirme bağımlılığı) | Kurulu Chrome'u kullanır; ek tarayıcı inmedi |
| Görev alt görev oluşturma işçi yüzeyine eklenmedi | Faz 1 senaryoları gerektirmiyor; kural (alt küme) çekirdekte sınanıyor |

## Bilinen sınırlar

- **Süreç yalıtımı kısmi** (`O-46`): aynı macOS kullanıcısındaki kötü niyetli bir süreç veritabanı dosyasına ve anahtar zincirindeki kök anahtara erişebilir. Faz 2'den (model, güvenilmeyen içerik) önce kapanmalı.
- **Canlı veritabanı MENTIS anahtarıyla şifreli değil** (ADR-050 sapması): FileVault'a dayanır; payload'lar ve yedekler şifrelidir.
- **İmzalanan içeriğin güvenilir gösterimi yok** (`O-47`): kimlik doğrulama penceresindeki neden metnini çağıran süreç verir. İçeriği ekrandan ya da `mentis approvals` ile oku.
- **Yedek elle alınır**, hedef tektir ve site dışı değildir (`O-14`).
- **Ajan–rol eşlemesi** yok: ajan takma adı izin `roles` listesinde aranır.
- **Dahili disk** 12 GB boş. Test artıkları geçici dizindedir; `.venv` 220 MB.
- **Veri sınıfı ajan beyanıdır** (`O-48`) ve **yedek geri sarma algılanmaz** (`O-49`).
- **Bağımsız insan güvenlik incelemesi yok**; yapılan ajan incelemesi aşağıda.

## Bağımsız inceleme

Kod yazıldıktan sonra ayrı bir inceleyici ajan (aynı model ailesi; insan değil) saldırgan gözle salt-okunur inceleme yaptı. Sonuç: işçinin onaysız dış etki üretebildiği, yetkisini genişletebildiği, başka görevin eylemini yürütebildiği, durdurmayı aşabildiği ya da çift gönderim yapabildiği bir yol **bulunmadı**. Bir hata yeniden üretildi, sekiz olası zayıflık bildirildi.

| # | Bulgu | Durum |
|---|---|---|
| 1 | Doğrulandı: `RESERVED` durumunda süreç ölür ve rezervasyon süresi dolarsa eylem kalıcı takılıyordu | Düzeltildi: gönderimde yeniden rezerve edilir |
| 2 | Lease kimliği (işçi adı + küçük sayaç) tahmin edilebilir; `action.get` kimlik istemiyordu | Düzeltildi: her görev kapsamlı çağrı rastgele lease sırrı ister (göç 0005) |
| 3 | Ekrandaki içerik önizlemesi 800 karakterde kesiliyordu: görülmeyen içerik onaylanabilirdi | Düzeltildi: tamamı gösterilemeyen içerik ekrandan onaylanamaz; `mentis approve` tamamını basar |
| 4 | Dosya aracında denetim ile yazma arasında simgesel bağ takası (TOCTOU) | Düzeltildi: yol bileşenleri `O_NOFOLLOW` ile dizin tanıtıcıları üzerinden açılır; yol üzerindeki hiçbir bağ izlenmez |
| 5 | Veri sınıfını ajan beyan ediyor; düşük yazarak kuralı atlayabilir | **Açık**: `O-48`. Faz 1'de dış veri aktarımı yok; Faz 2'den önce kapanmalı |
| 6 | İptal kaydı izin kimliğine göreydi: sonradan yeniden verilen izni de iptal ediyordu; cihaz iptali için komut yoktu | Düzeltildi: iptal yalnızca o andan önce verilmiş kayda uygulanır; `mentis device revoke` eklendi |
| 7 | Yedek geri sarma algılanmıyor | **Açık**: `O-49` |
| 8 | Yetkilendirilip gönderilmeyen eylemler izin kotasını süresiz tutuyordu | Düzeltildi: 15 dakikada `CANCELLED`; maliyet sayımı yalnızca süren ya da gerçekleşen eylemlerden |
| 9 | Küçükler: test listesinin sınırsız büyümesi, bütçe sorgusunda joker karakter | Düzeltildi |

Düzeltmelerin regresyon testleri: `tests/test_review_fixes.py`. Bu inceleme bağımsız bir insan güvenlik incelemesinin yerini tutmaz; kripto ve onay tasarımı için Faz 2'den önce bir tane yapılmalı.

Aynı bulgunun bıraktığı bir not: `fs.write_project_file` mutabakatı dosya özetine bakar; hedefte zaten aynı içerik varsa eylem "yapılmış" sayılır (doğal idempotency).

## Açık kalan kararlar

Faz 1'de kapananlar: `O-39`–`O-45` (ADR-052, ADR-050). Senden beklenenler değişmedi: ADR-035–044 onayı (`O-32`), zaman kutuları (`O-33`, `O-37`), abonelik envanteri (`O-29`), işlem eşikleri (`O-05`), RPO/RTO hedefi (`O-13`), the operating company konuları (`O-30`, `O-31`). Faz 2'ye geçmeden önce `O-46`, `O-47`, `O-48` ve `O-49` ele alınmalı.
