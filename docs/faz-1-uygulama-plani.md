> MENTIS Şartnamesi v1.1 · [Faz 1 iş planı](faz-1-is-plani.md) · [Faz 1 senaryoları](faz-1-senaryolari.md) · [Açık kararlar](25-acik-kararlar.md) · [Dizin](../README.md)

# Faz 1 uygulama planı [ONAYLI — 11 Kasım 2026]

**Durum:** ONAYLI. Kullanıcı 11 Kasım 2026'da planı, §3'teki K1–K6 önerileriyle birlikte onayladı ve MENTIS SSD'nin alan olarak kullanılmasına izin verdi (K3: yedek hedefi SSD'de). Sonraki oturumlar "onaylı planın N. adımı" diye bu dosyaya atıf yapar.

Bu dosya [Faz 1 iş planındaki](faz-1-is-plani.md) 14 adımın her biri için modülü, teknoloji seçimini (gerekçesiyle) ve test senaryolarını verir. Kapsam yalnızca Faz 1'dir: model çağrısı, bulut, ücretli servis ve dış hesap yok.

## 1. Bu Mac'te ölçülenler (11.11.2026)

| Ölçüm | Değer | Sonucu |
|---|---|---|
| macOS / işlemci | 26.6.2, arm64 | — |
| RAM | 16 GB | `O-15`'in RAM kısmı ölçüldü; termal profil ölçülmedi |
| Dahili disk | 228 GB, **12 GB boş (%94 dolu)** | Yedek ve test verisi dahili diskte birikmemeli; ağır bağımlılıklardan kaçınılır |
| FileVault | Açık | Canlı kontrol veritabanının durağan şifrelemesi için dayanak (bkz. §3, karar K2) |
| Python | 3.14.7, SQLite 3.53 | Yeterli |
| Swift derleyici | 6.1.2 (Command Line Tools) | Kimlik doğrulama yardımcısı için yeterli; tam Xcode yok |
| Rust | Kurulu değil | Rust çekirdek seçilirse ek kurulum ve öğrenme maliyeti |
| Node / uv | 22.20 / 0.12 | uv kullanılacak; Node'a Faz 1'de ihtiyaç yok |

## 2. Yığın seçimi (her biri için adım 1'de ADR yazılır)

| Katman | Seçim | Gerekçe | Bilinen bedel |
|---|---|---|---|
| Dil | **Yalnızca Python 3.14** (tek istisna: adım 10'daki küçük Swift yardımcısı) | Kurulu; denetim aracı zaten Python; SQLite ve süreç denetimi standart kütüphanede; Faz 1 kapılarını geçirmek için en kısa yol | Güvenilir çekirdeğin Rust'a taşınması (`O-08`) ileride ayrı iştir. Sözleşmeler dilden bağımsız, testler senaryo kimliğiyle yazıldığı için taşıma yolu açık kalır |
| Paket/ortam | uv + `pyproject.toml` + kilit dosyası | Kurulu; sürüm sabitleme | — |
| Test / biçim | pytest, ruff | Yaygın, hafif | — |
| Veritabanı | SQLite (standart kütüphane), WAL, `synchronous=FULL` | §19.7 Aşama A adayı; sunucu yok, maliyet yok | Tek makine, tek yazıcı süreç |
| Süreç modeli | Kontrol süreci (`mentisd`) + ayrı işçi süreci; aralarında Unix soketi. Veritabanını yalnızca kontrol süreci ve `mentis` komutu açar | Öldürme testleri gerçek süreç ister; işçinin veritabanına doğrudan yazamaması `O-46`'yı Faz 1'de daraltır | Aynı macOS kullanıcısı; tam yalıtım değil (`O-46` açık kalır) |
| Şifreleme | `cryptography` kütüphanesi (AES-256-GCM, anahtar sarma) | Bakımlı; kendi kripto ilkelimizi yazmıyoruz | Yeni bağımlılık: lisans ve sürüm kaydı adım 11'de |
| Özet standardı | RFC 8785 (`rfc8785` paketi, 0.1.4 mevcut) | §5.12 adayı | Paket küçük; doğruluğu standart test vektörleriyle sınanır |
| Kimlik doğrulama | Swift yardımcı program + macOS yerel kimlik doğrulama | §5.12 adayı | **[DOĞRULANACAK]**: adım 10 bir prototiple başlar (`O-36`, `O-47`) |
| Ekran | Kontrol sürecinin 127.0.0.1'de sunduğu sade HTML sayfası; derleme zinciri ve npm yok | En az parça; ileride Tauri penceresine taşınabilir | Yerel HTTP yüzeyi: oturum belirteci ve Origin denetimi şart |
| CI | Yerel: `make check` + git pre-commit kancası | "GitHub'a push yok" kuralı | Uzak CI yok |

Faz 1'de **kullanılmayanlar**: Rust, Tauri, React, Temporal, LangGraph, Cedar/OPA, PostgreSQL. Hepsi [ADAY] olarak kalır.

## 3. Onayla birlikte verilmesi gereken kararlar

Bu planın onayı aşağıdaki önerileri de kapsar; istemediğin maddeyi söylemen yeterli.

| # | Karar | Önerim | Neden şimdi |
|---|---|---|---|
| K1 | Tek dil | Python | G01-S3 "kullanılan her dil" Faz 1'de yalnızca Python olur; `docs/23` G01 ölçütündeki "Python/Rust/TS" ifadesi "kullanılan diller" diye okunur |
| K2 | Canlı kontrol veritabanının şifrelemesi | Faz 1'de FileVault + şifreli yedek; veritabanı dosyasının ayrı anahtarla şifrelenmesi sonraya | ADR-039 "kontrol veritabanı ayrı anahtarla şifreli" diyor; bu bir sapmadır. Alternatif (SQLCipher) derleme bağımlılığı getirir |
| K3 | Yedek hedefi | MENTIS SSD'de senin göstereceğin bir klasör | G35 "bağımsız hedef" ister. SSD dahili diskten bağımsızdır ama tek kopyadır ve site dışı değildir (`O-14` açık kalır) |
| K4 | Bütçe ayının sınırı | Europe/Zurich takvim ayı | G06-S5 "ay başı" diyor; saat dilimi yazılı değil |
| K5 | Sabit gider listesi | Sen verene kadar boş (`O-29`) | G06-S5 boş listeyle de sınanır; gerçek değerler sonra girer |
| K6 | Sözleşme değişiklikleri | §4'teki yedi öneri | Her biri ilgili adımdan **önce** `contracts/`'ta yapılır |

## 4. Sözleşme değişikliği önerileri (`O-39`–`O-45`)

Her değişiklik: önce `contracts/`, sonra `check_spec`, sonra kod. Action ve Permission şemaları sürüm 2 olur; bu gerçek bir göç olduğu için G36'nın sınandığı yer de burasıdır.

| Açık karar | Öneri | Adım |
|---|---|---|
| `O-42` şema sürümleme | Kayıtlar `schema_version` ile saklanır; eski sürüm okunurken yükseltici işlev uygulanır; şema dosyaları `contracts/schemas/v<n>/` altına alınır ve `check_spec` buna göre güncellenir | 3 |
| `O-39` izin ↔ araç | Tool Manifest'e `provider` ve `permission_action`; Permission `resource` altına `targets` (izinli hedef desenleri) | 6 |
| `O-43` tanımsız limit | `PENDING_…` limit = red (fail closed); şemada değil PDP kuralında | 6 |
| `O-40` onay kuralı | `risk_rules.yaml`'a `approval_policy` tablosu: R0–R1 izin kapsamında otomatik; R2 izin kapsamındaysa otomatik, değilse onay; R3 onay + yerel kimlik doğrulama; R4 yalnızca Mac'te onay. Sıra: en yüksek `at_least`, sonra `raise_by`, üst sınır R4. `null` eşik: para hareketi R3, çoklu alıcı bir sınıf yükselir | 7 |
| `O-45` kural yüklemleri | Her kural kimliği için kodda bir yüklem; açılışta ve testte birebir eşleşme denetimi | 7 |
| `O-41` idempotency | Action'a `logical_key`, `attempt` ve `outcome` alanları; `idempotency_key` = mantıksal anahtar + deneme. Geri alınamaz ve sağlayıcı anahtarı olmayan araçta mutabakat "yok" dese bile yeni deneme **taze onay** ister (yeni senaryo G03-S6) | 9 |
| `O-44` silme kayıtları | Şifreli, yalnızca eklenen silme günlüğü; silme anında yedek hedefine de yazılır | 11 |

## 5. Adımlar

Büyüklük görelidir (K küçük, O orta, B büyük); takvim değildir. Zaman kutusunu sen belirlersin (`O-33`).

### Adım 1 — Depo iskeleti ve yerel CI (K)

- **Modül:** kök yapı. §21.2'den yalnızca Faz 1'de dolacak klasörler açılır: `kernel/` (contracts, pulse, guardian, gateways, capability_factory, finance_ledger, observability), `apps/cli`, `apps/desktop`, `infrastructure/migrations`, `infrastructure/backup`, `tests/`.
- **Sapma:** Python paket adlarında tire olamaz; `capability-factory` → `capability_factory` vb.
- **Teslim:** `pyproject.toml`, kilit dosyası, `Makefile` (`make check` = ruff + pytest + `check_spec`), pre-commit kancası, yığın ADR'leri.
- **Test:** `make check` temiz depoda geçer; bilerek bozulan bir örnekle kalır.

### Adım 2 — Sözleşme doğrulama · G01 (K)

- **Modül:** `kernel/contracts`: şema yükleyici, doğrulayıcı, RFC 8785 serileştirici.
- **Senaryolar:** G01-S1 (örnekler geçer), S2 (19 fixture reddedilir), S3 (YAML → nesne → kanonik JSON → nesne; içerik eşit), S4 (bilinmeyen `schema_version` açık hata), S5 (geçici kopyada alan eklenir, `check_spec` hata verir).

### Adım 3 — Kontrol veritabanı ve göç · G36 (O)

- **Modül:** `kernel/storage`, `infrastructure/migrations`.
- **Tasarım:** veritabanı `~/Library/Application Support/MENTIS/` altında (dahili disk, SSD değil). Numaralı SQL göçleri; her göç tek işlemde; her göçten önce otomatik anlık kopya; açılışta bütünlük denetimi.
- **Önce:** `O-42` sözleşme değişikliği.
- **Senaryolar:** G36-S1 (eski sürümde çalışan görev göçten sonra tamamlanır), S2 (göç ortasında süreç öldürülür; veritabanı ya eski ya yeni), S3 (başarısız göçte kopyadan dönüş), S4 (eski sürüm olay kaydı okunur).

### Adım 4 — Pulse çekirdeği · G02 (B)

- **Modül:** `kernel/pulse`; `workers/mac_local` (deterministik örnek işçi).
- **Tasarım:** geçişler çalışma anında `contracts/state_machines.yaml`'dan okunur. Her geçiş `state_version` koşullu güncellemedir. Lease süreli; fencing token görev başına tekdüze artar; her işçi yazması token taşır. Saat enjekte edilebilir.
- **Test düzeneği:** adlandırılmış çökme noktaları + rastgele `SIGKILL`; her test geçici veritabanıyla gerçek süreç başlatır.
- **Senaryolar:** G02-S1–S5 otomatik. G02-S6 (uyku/uyanma): saat sıçramasıyla otomatik **ve** gerçek uykuyla bir elle tatbikat; tatbikat kaydı rapora girer.

### Adım 5 — Olay outbox/inbox · G07 (O)

- **Modül:** `kernel/pulse/events`.
- **Tasarım:** durum değişikliği ve olay satırı aynı işlemde; dağıtıcı en az bir kez teslim eder; tüketici, etkisini ve inbox kaydını tek işlemde yazar. Her olay yazılmadan event şemasından geçer.
- **Senaryolar:** G07-S1–S4.

### Adım 6 — Guardian kaydı ve PDP · G04 (B)

- **Modül:** `kernel/guardian` (registry, pdp, audit).
- **Tasarım:** PDP saf işlevdir: (eylem, manifest, izinler, görev zinciri, zaman) → izin / red / onay gerekli + gerekçe. Varsayılan red. Denetim kaydı yalnızca eklenir ve zincirleme özetlidir. İzin yazımı yalnızca kullanıcı kimliğiyle açılmış oturumdan kabul edilir.
- **Önce:** `O-39`, `O-43` sözleşme değişiklikleri.
- **Senaryolar:** G04-S1–S9. S7 için denetim kaydında tohumlanmış sahte sır aranır; S8 gönderim öncesi iptal; S9 dış içerikten izin yazma denemesi.

### Adım 7 — Tool Manifest ve risk türetme · G41 (O)

- **Modül:** `kernel/capability_factory` (manifest kaydı), `kernel/guardian/risk`.
- **Tasarım:** risk = en yüksek(manifest tabanı, kural tablosu). Kural dosyasının özeti kayıtlıdır; özet değişmişse Guardian yeni tabloyu R4 onayı olmadan kullanmaz ve eski sürümle verilmiş onaylar geçersizleşir. "İlk kez kullanılan hedef" için görülen hedefler tablosu.
- **Önce:** `O-40`, `O-45`.
- **Senaryolar:** G41-S1–S8.

### Adım 8 — Budget Governor · G06 (O)

- **Modül:** `kernel/guardian/budget`; `kernel/finance_ledger` (yalnızca gerçekleşen gider kaydı).
- **Tasarım:** tutarlar tam sayı rappen. Rezervasyon tek işlemde tüm üst düğümleri denetler. Rezervasyonun süresi vardır; süresi dolan geri döner. Kök sınır CHF 300 hedef kaydından okunur.
- **Senaryolar:** G06-S1–S5; S2 yüz eşzamanlı istemciyle.

### Adım 9 — Action Gateway ve Action Ledger · G03 (B)

- **Modül:** `kernel/gateways/action`; test için ayrı süreçte sahte sağlayıcı.
- **Tasarım:** `DISPATCHED` kaydı diske yazılmadan sağlayıcı çağrılmaz. Yeniden başlatmada sonucu olmayan her `DISPATCHED` eylem `UNKNOWN` olur ve manifestteki yöntemle mutabakata girer. Sahte sağlayıcı dört arıza üretir: yaptı-yanıt kayıp, yapmadı-yanıt kayıp, gecikme, ulaşılamaz; kendi etki günlüğü testte sayılır.
- **Gerçek araç:** `fs.write_project_file` (izinli proje kökünde atomik yazma, önceki içerik saklanır; mutabakat dosya özetiyle).
- **Önce:** `O-41`.
- **Senaryolar:** G03-S1–S5 ve önerilen G03-S6.

### Adım 10 — Onay ve kimlik doğrulama · G43 (B)

- **Modül:** `kernel/guardian/approval`; `apps/local_controller/mentis-auth` (Swift).
- **Önce prototip [DOĞRULANACAK]:** komut satırından derlenen yardımcının (a) yerel kimlik doğrulamayı tetikleyebildiği, (b) imza anahtarını yalnızca kendisinin okuyabildiği gösterilir. Tutmazsa durulur ve seçenekler sana getirilir; varsayımla devam edilmez.
- **Tasarım:** imza anahtarı Python süreçlerine hiç verilmez; yardımcı kimlik doğrular ve özeti imzalar. Guardian sırasıyla denetler: imza, eylem kimliği, yeniden hesaplanan payload özeti, süre, tüketilmemişlik, politika sürümü, risk sınıfına uygun yöntem. Tüketme ile `AUTHORIZED` geçişi tek işlemdedir.
- **Senaryolar:** G43-S1–S8 sahte kimlik sağlayıcıyla otomatik; gerçek Touch ID/parola ile bir elle tatbikat.

### Adım 11 — Anahtarlar, şifreleme, yedek · G35, G44 (B)

- **Modül:** `kernel/guardian/keys`, `infrastructure/backup`.
- **Tasarım:** kök anahtar Mac anahtar deposunda. Veri anahtarları hem kök anahtarla hem kurtarma anahtarıyla sarılır. Kurtarma anahtarı 256 bit rastgeledir, bir kez gösterilir, hiçbir yere yazılmaz. Yedek: çevrimiçi anlık kopya → bütünlük denetimi → şifreleme → hedefe yazma + özet. Geri yüklemeden sonra silme günlüğü uygulanır ve yarım eylemler mutabakata girer.
- **Önce:** `O-44`; K2 ve K3 kararları.
- **Senaryolar:** G35-S1–S6, G44-S1–S4. **Elle tatbikat gerekir:** G44-S1 için ikinci bir macOS kullanıcı hesabı (senin açman gerekir); G35-S6 ölçümleri runbook'a yazılır.
- **Runbook'lar:** `docs/runbooks/` şablonlarındaki `PENDING` alanlar burada dolar.

### Adım 12 — Durdurma · G34 (O)

- **Modül:** `kernel/guardian/stop`, `apps/cli` (`mentis stop`, `mentis resume`).
- **Tasarım:** durdurma bir veritabanı kaydıdır, sinyal değildir; eylemi `DISPATCHED` yapan işlem aynı işlemde durdurma kaydına bakar. `mentis stop` kontrol süreci yanıt vermese de doğrudan veritabanına yazar. Devamda bekleyen her eylem baştan doğrulanır, eski onaylar geçersizdir.
- **Senaryolar:** G34-S1–S9; S3 kontrol süreci ve ekran kapalıyken.

### Adım 13 — Asgari 2D ekran · G31 (O)

- **Modül:** `apps/desktop` (sade HTML + küçük betik), `kernel/observability` (durum uçları).
- **Tasarım:** "çalışıyor" bilgisi saklanan durumdan değil geçerli lease'ten türetilir. Her öğe son teyit zamanını taşır; bağlantı koparsa sayfa her şeyi "bayat" işaretler. Sayfa hiçbir durumu tarayıcıda saklamaz. Onay düğmesi yalnızca arka uç kaydı oluşunca "onaylandı" gösterir.
- **Senaryolar:** G31-S1–S4, tarayıcı otomasyonuyla. Otomasyon aracı disk kullanımı ölçülerek seçilir (12 GB boş alan).

### Adım 14 — Uçtan uca gösterim · tüm kapılar (O)

- **Akış:** görev oluşturulur → planlanır → Guardian riski türetir → onay istenir → yerel proje dosyası değişir → kanıt kaydedilir → `COMPLETED`. Akış her çökme noktasında bir kez öldürülüp sürdürülür; dosya iki kez yazılmaz.
- **Kabul:** 13 kapının tüm senaryoları yeniden koşulur; gösterim temiz kullanıcı hesabında elle bir kez çalıştırılır.
- **Rapor:** `built / functional / reliable`; `value_verified` iddia edilmez. Açık kalanlar `docs/25`'e.

## 6. Her adımın ortak kuralları

1. Önce senaryo kimliğiyle test (`tests/` altında, ör. `test_G02_S3_…`), sonra kod, sonra `make check`.
2. Bulunan her hata yeni senaryo olur ve `faz-1-senaryolari.md`'ye eklenir.
3. Kapının tüm senaryoları geçmeden adıma "çalışıyor" denmez.
4. Adım sonunda kısa rapor ve yerel commit; push yok.
5. Şartnameyle çelişki veya doğrulanamayan varsayım çıkarsa durulur ve sorulur.

## 7. Bu planın kapsamadıkları ve riskleri

- **Elle tatbikatlar otomatikleştirilemez:** gerçek uyku (G02-S6), gerçek kimlik doğrulama (G43), temiz hesapta kurtarma (G44-S1), uçtan uca gösterim (adım 14). Bunlar yapılmadan ilgili kapı `reliable` raporlanmaz.
- **Adım 10 en belirsiz adımdır:** macOS'un komut satırı yardımcısına izin verdikleri bu Mac'te denenmedi.
- **Süreç yalıtımı kısmidir:** aynı kullanıcıda çalışan kötü niyetli bir süreç veritabanı dosyasına erişebilir (`O-46`). Faz 1'de güvenilmeyen kod çalışmadığı için kabul edilir; Faz 2'den önce kapanmalıdır.
- **Disk:** dahili diskte 12 GB boş alan var; test artıkları her koşudan sonra silinir, yedekler SSD'ye gider.
- **Bağımsız güvenlik incelemesi yok:** kripto ve onay tasarımı bu planda yalnızca gözden geçirmeyle sınanmıştır.

## 8. Uygulama sonucu

14 adım 11 Kasım 2026'da yazıldı. Sonuç, plandan sapmalar ve yapılmayan elle tatbikatlar [Faz 1 raporundadır](faz-1-rapor.md). Adım 10'daki prototip tuttu (ADR-049).
