# Canlıya geçiş paketi — kota ölçümü, ticari öncelik, pay denetimi, otonomi döngüsü (137 → 138 → 139 → 140)

**Durum:** hazırlandı, uygulanmadı. Bu belge hiçbir adıma izin vermez; her **[ONAY]** satırı kullanıcının açık onayını ister.
Prova kanıtı (17.11.2026):
- **Birleşik prova (kilit dosyasındaki ağaç):** taze ayrık ağaçta 133 ilgili test geçti; lint ve şartname temiz. Bütün testler yamalarda (geri dönüş testi `tests/test_geri_donus_0043.py`). v8'de 131, v3'te 128.
- **Göç provası 26/26:** canlının salt-okuma kopyasında 1.172.217 satır, kayıp 0.
- **Geri dönüş:** dışa aktararak geri dönüş sentetik v43 veritabanında sınandı; kalıcı test `tests/test_geri_donus_0043.py`.
- **MBS-005 sırası ve tek onay:** disk → tam test → geçiş; kilit ve onay paketi `gecis-kilidi.txt` ile birlikte verilir.

## 0. Ön koşullar (biri eksikse başlanmaz)

| # | Koşul | Nasıl doğrulanır |
|---|---|---|
| Ö1 | İç diskte en az 25 GiB boş | `df -h /` (bugün 15 GiB; Colima işleminden sonra yeniden ölçülür) |
| Ö2 | Prova ağacında TAM test, `make check` ve lint geçer | `cd <kilit dosyasındaki prova ağacı> && make check && .venv/bin/python -m pytest` (çıktı kaydedilir) |
| Ö3 | Prova ağacı ile birleşecek yamalar aynı | kilit dosyası (`gecis-kilidi.txt`: yama SHA-256 listesi + prova ağacının HEAD SHA) ile geçişte kullanılan yamalar birebir aynı |
| Ö4 | Uçuşta dış eylem yok | `SELECT COUNT(*) FROM actions WHERE state IN ('DISPATCHED','UNKNOWN')` = 0 ve `model_calls` içinde `DISPATCHED` = 0 |
| Ö5 | Claude ve Codex hesap limiti beklemesi yok, ya da bilinçli kabul | `meta` `model_pause:*` |

## 1. Tek onay paketi
- **[ONAY-1]** ADR-139'u kabul.
- **[ONAY-2]** Otonomi döngüsü ADR'sini (140) kabul ve dört ritmin imzası.
  - Web'e yalnız girişim özetinin ilk cümlesi gider; iç durum gitmez (otonomi ADR'si, §6 eki).
  - Ritimler: `RTM-OTONOMI`, `RTM-OTONOMI-ISLE`, `RTM-OTONOMI-TICARI`, `RTM-OTONOMI-TICARI-ISLE`.
- **[ONAY-3]** Aşağıdaki geçiş sırasının tamamı: dondur, yedekle, durdur, birleştir, göç, başlat. Bu adımlar commit, birleştirme, servis durdurma ve göç içerir.
- **[ONAY-4]** Geri dönüş ölçütlerinden biri oluşursa sorulmadan geri dönülmesi.

## 2. Sıra (her adımın durma ölçütü var)
Bütün komutlar servisle aynı veritabanını hedefler: `--home` LaunchAgent'takiyle aynıdır (`~/Library/Application Support/MENTIS`). Kabukta `MENTIS_HOME` tanımlı değil (17.11 denetlendi).

1. **Dondur** (koddan doğrulandı, `kernel/guardian/stop.py` ve çağıranlar).
   - **Komut:** önce `tasks.state='RUNNING'` = 0 anı beklenir, sonra `bin/mentis --home "$HOME/Library/Application Support/MENTIS" stop --global --reason "geçiş 137-140"`.
   - **Koşan görev:** işçi kira yenilemede durdurmayı görür, checkpoint alır ve görev PAUSED olur. `resume` sonrası süpürücü onu READY yapar.
   - **Yetkilendirilmiş ama gönderilmemiş model çağrısı:** CANCELLED olur (`model.py` "durduruldu") ve işçi o görevi kalıcı olarak başarısız sayar (`worker.py:194`).
     - Durdurma tam bu aralığa denk gelirse en çok bir görev kaybedilir; bu yüzden önce RUNNING = 0 beklenir.
     - Düşen öğrenme sorusu yeniden sorulmaz (ADR-092).
   - **Gönderim öncesi dış eylemler:** PAUSED olur; durdurma kalkınca baştan doğrulanır (eski onaylar yeniden denetlenir).
   - **Ritimler:** küresel durdurmada saatlik ritim hiç koşmaz ve kayıt yazmaz. Bağlı ritimler sonradan öncülün en eski işlenmemiş koşusunu yakalar.
   - **Onay bekleyen çağrılar:** süreleri dolarsa EXPIRED olur (durdurmadan bağımsız).
   - **Dur:** 30 dakikada koşan görev ve uçuştaki çağrı 0'a inmezse `… resume --global`, geçiş ertelenir.
2. **Yedek (eski kodla):**
   - `bin/mentis --home "$HOME/Library/Application Support/MENTIS" backup create` → `… backup verify` → `… backup tatbikat` (hepsi aynı `--home` ile). Tatbikat geçici klasörde açar; kurulumu değiştirmez.
   - **Dur:** doğrulama ya da tatbikat başarısızsa geçiş başlamaz.
3. **Servisi durdur:**
   - `launchctl bootout gui/$(id -u)/ch.mentis.cekirdek`. `KeepAlive` yüzünden yalnız süreci öldürmek yetmez.
   - Doğrulama: `pgrep -f "apps[.]cli[.]main|workers[.]mac_local"` boş.
   - Panel (`apps.ilerleme.server`) yalnız okur; açık kalabilir.
4. **Birleştir (ana ağaç):**
   - 137 aşamalı hâliyle commit'lenir.
   - 138, 139 ve 140 kilit dosyasındaki yamalarla prova betiğinin aynı kurallarıyla uygulanıp commit'lenir. Çakışmaya yalnız iki ADR tablosunda izin var.
   - **Doğrulama:** `git diff <kilit dosyasındaki prova HEAD> -- . ':!ilerleme/durum.json'` boş olmalı. Ana ağaç, sınanan ağaçla birebir aynı olmalı.
   - **Dur:** fark varsa `git switch --detach <eski HEAD>`, servisi eski kodla başlat.
5. **Göç:** `bin/mentis --home "$HOME/Library/Application Support/MENTIS" migrate`.
   - Beklenen: 42 → 43; göç öncesi anlık kopya alınır; `PRAGMA integrity_check` = ok.
   - **Dur:** göç hata verirse kod kendisi geri yükler (`migrate.py`). Ana ağaç eski HEAD'e döner.
6. **Başlat:** `launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/ch.mentis.cekirdek.plist` → `bin/mentis --home "$HOME/Library/Application Support/MENTIS" resume --global`.
7. **İmzalar:** kullanıcı ritimleri imzalar ([ONAY-2]).

## 3. Sağlık denetimi ve gözlem

**İlk 30 dakika**

| Ölçüt | Eşik |
|---|---|
| Kontrol süreci ve işçi | Ayakta; launchd yeniden başlatma sayısı 0 |
| `cekirdek.err.log` | Yeni `Traceback` yok |
| Yeni model çağrıları | `dispatched_ms` ve `reserved_input_tokens` dolu; `used_24h(claude)` geçiş öncesi değerden yalnız yeni çağrılar kadar farklı |
| Ritim koşuları | Saatlik ritim koşusu kaydedildi |
| Görev başarısızlığı | Bir önceki günün aynı saatinden yüksek değil |
| Dış eylem | Onaysız dış eylem 0 |

**İlk 24 saat**
- Görev başarı oranı, `model.quota_hold` sayısı, `model.cost_overrun` sayısı.
- Rezervasyon ile gerçek değer farkı (ADR-139 tablosuyla aynı yöntem).
- Otonomi kararlarının sayısı ve sonuçları.
- `experiment_usage` satırları.
- Öğrenme ritminin "0 görev" saatleri.

## 4. Geri dönüş ölçütleri ve yöntemi

**Ölçütler (biri yeter)**
- 10 dakikada 2'den çok yeniden başlama.
- `integrity_check` hatası.
- Gateway'de yakalanmamış hata.
- Payın eksik sayıldığına dair kanıt.
- Beklenmeyen dış eylem.
- Görevlerin başarısızlık oranında belirgin artış (önceki gün ×2).

**Yöntem (yeni kayıtlar kaybolmaz)**
1. Durdur (2.3).
2. `docs/notlar/MBS-004-geri-donus-0043.sh <control.db> <dışa-aktarım-dizini>`.
   - `experiment_usage` ve rezervasyon sütunlarını dışa aktarır ve sayılarını doğrular.
   - Sonra şemayı 42'ye indirir ve `integrity_check` çalıştırır.
   - Tablolardaki diğer bütün yeni kayıtlar (görevler, çağrılar, denetim kaydı) 42 şemasında kalır.
3. Ana ağaç eski HEAD'e döner (`git switch --detach <eski HEAD>`; commit'ler silinmez).
4. Eski kodla başlatılır, ardından `resume --global`.
5. **Son çare:** veritabanı bozuksa göç öncesi anlık kopyaya ya da 2.2 yedeğine dönülür. Bu yol göçten sonraki kayıtları kaybeder, bu yüzden yalnız bozulmada kullanılır.

## 5. Bilinen sınırlar
- Tam test takımı henüz koşmadı (Ö1 ve Ö2).
- `goc_prova.py`'nin yeniden koşması için canlının taze bir salt-okuma kopyası gerekir; önceki kopya silindi.
- Uçuştaki çağrı aileler arası yedeğe düşerse sonucu yazılana kadar birincil sağlayıcının ailesinde sayılır (ADR-139 eki).
- Yedek sağlayıcı yeni denetim yüzünden atlanırsa çağrı bekletilmez, FAILED olur. Görev olağan yeniden deneme yoluna girer.
