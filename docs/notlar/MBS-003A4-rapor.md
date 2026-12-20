# MBS-003A.4: canlıya geçiş hazırlığı (17.11.2026)

**Kademe:**
- ADR-139: BUILT + FUNCTIONAL, izole. Güvenilirlik (RELIABLE) canlıda gözlenmedi.
- Göç 0043: provası canlı veri kopyasında geçti.
- Canlı: değişmedi.

**Hiçbiri yapılmadı:** canlıya yazma, commit, merge, servis yeniden başlatma, taşıma ya da **kullanıcı dosyası silme**. MENTIS adına model çağrısı da yapılmadı.
Silinenler yalnızca bu oturumda üretilmiş prova türevleri (scratchpad): göçmüş ve geri dönülmüş kopyalar, prova anlık kopyaları, sentetik veritabanları ve seçim kopyası (`secim.db`). Hepsi yeniden üretilebilir.

## 1. Engeller

| Engel | Durum |
|---|---|
| ADR-139 açıkları (bekletilen çağrı eksik sayılıyordu; deney ikinci kez içe aktarılabiliyordu; eşzamanlı deneyler aynı payı görüyordu) | **Çözüldü (izole)**, §3 |
| Birleşik prova güncel değildi | **Çözüldü:** yeni ayrık prova ağacı `agac-v2` kuruldu, §4 |
| Göç 0043 sınanmamıştı (kesinti, mükerrer çalıştırma, geri dönüş) | **Çözüldü (kopyada):** 26/26 denetim geçti, §4 |
| Boş disk: 14 GiB; tam test için 25 GB gerekiyor | **Kalan.** Çözüm önerisi hazır, onay gerekiyor (§2) |
| Merge, canlı göç, yeniden başlatma, ADR-139/140 onayı, ritim imzaları | **Kalan:** kullanıcı kararı (§6) |
| Claude payı: 2.037.935 / 2.000.000 (17:34) | **Kalan:** pay bu gece kendiliğinden açılır |

## 2. Disk: Colima Docker diski (salt-okuma inceleme)

**Kanıt:**
- **Fiziksel kullanım:**
  - `_disks/colima/datadisk`: 41.479.240 blok, yani **19,8 GiB** fiziksel. Dosya sparse görünmüyor, bloklar dolu.
  - `colima/disk` (kök): 1,4 GiB.
  - `cidata.iso`: 19 MB.
  - Toplam **≈ 21,2 GiB**.
- **Etkin mi:**
  - `colima list`: Stopped.
  - Son çalışma 6.11.2026 00:22–00:25 (ha.stderr.log), yani 3 dakika.
  - Etkin Docker context'i `default`; colima değil.
  - launchd ya da brew servisi yok.
- **Bağlı projeler:**
  - `~/Ruki/docker-compose.yml`: postgres:16 + redis:7, adlandırılmış `pgdata`/`redisdata` birimleriyle. Bu veri büyük olasılıkla bu diskin içinde `[DOĞRULANACAK]`; VM başlatılarak bakılmadı.
  - `~/Human Agency/deploy/docker-compose.yml` son çalıştırmayla aynı dakikada (6.11 00:22) değişmiş.
  - Bu yüzden disk **silinmemeli**.
- **APFS yerel anlık kopyası:** yok (`tmutil listlocalsnapshots`). Taşınan bloklar gerçekten boşalır.
- **SSD:** APFS, FileVault **açık** (şifreli). 1,7 TB boş.

**Etkilenecek projeler:** Ruki ve Human Agency. Docker'ları SSD takılıyken açılır; başka proje bu diske bağlı değildir.

**Önerilen çözüm:** kullanıcının kendi `aktar` kuralı (≥1 GB dosya SSD'ye, yerinde symlink).
1. Colima'nın kapalı olduğu doğrulanır. Çalışırsa durulur; başlatılmaz.
2. `datadisk` ve `disk`, `/Volumes/MENTIS SSD/SYSTEM/colima-2026-11-17/` altına kopyalanır. SHA-256 iki tarafta karşılaştırılır.
3. Ancak karmalar eşitse yereldeki dosyanın yerine SSD'deki kopyaya symlink konur.
4. `_config/user` SSH anahtarı ve diğer küçük dosyalar yerinde kalır; gizli dosya SSD'ye gitmez.

**Kazanç ve riskler:**
- **Kazanç:** ≈ 21,2 GiB. Boş alan 14 GiB'tan **≈ 35 GiB**'a çıkar; 30 GB tercih edilen hedefini karşılar. Rakam ölçülmüş blok sayısından hesaplandı; taşıma sonrası `df` ile doğrulanacak.
- **Performans:** Docker VM'i USB SSD üzerinden çalışır, daha yavaştır. SSD takılı değilken Colima açılmaz.
- **Symlink:** Colima'nın (vz) symlink'li diskle açılması bu Mac'te sınanmadı `[DOĞRULANACAK]`. Açılmazsa aşağıdaki geri alma uygulanır.
- **Geri alma:** symlink kaldırılır, dosya SSD'den geri kopyalanır, SHA-256 karşılaştırılır. SSD kopyası hiçbir zaman silinmez.

**Diğer adaylar** (dokunulmadı):
- Chrome eski sürüm kopyaları: ≈10 GB, tahmin. Talimat gereği dokunulmaz.
- WhatsApp: 21 GB (başka uygulamanın verisi).
- Claude `vm_bundles`: 6,7 GB (kullanımda olup olmadığı bilinmiyor).

Colima tek başına yeterli olduğu için öneri yalnız Colima.

## 3. ADR-139 risk incelemesi

| Risk | Bulgu (kanıt) | Sonuç |
|---|---|---|
| Eşzamanlı çağrılar | Denetim ve DISPATCHED yazımı aynı `BEGIN IMMEDIATE` işleminde. Canlıda tek işçi süreci var; uçuşta en çok bir çağrı bulunur. | Güvenli; test var |
| Gerçek tüketimin rezervasyonu aşması | Geri test: üst çeyrekte araştırma çağrılarının %25'i aştı (en çok 236 bin). | Parametre "son 20'nin en büyüğü" yapıldı: %7,9 aştı, en büyük aşım 127 bin. **Mutlak güvence değil; aşım tek çağrının tahmin hatasıyla sınırlı** |
| Bekletilip sonra gönderilen çağrı | Pencere `created_ms`'e bağlıydı. 24 saat bekleyen çağrı gönderildiği anda "eski" sayılıp hiç sayılmıyordu. | **Düzeltildi:** `dispatched_ms` + ifade dizini; test |
| Birden fazla izole deney | Ön denetim yalnız okuyordu; iki deney aynı boşluğu görüyordu. | **Düzeltildi:** `usage.reserve` (kullanıcı imzalı, tek işlemde kalan pay denetimi); test |
| Süreç çökmesi | `recover()` DISPATCHED çağrıyı UNKNOWN yapar; rezervasyonla sayılır, 24 saat sonra düşer (fazla sayma yönünde). Bekletme kaydı (`model_hold`) her okumada yeniden hesaplanır, takılı kalmaz. Kapanmayan deney ayırması süresi + 24 saat sonra düşer. | Güvenli; test |
| Çift muhasebe | Özet karması deney kimliğini içeriyordu; aynı deney başka kimlikle yeniden girebiliyordu. Canlı kopyadan türetilmiş deney evi canlı geçmişi de sayıyordu. | **Düzeltildi:** karma çağrıları kapsar, `--baslangic` zorunlu, ayırma aynı satırda kapanır; test |
| Kullanıcı komutu istisnası | 14 görev oluşturma yolu tarandı. `TASK-YAP-` yalnız `apps/cli/yap.py` içinde üretiliyor; işçi yüzeyinde görev oluşturma yok. | Savunma eklendi: ritim bu öneki üretemez; test |
| Sağlayıcının gerçek sınırları | Canlıda 12–14.11 arasında 14 limit beklemesi kaydı var. Sonuncusu 14.11 18:02, payın 2 M yapılmasından (13.11) sonra. Aynı abonelik kullanıcının Claude Code oturumlarınca da tüketiliyor; bu kullanım defterde görünmüyor. | Değişmedi. Payın sağlayıcı limitini önlediği kanıtlanmadı `[DOĞRULANACAK]` |

**Not:** A.3 raporundaki "bugünkü veriyle aşım 0" ve "eşzamanlı işler payı aşamaz" ifadeleri fazla güçlüydü. Doğrusu: **aşım tek çağrının tahmin hatasıyla sınırlıdır** (ölçülen en kötü ≈127 bin, payın ≈%6'sı).

**Testler:**
- `tests/test_pay_denetimi.py`: 14 test (2 yeni, 2 güncellenmiş).
- pay ağacında ilgili 134 test geçti;
- birleşik ağaçta 153 test geçti;
- lint temiz, şartname "Tutarlı".
- Tam takım 25 GB koşulu yüzünden **çalıştırılmadı**.

## 4. Entegrasyon ve göç provası

**Prova ağacı:**
- Yeni, ayrık (dal yok) worktree: `scratchpad/entegrasyon/agac-v2`; belge düzeltmelerinden sonra son yamalarla yeniden `agac-v3` (güncel prova: 153 test, göç provası 26/26 yeniden geçti). Betik `prova.sh`.
- Betik ilk hatada durur. Yalnız iki ADR dizin tablosunda çakışmaya izin verir.
- Ana ağacın ve 4 worktree'nin HEAD, index, fark ve izlenmeyen dosya karmalarını önce ve sonra karşılaştırır. Sonuç: **değişmedi**.
- Sıra 137 → 138 → 139 → 140. 137 temiz uygulandı; 138, 139 ve 140'ta yalnız ADR tablosu çakıştı, iki satır da tutuldu.
- Belge düzeltmeleri (geri dönüş, sıra, atıf) prova ağacından sonra yapıldı; kod değişmedi.
- Sonuç: 153 test geçti, şartname "Tutarlı" (ADR-130…140 aralığı birer kez), lint temiz.
- Eski `agac` ağacına dokunulmadı. Kesilen komuttan kalan yarım uygulanmış yamalar içinde duruyor; kaldırma kararı kullanıcının.

**Göç provası:**
- Kaynak: canlının salt-okuma yedek API'siyle alınmış kopyası (600 MB, şema 42).
- Betik: `scratchpad/goc/goc_prova.py`, sonuçlar `goc_sonuc.json`.
- 26/26 denetim geçti:
  - **Kesinti** (sentetik, `SIGKILL`):
    - göçün ortasında çökme: şema 42 kalır, bütünlük tam, yeniden çalıştırma 43'e tamamlar;
    - commit öncesi çökme: aynı sonuç;
    - commit sonrası çökme: şema 43, ikinci çalıştırma işlem yapmaz;
    - kesintiden dönen şema, sıfırdan kurulanla birebir aynı.
  - **Tam boyut:**
    - göç 8,7 sn sürdü; göç öncesi anlık kopya 569 MB, doğrulandı;
    - 89 tablo, 1.172.217 satır; **kayıp 0**;
    - göçmüş şema, sıfırdan kurulanla aynı;
    - mükerrer göç işlem yapmaz.
  - **Servis açılışı:**
    - daemon'un açılış koşulu (kod 43 = şema 43) sağlanıyor;
    - pay sorgusu yeni dizinle 4,9 ms;
    - geçmiş sayımı değişmedi (2.037.935 = 2.037.935);
    - gerçek servis ve işçi süreci, sıfırdan v43 kurulumla uçtan uca testte açıldı;
    - canlı kopya üzerinde daemon **başlatılmadı**, çünkü kopyadaki 6 hazır görev gerçek çağrı yapardı.
  - **Geri dönüş:**
    - eski kod v43 veritabanını reddeder ("bilmediği göç sürümünde: 43"), sessizce açmaz;
    - `MBS-003A4-geri-donus-0043.sql` şemayı özgün 42 ile birebir aynı hale getirir, veri kaybı olmaz, eski kod kabul eder;
    - **yazılmış v43 veritabanında da sınandı** (`agac-v3/tests/test_geri_donus_prova.py`, yalnız prova ağacında):
      - yeni kod önce bir çağrıyı tuttu (görev PAUSED, `model_hold`), bir deney ayırması (`usage.reserve`) yaptı ve uçuşta rezervasyonlu bir çağrı bıraktı;
      - deney satırı dışa aktarıldı, betik uygulandı;
      - görev ve çağrı satırlarında kayıp yok, şema 42;
      - eski kod göçü kabul etti ve pay işlevleri çalıştı.
      - Dönüşten sonra eski kod tutulan çağrıyı kendi kuralıyla gönderir; uçuştaki çağrıyı rezervasyonsuz (0) sayar. Bu, A.3 öncesi davranışa dönüştür.
    - yedek yol: göç öncesi anlık kopyadan geri kurma. Bu yol göçten sonra yazılan kayıtları kaybettirir; bu yüzden ilk tercih betiktir.
    - Betik yalnız ADR-139'un kendi verisini (ayırmalar, deney satırları) kaldırır. Önce `experiment_usage` dışa aktarılmalıdır.

**Onaydan sonra güvenli canlı geçiş sırası** (canlı servis ana ağaçtan çalışır ve ölen işçiyi diskten yeniden başlatır; bu yüzden servis durmadan ana ağaçta hiçbir dosya değişmez):
1. Disk ≥ 25 GB (§2) → **birleşik prova ağacında** tam test takımı geçer.
2. ADR-139 ve otonomi döngüsü ADR'si (140) onayı.
3. Eski kodla `mentis backup create` + `mentis backup tatbikat` (şifreli yedek SSD'ye, geri okuma doğrulamalı).
4. Servis durdurulur: mentisd, işçi, panel. Durduğu doğrulanır.
5. Ana ağaçta 137 → 138 → 139 → 140 birleştirme (`.venv` commit edilmez).
6. `mentis migrate` (otomatik anlık kopya alır; hata olursa kendiliğinden geri kurar) → `mentis status` şema 43.
7. Servis başlatılır → ilk 30 dk gözlem: `model.quota_hold`, `used_24h`, `rhythm_runs`.
8. 4 ritim imzası (otonomi döngüsü, 140) → ilk otonom ticari döngü (§5).
9. Sorun çıkarsa: servis durur → `experiment_usage` dışa aktarılır → geri dönüş betiği → eski koda dönüş → başlatma.

## 5. İlk gerçek otonom ticari döngü: hazır, canlıda **BLOCKED**

Otonomi döngüsünün (140) kodu canlı verinin kopyasında çalıştırıldı. `route_focus`, `pick_ticari` ve `ticari_question` işlevlerini ritim değil Claude Code elle çağırdı; seçimi ve soruyu MENTIS'in kodu, girdiyi MENTIS'in kendi odak kayıtları verdi. Karar ve görevi yazan `plan_ticari` **çalıştırılmadı**. Sonuçlar:
- Son 3 odak kaydından 5 iş çıkardı: 2 A, 2 B, 1 C.
- En değerli A işi olarak **VEN-SUREKLI-TEST**'i seçti (3 odakta geçiyor, sıra 0).
- Araştırma sorusunu kendisi üretti. Soru sızıntı ve kişisel veri denetiminden geçti.
- Canlıda bu işin yapılması için kalanlar: göç, birleştirme, ritim imzası ve payda yer.

**Durum:** bu bir izole sonuçtur. Gerçek araştırma, karar ve yeni görev canlıda henüz **olmadı**. Elle görev açılmadı ve sayılmadı.

## 6. Kullanıcıdan istenen toplu kararlar
1. **Disk:** Colima diskleri SSD'ye kopyalanıp yerinde symlink'e çevrilsin mi (§2)? Docker şu an kullanılmıyor; kullanılacaksa SSD takılı olmalı.
2. **ADR-139 onayı:** gönderim anına göre pencere, deney ayırma, rezervasyon parametresi.
   - Güvence: aşım tek çağrının tahmin hatasıyla sınırlı.
   - Bedel: bekleme sırasında payın sonunda en çok bir rezervasyon kadar boş kalır. Bu bir üst sınır tahminidir; kenarda gerçekte kalan boşluk ölçülmedi.
   - Claude araştırmada rezervasyon büyüklüğü (canlı kopya, ölçüldü):
     - "son 20'nin en büyüğü" (şu anki): medyan 165 bin (%8), p90 251 bin (%12,5), en çok 322 bin (%16). Aşan çağrı %7,9, en büyük aşım 127 bin.
     - "üst çeyrek" (A.3): medyan 40 bin (%2), p90 138 bin. Aşan çağrı %25, en büyük aşım 236 bin.
   - Seçim: daha az aşım mı, daha az boş pay mı?
3. **Otonomi döngüsü ADR'si (140) onayı ve 4 ritim imzası.** Bu, girişim özetlerinin PUBLIC web araştırmasına girmesine onay da demektir.
4. **Geçiş izni:** §4 sırasıyla birleştirme, yedek, canlı göç, yeniden başlatma.
5. **Geçici dosyaların temizliği** (hepsi bu oturumun ürünü; kaldırma kararı kullanıcının):
   - paylaşılan depoda worktree olarak kayıtlı **üç** prova ağacı (dal yok): `agac` (A.3; kesilen komuttan yarım uygulanmış yamalar), `agac-v2`, `agac-v3` (+ `tests/test_geri_donus_prova.py`);
   - `scratchpad/goc/canli-kopya.db`: canlı veritabanının 600 MB salt-okuma kopyası; özel veri içerir, SSD'ye kopyalanmadı;
   - `/tmp/x`: yanlışlıkla oluşan küçük dosya listesi.

## 7. MENTIS'in yaptığı / Claude Code'un yaptığı
| İş | Yapan | Kanıt |
|---|---|---|
| **GEL-IZIN-ONUCUS** önerisi: "görev göndermeden önce sağlayıcı, veri sınıfı ve maliyet ön kontrolü" | **MENTIS** (öz değerlendirme görevi `TASK-OZ-C9C5B68731`, 12.11 08:26). Görevi kimin başlattığı `[DOĞRULANACAK]`: karma kimlik CLI ile başlatılmayı düşündürüyor. | `improvements` kaydı; denetim kaydı seq 2247, aktör `agent:sample_agent` |
| Kota israfının başarısızlıkların ana nedeni olduğu tespiti; ölçüt "kota kaynaklı yeni başarısızlık 0" | **MENTIS** (ritim öz değerlendirmeleri `TASK-OZ-20261116T1800`, `…17T0000`, `…17T0600`) | `focus_log` (K50) |
| ADR-139 tasarımı, kodu, testleri, risk incelemesi | **Claude Code** | bu dal |
| "0 görev üreten ritimlerin teşhisi" (GEL-RITIM-ONAR) | Tespit **MENTIS**'in; teşhis yapılmadı | Canlı: 17.11 12:00'den beri `RTM-OGRENME-GUNLUK` her saat "0 görev" üretiyor. Aynı zaman aralığında Claude payı dolu; muhtemel neden bu `[DOĞRULANACAK]`. Kayıt nedeni yazmıyor. |
| SUREKLI-TEST'in seçimi ve araştırma sorusu | **MENTIS kodu**; Claude Code elle çağırdı (izole kopya) | §5 |
| Disk incelemesi, göç provası, entegrasyon | **Claude Code** | §2, §4 |

**Sonuç:**
- MENTIS kendi sorunlarını kayıtlarından tespit ediyor. Kota israfını ana başarısızlık nedeni olarak kendisi adlandırdı.
- ADR-139 bu tespitle **ilgili ama aynı iş değil.** GEL-IZIN-ONUCUS izin, sağlayıcı ve maliyet ön kontrolünü görev alınırken ister. ADR-139 ise Gateway'de belirteç payı denetimidir. GEL-IZIN-ONUCUS'un kendisi hâlâ açıktır.
- Kodu anlama, yama üretme ve sınama adımları hâlâ insanda ya da Claude Code'da. MENTIS'in kendi yaptığı kod değişikliği: 0.

## 8. Sonraki en değerli adım
1. **Karar 1 (disk) ve karar 4 (geçiş)** → tam test → canlı geçiş → ilk gerçek otonom ticari döngü. Yeni kod gerekmez.
2. Kararlardan bağımsız ilk EVOLUTION adımı: **GEL-OZ-YAMA'nın en dar sürümü.**
   - MENTIS'in kendi B işinden (ör. GEL-RITIM-ONAR) izole bir worktree'de teşhis + yama + test üretmesi.
   - Kabul: insan yazmış gizli test geçer; birleştirme kullanıcı onaylı.
   - İlk aday GEL-RITIM-ONAR, çünkü çekirdeğe dokunmadan kayda "neden" yazmakla başlayabilir.
