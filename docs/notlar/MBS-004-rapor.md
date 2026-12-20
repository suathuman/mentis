# MBS-004 — çalışma kaydı (17.11.2026)

Canlı sisteme hiçbir şey yazılmadı. Birleştirme, göç ya da servis yeniden başlatma yapılmadı; MENTIS adına model çağrısı da yok. Canlı veritabanı yalnız salt-okuma açıldı. Kademeler: BUILT, FUNCTIONAL, RELIABLE, VALUE_VERIFIED.

## 1. Disk (Colima) — doğrulanmış kopya hazır, geçiş onay bekliyor

**Kurulu sürümler ve kullanım**
- Sürümler: Colima 0.10.3, Lima 2.1.4.
- Profil: `default`, vz, durmuş; son çalışma 06.11.2026.
- Docker bağlamı: `default` (`/var/run/docker.sock` yok).
- `brew services` ve LaunchAgent kaydı yok: Colima kendiliğinden açılmıyor.
- Veri diski: `~/.colima/_lima/_disks/colima/datadisk`, 20 GiB, fiziksel olarak tamamen ayrılmış (`du` 20G).
- Kök disk: `_lima/colima/disk`, seyrek dosya; fiziksel 1,4 GiB. Yerinde kalır.

**İçerik (salt-okuma, VM açılmadan)**
- GPT bölümü ve ext4 (etiket `lima-colima`): temiz kapanmış, hata sayısı 0.
- 20 GiB'ın 19,04 GiB'ı dolu. Docker diski neredeyse dolu; Ruki ve Human Agency için ayrı bir risk.
- Ruki volume'leri (`ruki_pgdata`, `ruki_redisdata`) diskte bulundu (ham disk taraması).
- Human Agency volume'leri (`human_*`) bulunamadı. Bu, tarama bulamadı demek; kesin yokluk kanıtı değil `[DOĞRULANACAK]`.
- Ruki ve Human Agency servislerinin hepsi `restart: unless-stopped`. Bu yüzden kopya VM ile açılmadı: açılsaydı konteynerler kendiliğinden başlayabilirdi.

**SSD**
- APFS, FileVault açık, 1,7 TiB boş, USB.
- `PC-DATEN/DOCKER/` bu disk görüntüsü için ayrılmış klasör (SSD README).

**Kopya (orijinal değişmedi)**
- Kullanıcının kendi aracıyla alındı: `pc-auslagern.sh … kopie`. rsync sağlama denetimi geçti (rc=0).
- SHA-256 orijinalde ve kopyada aynı: `d4657b9e449e6319cf338766902ef0e000aa2324a033b37be4f7b28a55dee1eb`.
- Orijinalin mtime ve boyutu kopyalamadan önce ve sonra aynı.
- Kopya: `/Volumes/MENTIS SSD/PC-DATEN/DOCKER/colima-datadisk/datadisk`.

**Yöntem karşılaştırması (Colima 0.10.3 kaynağı birebir okundu, Lima davranışı sahte `LIMA_HOME` ortamında ölçüldü)**

| Yöntem | SSD takılı değilken | Sonuç |
|---|---|---|
| Yalnız veri diski kısayolu (ilk plan) | Var olan profil `resume` yolundan açılır (`lima.go:159`). `useRuntimeDisk` diski bulamazsa VM'i veri diski OLMADAN açar (`disk.go:62`): Docker boş gelir | **Güvensiz, reddedildi.** İlk raporda önerilmişti |
| `COLIMA_HOME` | Var olmayan `COLIMA_HOME` ile `colima list` yine `default` profilini gösterdi | Öngörülemez, reddedildi |
| Örnek dizini + veri diski dizini, ikisi de dizin kısayolu (önerilen) | `Created()` yalnız `lima.yaml`'a bakar (`lima.go:284`); dosya görünmez, Colima yeni kurulum yoluna girer. `createRuntimeDisk` → `limactl disk create` "mkdir … file exists" ile reddedilir (ölçüldü). VM `limactl start`'tan önce durur | Boş disk oluşmaz |

**İki ölçülmüş engel**
- `limactl disk create` reddediyor.
- Sarkan örnek kısayoluyla `limactl create` "mkdir … file exists" ile reddediyor ve hiçbir şey oluşturmuyor.

Colima'nın bu iki çağrıyı yapan son aşaması koşturulmadı: gerçek bir `colima start` gerçek profili açabilirdi. Bu kısım kaynak okumasına dayanıyor.

**Kopyalar**
- Örnek dizini de kopyalandı: `PC-DATEN/DOCKER/colima-ornek`, 12 dosya, dosya dosya SHA-256 aynı, seyrek kaldı (1,4G).
- Kopya kaydı `SYSTEM/pc-auslagerung.list`'e iki satır olarak eklendi (araç birini kendisi yazdı, ikincisini aynı biçimle ben ekledim). `tagessync` bu listeyi kullanmıyor.

**Geçiş betiği `colima-ssd-gecis.sh` (v2)**
- Adımlar: `bagla`, `serbest`, `geri`; yollar ortam değişkeniyle değiştirilebiliyor.
- Sahte düzende uçtan uca sınandı:
  - bağlama;
  - SSD yokken yeni disk reddi;
  - SSD yokken geri dönüş;
  - SSD'ye yazıldıktan sonra geri dönüş (güncel içerik SSD'den gelir);
  - `serbest`'in onaysız silmeyi reddetmesi;
  - `serbest` sonrası geri dönüş.
- SSD yokken `geri`, açık kabul olmadan yerel yedeğe dönmüyor (`ESKI_YEDEK_KABUL=evet`). Böylece Colima SSD'de çalıştıysa eski veriye sessizce dönülüp kopyalar ayrışmıyor; sınandı.
- Betik açılış hatasında "SSD'yi tak; asla `colima delete`" diye uyarıyor.
- Gerçek ortamda `bagla` yalnız kuru çalıştırıldı: SHA denetimleri yeniden geçti, hiçbir şey değişmedi.
- Yer kısıtlı geri dönüş dalı sahte düzende sınanmadı.

**Kazanç ve riskler**
- Beklenen kazanç: yaklaşık 21 GiB, boş alan 15 → yaklaşık 36 GiB. `serbest` sonrası ölçülecek.
- Hâlâ `[DOĞRULANACAK]`, ilk açılışta görülecek:
  - vz'nin USB'deki kısayollu diskle açılması ve hızı;
  - örnek dizinindeki soket ve pid dosyalarının sahiplik denetimi kapalı (`Owners: Disabled`) birimde çalışması.
  - **Durma ölçütü:** ilk `colima start` 5 dakikada `docker volume ls` içinde `ruki_pgdata`'yı göstermezse `colima stop` → `geri`.
- `bagla` sonrası `pc-auslagerung.list`'teki iki `kopie` satırı yanıltıcı olur; işlemle birlikte `link` olarak not düşülmeli.
- **Politika notu:** SSD'deki `SPEICHER-RICHTLINIE.md` gizli yapılandırma klasörlerinin iç diskte kalmasını, kısayolların yalnız onayla yapılmasını söylüyor; işlem açık onay ister.
- Disk Ruki'nin Postgres verisini içeriyor; `serbest`'ten sonra bunun tek kopyası USB SSD'de olur (FileVault açık).
- Docker diski %95 dolu; bu, Ruki ve Human Agency için ayrı bir risk.

## 2. ADR-139

| Adım | Durum | Ayrıntı |
|---|---|---|
| Aileler arası yedek sağlayıcı açığı | BUILT + FUNCTIONAL | Yedek, ailesinde kalan payın kendi rezervasyonuna yetip yetmediği denetlenmeden çağrılabiliyordu; kapatıldı. Testli; düzeltme kapatılınca test kalıyor |
| Çökme, zaman aşımı, iptal, yeniden deneme | FUNCTIONAL | Testli; çifte sayım yok, rezervasyon 24 saatte düşüyor |
| Görev türüne göre rezervasyon | Ölçüldü, değişiklik yapılmadı | Araştırma sağlayıcıları tek türde çalışıyor; kazanç yok |
| Pay testleri | 16 geçti | `tests/test_pay_denetimi.py` |
| Birleşik prova (son: v8, `gecis-kilidi.txt`) | 131 ilgili test geçti (aynı set v3'te 128); lint ve şartname temiz | Taze ayrık ağaç, ilk hatada duran betik. 137→138→139→140; çakışma yalnız ADR tablolarında. A.4'teki 153 daha geniş bir setti |
| Geri dönüşte yeni kayıtlar | Düzeltildi | Geri dönüş betiği artık `experiment_usage` ve rezervasyon sütunlarını önce dışa aktarıp doğruluyor (`MBS-004-geri-donus-0043.sh`); sentetik v43'te sınandı. Servis denetimi canlı süreç adlarıyla doğrulandı |
| Otonomi: web'e giden içerik (§6) | Düzeltildi | Soruya girişim özetinin tamamı (400 karakter, iç durum dahil) giriyordu; artık yalnız ilk cümle gidiyor, iç durum işaretli cümle hiç gitmiyor. Testli; canlı 8 girişimde kontrol edildi |

Kota dolduğunda küçük işlerin gereksiz beklemesini azaltma (§5): araştırıldı, uygulanmadı (bkz. §4).

## 3. Hedef değişikliği (§2)

- Takvim hedefi ADR önerisi (141, worktree `mentis-hedef`), dal `adim/hedef-aralik-2026`.
- Aralık 2026, Ocak 2027 ve Şubat 2027'nin her ayında en az CHF 2.000 faaliyet kârı; ölçüm dönemleri takvim ayı (Europe/Zurich).
- ADR-028 değişmez: dokunulmaz. Harcama sınırı CHF 300 kalır.
- Tahsilat, ciro, maliyet, faaliyet kârı, nakit akışı ve tahmin ayrı satırlarda tutulur.
- İmza bekliyor; 180. günün neye göre sayılacağı sorusu açık.
- Şartname denetimi: Tutarlı.

## 4. Öz-gelişim pilotu 1 — ritim teşhisi (çevrimdışı hazır, model çalışması BLOCKED)

**Kök neden (salt-okuma, canlı).** Bu teşhisi Claude Code yaptı, MENTIS değil. MENTIS yalnız sorunu ("0 görev üreten ritimler") kendi kaydında açmıştı.
- Öğrenme ritmi aday üretiyor: `venture_only` süzgecinden sonra 8 soru kalıyor, araştırma çağrı hakkı 379, Codex kullanılabilir.
- Claude payı dolu olduğu için Claude'a giden adaylar bilerek eleniyor (`kernel/rhythm.py:349`, ADR-116).
- Kayda yalnız "0 görev" yazılıyor; neden ve elenen sayısı görünmüyor.
- Codex'e yeniden yönlendirme de yok. "Para" soruları model politikası gereği en güçlü modele (Claude) gidiyor.

**Gizli kabul testi**
- SSD'de, MENTIS'in çalışma ağacının dışında; SHA-256 `ae774c12…`.
- K1: pay doluyken Claude'a giden görev üretilmez.
- K2: ritim koşusunun özeti (`rhythm_runs.summary`) Claude'u ve bekletilen aday sayısını içerir. MENTIS'e verilecek ölçüt de tam olarak budur; aksi hâlde başka geçerli çözümler reddedilir.
- K3: pay açılınca aynı sorular kaybolmadan üretilir.
- Erişim yalıtımı uygulamayla değil, kuralla sağlanıyor: test MENTIS'in görev ağacına konmuyor, değişirse SHA'dan anlaşılır.

**Başlangıç ölçümü (bugünkü kod)**
- K1 ve K3 geçiyor; K2 kalıyor: `'0 görev'`.
- Testin karşılanabilir olduğu atılan bir kopyada geçici değişiklikle doğrulandı. O değişiklik silindi ve MENTIS'e verilmeyecek.

**MENTIS'in bunu kendisinin yapabilmesi için eksikler (kodda doğrulandı)**
- Öz değişim hattı (`domains/evolution/selfchange.py`) `kernel/` ve `tests/` yollarını korumaya alıyor. Doğru; ama bu dosyaya MENTIS yalnız öneri olarak yama sunabilir.
- Codex boş bir geçici dizinde ve kafeste çalışıyor: depoyu okuyamaz. İlgili kod görev girdisi olarak verilmeli.
- "Kod yaması öner → yalıtılmış ağaçta kendi testleri ve gizli kabul → karşılaştırma → kullanıcıya sun" görev türü yok. MENTIS'in kendi geliştirmesini önündeki asıl eksik bu.

**BLOCKED**
- Görevi canlıda açmak canlı veritabanına yazmak demek. Elle açılan görev de otonom sayılmaz.
- Önce canlı geçiş (otonomi döngüsü, 140), sonra MENTIS'in bu eksikliği kendi kaydından seçmesi gerekiyor.

## 5. Başlanmayanlar (bu oturumda iş yapılmadı)
- §9 fırsat istihbaratı.
- §12 mühendislik zinciri; §4'teki eksik dışında.
- §16 Mission Control ölçümleri.
- §8 dinamik paralellik.
- §15 satış ve teslimat altyapısı.

## 6. Geçici dosyalar (§17)

**Silindi (kendi oluşturduklarım)**
- Canlı veritabanının 600 MB'lık kopyası ve onun WAL/SHM dosyaları.
- `/tmp/x`.
- Lima deneme ortamı.
- Hedef testini doğrulamak için açılan geçici kopya.

**Duruyor (silmek onay ister)**
- Scratchpad'deki dalsız prova ağaçları: `agac` (yarım yamalı), `agac-v2`, `agac-v3`, `agac-v4`, `agac-v5`, `agac-v6`, `agac-v7`, `agac-v8` (güncel; kilit dosyasındaki).
- Yeni worktree `mentis-hedef` (dal `adim/hedef-aralik-2026`).

Canlıya geçiş paketi: `docs/notlar/MBS-004-canliya-gecis-paketi.md`.
