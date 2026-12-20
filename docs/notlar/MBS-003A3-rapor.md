# MBS-003A.3 — Yalıtılmış zekâdan işletimsel otonomiye: rapor (17.11.2026)

> **Düzeltme (MBS-003A.4):** bu rapordaki "aşım 0" ve "eşzamanlı işler payı aşamaz" ifadeleri geri çekildi. Doğrusu: aşım tek çağrının tahmin hatasıyla sınırlıdır. Ayrıntı: `MBS-003A4-rapor.md` §3.

**Kademe:**
- ADR-139: `BUILT + FUNCTIONAL` (yalıtılmış, sahte model). `RELIABLE` değil: 12 test ve 3 tekrar bunu kanıtlamaz. Canlıda değil.
- İlk gerçek otonom ticari iş: `BLOCKED`.
- `VALUE_VERIFIED`: yok.

## 1. Canlıya geçişi engelleyen gerçek nedenler (yeniden ölçüldü, salt-okuma)

| Engel | Ölçüm | Etki |
|---|---|---|
| Boş disk | 15–16 GB (gerekli 25 GB) | Tam test → commit → birleştirme zinciri başlayamıyor. |
| Claude payı | Kayan 24 saat 2.037.935 / 2.000.000 | 6 READY görev (112–232 dk) bekliyor; hepsi Claude'a bağlı. İlk boşalma ~20:03 (Zürih), ama sistem payın kenarında sürekli çalışıyor. 7 günde VENTURES 18,8 M, CORE 2,5 M giriş belirteci. |
| Otonomi ritimleri | Canlıda kayıtlı değil | Dört ritmin imzası, birleştirme ve servisin yeniden başlatılması gerekir. |
| ADR-139 | Önerildi, onaylanmadı | Onay yokken yalıtılmış gerçek çağrı canlı defter dışında kalır; bu yüzden yapılmadı. |

**Canlı çekirdek sağlıklı.** Servis 2 gün 15 saattir çalışıyor. Son 24 saatte 190 görev tamamlandı, 209 model çağrısı başarılı oldu. HTTP 2 ms içinde yanıt veriyor.

**"Takılı HTTP iş parçacığı" (Thread-272) takılı değil.**
- Kontrol soketine (`mentisd.sock`) kalıcı bir istemci bağlantısının istek iş parçacığı. İşçi (pid 88088) bu sokete bağlı; ama Thread-272'nin tuttuğu fd 8'in karşı ucu belirlenemedi, sahibi `[DOĞRULANACAK]`.
- Örneklerin %56'sı istek bekliyor, %44'ü SQLite sayfa okumasında (pread).
- Pay sorgusu `state` dizinini kullanıyor ve her çağrıda ~9.400 satırı geziyor; sıcak önbellekte ~10 ms.
- ADR-139 bu sorguyu Gateway'e de eklediği için göç 0043 `model_calls(created_ms)` dizinini ekliyor. Canlıdaki etkisi ölçülmedi `[DOĞRULANACAK]`.

**Süresi dolan izin bulunamadı.** 11 etkin izin, 9 ritim ve cihaz kaydında en erken bitiş 09.11.2036. Raporlarda böyle bir iddianın kaynağı da bulunamadı. CLI oturum süreleri okunmadı (gizli dosya).

### Disk (salt-okuma; hiçbir şey silinmedi ya da taşınmadı)

| Aday | Boyut | Not |
|---|---|---|
| Chrome `code_sign_clone` artıkları (`/private/var/folders/.../X/`) | `du` 181 GB gösteriyor (APFS klonları paylaşır; gerçek kazanç ölçülmedi) | 89 kopya, 8 sürüm. Diskteki uygulama 157.0.8103.79; ama Chrome 2,5 gündür açık ve 8 kopya 157.0.8103.51, büyük olasılıkla çalışan yapı: bunlara dokunulmamalı. Güvenli alt küme 156.x (5 sürüm, 82 kopya): en çok ~10 GB `[DOĞRULANACAK]`. Tek başına 25 GB'a yetmeyebilir. |
| Colima Docker veri diski (`~/.colima/_lima/_disks`) | 20 GB (ölçüldü) | Çalışmıyor; son değişiklik 06.11. Başka projeye ait olabilir: SSD'ye kopya + doğrulama, sonra sahibinin kararı. Tek başına 25 GB koşulunu karşılatan tek ölçülmüş aday. |
| WhatsApp iletileri | 21 GB | Uygulama içinden yönetilir. |
| Claude `vm_bundles` | 6,7 GB | |
| iCloud UZH-yedek yerel kopyası | 6,3 GB | UZH korunur, dokunulmadı. |
| npm `_npx` önbelleği | 2,0 GB | |

Silme ya da taşıma kararı kullanıcınındır.

## 2. Güvenli biçimde çözülenler

### ADR-139 (yalıtılmış uygulandı)
Worktree `mentis-pay-denetimi`, dal `adim/pay-denetimi`, ADR-137 üstüne.
- **Gateway pay denetimi.** Pay doluyken çağrı gönderilmez ve AUTHORIZED kalır; görev PAUSED → READY olur. Pay açılınca aynı çağrı ile devam eder. Deneme hakkı ve görev kaybolmaz.
- **Rezervasyon.** Uçuştaki çağrı, sağlayıcı geçmişinin üst çeyreğiyle sayılır. FAILED rezervasyonu bırakır, UNKNOWN tutar. Eski rezervasyon 24 saatlik pencereden çıkar.
- **Sığma kuralı.** Kalan pay bu çağrının rezervasyonuna yetmiyorsa çağrı beklemeye alınır. Pencerenin boşalacağı an hesaplanır; pulse o ana dek almaz, böylece al-bırak döngüsü olmaz.
- **Deney muhasebesi.**
  - `tools/deney_pay.py on-denetim`: canlı defteri salt-okuma açar, deneyin tavanını aşan durumda deney başlamaz.
  - `ozet` ile kullanım özeti çıkarılır. `usage.import` (R4, imzalı) bir kez içe aktarır; ikinci kez ya da aynı karmayla reddedilir.
- **Kullanıcı komutu istisnası** (ADR-116) korunur. Pay değerleri değişmedi.
- **Canlı 17.11 yeniden oynatımı (benzetim):**
  - aşım 0 olurdu;
  - bedel **tahmini**: payın sonunda yaklaşık bir rezervasyonluk boşluk (~190–210 bin, günlük işin ~%10'u); ölçülmedi;
  - bekleme aile genelidir, yani sığabilecek küçük bir çağrıyı da bekletir;
  - naif oynatımda 19 çağrının 16'sı o anda beklerdi. Bu sayı abartılıdır: bekleyen iş kaybolmaz, pencere boşalınca yapılır.

### Entegrasyon sırası (benzetim)
- Ayrık çalışma ağacında 132b8e8 üstüne 137 → 138 → 139 → 140 sırasıyla uygulandı.
- Tek çakışma ADR envanter tablolarının son satırı (her dal aynı yere satır ekliyor); iki satır da tutularak çözüldü.
- `kernel/pulse/__init__.py`'de 138 ve 140 kendiliğinden birleşti.
- Birleşik ağaçta şartname "Tutarlı" (139 ADR), ruff temiz, 159 ilgili test geçti (ADR-139 düzeltmelerinden sonra yeniden koşuldu).
- Tam test takımı 25 GB koşulu yüzünden **çalıştırılmadı**.

## 3. İlk gerçek otonom iş
- **Durum:** `BLOCKED`. Gerçek model ya da web çağrısı yapılmadı.
- **Aday:** VEN-SUREKLI-TEST. MENTIS bunu MBS-003A.2'de kendi odak kayıtlarından kodla seçti: 3 odakta geçiyor, ilk sırada. Daha değerli bir aday kanıtlanmadı; GLADSHEIM eşit puanda ikinci.
- **Koşul zinciri:**
  1. 25 GB;
  2. tam test;
  3. 137 → 138 → 139 → 140 birleştirme;
  4. dört ritim imzası;
  5. servisin yeniden başlatılması;
  6. Claude payında bir araştırma çağrısına yer.

  Otonomi görevleri pulse'ta öncelik 0'da; pay açıldığında öğrenme işlerinden önce alınır.
- Bu oturumun kendi web araştırması MENTIS'in araştırması olarak sunulmadı ve yapılmadı.

## 4. Gerçek ve yalıtılmış sonuçların ayrımı

| Sonuç | Tür |
|---|---|
| Canlı ölçümler (pay, görevler, disk, iş parçacığı, izinler) | Gerçek, salt-okuma |
| ADR-139 davranışı (12 test; biri ayrı süreçli uçtan uca, 3 tekrar kararlı) | Yalıtılmış, sahte model |
| 17.11 yeniden oynatımı | Gerçek veri üzerinde benzetim |
| Ticari DEVAM (MBS-003A.2) | Yalnız sentetik |

## 5. Ölçümler (canlı, son 7 gün, salt-okuma)

| | CORE | VENTURES | EVOLUTION |
|---|---|---|---|
| Kendiliğinden tamamlanan görev | 46 (+11 kullanıcı komutu) | 8.976 (8.319'u karar modeli çağrısı) | `EVOLUTION` alanında kayıtlı görev 0. Ama ölçüm ve doğrulama işleri başka alanlara kayıtlı: OLCUM/OLCUM2 59, DOGRULUK 66, SINAV 13 (VENTURES), EVRIM 3 (CORE); toplam 141 tamamlandı |
| Başarısız / iptal | 8 / 0 | 192 / 144 | — |
| Giriş belirteci (başarılı) | 2,5 M Claude | 18,8 M Claude + 9,4 M Codex + 7,9 M karar modeli | — |
| Kayıtlı maliyet | CHF 14,11 | CHF 30,38 | — |

- **Karardan göreve:** 24 kararın 0'ı bir göreve bağlı. 2'si sonuç ve ders ile kapanmış; ikisi de kota dersi.
- **Görevden doğrulanmış sonuca:**
  - kullanıcı kabulü 0;
  - teslim kanıtı (testli kod) 24;
  - gelir 0.
- **Araştırmadan uygulamaya:** 45 ilke kullanım kaydı. Etkisi ölçülmedi; önceki ölçüm "gösterilemedi".
- **Gerçek müşteri kanıtı:** 0.
- **Yetenek geliştirmeyi kim yaptı:**
  - MENTIS'in kendisi: 0 öz değişim commit'i. Tek "Öz değişim" commit'i hattın kendisi.
  - 5 öneri YAPILDI durumunda; kayıtlarda yapan yazılmıyor, Claude Code'a ait olduğu `[DOĞRULANACAK]`. Bu oturumdaki üç dal Claude Code'undur.
- **Kullanıcı müdahalesi gerekenler:** 22 açık karar, 12 açık öneri, aşağıdaki onay paketi.

## 6. EVOLUTION: MENTIS kendi geliştiricisi olabilir mi?

| Yetenek | Var mı | Kanıt |
|---|---|---|
| Teknik eksikliği teşhis | Kısmen | Öz değerlendirme kök neden, çözüm ve kabul ölçütüyle öneri yazıyor (19 öneri). |
| İlgili kodu anlama | Yok | Kodu okuyan araçlı model adımı yok. ADR-117: Codex araç kullanımı atılıyor. |
| Çözüm tasarlama | Metin olarak | Önerinin "çözüm" alanı. |
| Yalıtılmış yama hazırlama | **Yok** | `selfchange.apply` yamayı dışarıdan alır ("bu komut yama üretmez"). |
| Bağımsız test | Var (ayrı yollar) | `selfchange` şartname, ruff ve pytest kapıları; VENTURES `deliver` gizli kabul testleri (24 kanıt). |
| Eski/yeni karşılaştırma | Ayrı | `bench.py` ölçüm setleri var ama öz değişime bağlı değil. |
| Güvenli kabul | Var, dar | Dört kapı ve geri alma. `ALLOWED` yalnız veri, belge ve arayüz; `domains/` ve `tests/` kapsam dışı. B işleri bu yoldan geçemez. |
| Başarısızlıktan öğrenme | Yok | Reddedilen öz değişim kaydedilmiyor. |

**En önemli eksik ve sonraki geliştirme adayı (GEL-OZ-YAMA):**
- Bir B işini, mevcut `deliver` döngüsünü (üret → gizli test → geri bildirimle yeniden dene) kullanarak `selfchange.apply` kapılarından geçen bir yamaya dönüştüren hat.
- İlk kapsam: `domains/`, kernel hariç. Testleri MENTIS değil, insan ya da ayrı bir çözücü yazar. Birleştirme kullanıcı onaylı olur.
- Büyük mimari çalışma başlatılmadı.

## 7. Kaynak kullanımı
- MENTIS için 0 model çağrısı.
- Canlı veritabanına 0 yazma.
- Servis yeniden başlatılmadı. Chrome ve diğer projelere dokunulmadı.
- Yalnızca bu Claude Code oturumu kullanıldı.

## 8. Git ve yedek
- Yeni worktree `~/Mentis/mentis-pay-denetimi` (`adim/pay-denetimi`, 132b8e8):
  - ADR-137 değişiklikleri staged (ana ağaçtaki staged değişikliğin kopyası; ana ağaç değişmedi);
  - ADR-139 değişiklikleri unstaged ya da izlenmeyen dosya;
  - commit yok; `.venv` sembolik bağı commit edilmemeli.
- Benzetim ağacı scratchpad'de, ayrık (`--detach`). Commit'leri yalnız orada; dal oluşturmadı.
- SSD yedeği: `kurtarma/2026-11-17-mbs-003a3-pay-denetimi/` (SHA256SUMS doğrulandı).
- **İki ADR-139 sürümü:**
  - otonomi ağacında TASLAK;
  - bu ağaçta ÖNERİ (güncel, uygulamayla uyumlu).

  Birleştirmede bu ağacınki geçerlidir; otonomi dalından ADR-139 dosyası ve envanter satırları alınmamalıdır (ekle/ekle çakışması).
- **Benzetim ağacı:** paylaşılan depoda worktree olarak kayıtlı (`scratchpad/entegrasyon/agac`). Ayrık HEAD üzerinde 4 atılabilir "sim" commit'i taşır. Kaldırma kararı kullanıcınındır.

## 9. Kullanıcı kararı gerekenler (toplu)
0. **Canlı göç:** mentisd şema uyuşmazlığında başlamaz. Canlıya alma, canlı veritabanında `mentis migrate` (0043) gerektirir: canlıya yazma, önce yedek ve onay.
1. **Disk:** Chrome klon artıkları ya da Colima diski. Hangisi temizlenecek / SSD'ye kopyalanacak?
2. **ADR-139 onayı.** Bedeli: payın sonunda ~%10 boşluk karşılığında aşım 0 ve deney muhasebesi.
3. **Otonomi döngüsü ADR'si (140, `adim/otonomi-dongusu` dalında) onayı ve dört ritim imzası.** Girişim özetlerinin PUBLIC araştırma sorusuna girmesi de bu onaya dahil.
4. **Birleştirme sırası 137 → 138 → 139 → 140** ve ardından servisin yeniden başlatılması.

## 10. Açık hedefler (kaybolmadı)
- MBS-003B: beceri v2 paketi.
- A/B/C öğrenme kazancı kolları (C kolu ADR-117 nedeniyle BLOCKED).
- K-7 ikinci çözücü: ADR-139 onayı ve deney muhasebesine bağlı.
- 22 sınıflanmamış açık karar.
- Rapor bağlantılarının doğrulanması.
- B/C işlerinin panelde gösterilmesi.
- Mission Control'de canlı ve deney kullanımı.
- GEL-OZ-YAMA.

## 11. Sonraki en değerli geliştirme
- **Onaylar gelirse:** canlıda ilk ticari doğrulama koşusu (SUREKLI-TEST). Bunun için hiçbir yeni kod gerekmez; yalnızca yukarıdaki koşulların sağlanması gerekir.
- **Onaylardan bağımsız:**
  1. rapor bağlantılarını doğruluk denetiminden geçirmek (DEVAM'ı geçici olmaktan çıkarır);
  2. GEL-OZ-YAMA tasarımı.
