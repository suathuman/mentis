> MENTIS Şartnamesi v1.1 · Bölüm 19 · [Dizin](../README.md) · [Çalışma protokolü](../CLAUDE.md)

# 19. Runtime, Mac, SSD, bulut ve veri yerleşimi

## 19.1. Kullanıcının doğrulanan cihaz/çalışma bağlamı

- **Mac:** M4 MacBook Air, **256 GB dahili depolama**; RAM miktarı burada doğrulanmadı, bu nedenle iş yükü planında uydurulmaz.
- **Harici SSD:** **Lexar SL300 2 TB**, APFS/GPT biçimlendirilmiş, kullanıcı tarafından **“MENTIS SSD”** adıyla görünürlüğü doğrulanmış. Önceden kabul edilen ortak üst dizinler: `01_MENTIS`, `02_Claude_Projects`, `03_Documents`, `04_Exports`. *11.11.2026 kontrolü:* SSD'de bu dizinler yok; görülen üst dizinler `MENTIS`, `PROJEKTE`, `DOKUMENTE`, `EXPORTE`, `WERKZEUGE`, `WISSEN`, `SYSTEM`, `PC-DATEN`, `CLAUDE-SITZUNGEN`, `BACKUP-VORBEREITUNG`. §19.2 yerleşimi öneri olarak kalır; gerçek düzenle eşlenmesi `O-14` kapsamında yapılır.
- Harici SSD **MENTIS verileri + Claude Code projeleri + MacBook yedek ihtiyaçları** için ortak kaynak olarak düşünülmüştür. Bu düzen tek başına bağımsız yedek sağlamaz; birincil veriyle yedeğin aynı fiziksel diskte olması tek arıza noktasıdır.
- APFS olarak biçimlendirilmiş olmak **şifreli** olduğuna tek başına kanıt değildir; gerçek APFS encryption/FileVault/anahtar erişimi doğrulanmalıdır. Hassas hafıza ayrı şifreleme ve yedek politikasına tabidir.

## 19.2. Önerilen SSD alt yerleşimi [TASARIM]

```text
MENTIS SSD/
  01_MENTIS/
    archives/              # Şifreli ve yetkili dijital arşiv
    workspace_cache/       # Yeniden oluşturulabilir çalışma verisi
    research_sources/      # Orijinal/izinli araştırma kopyaları
    model_assets/          # Yerel model/indeks dosyaları (uygunsa)
    artifacts/             # MENTIS proje üretimleri
    encrypted_snapshots/   # Bağımsız yedeğin yerine GEÇMEZ
  02_Claude_Projects/
    repos/
    worktrees/
    sandboxes/
  03_Documents/
  04_Exports/
```

**Önemli:** Canlı izin otoritesi, acil durdurma, en son kritik görev kaydı ve bulut devrinin güvenilir altyapısı yalnızca çıkarılabilir SSD'ye bağlı olmamalı. SSD çıkarılınca lokal-only görevler güvenli beklemeye alınır; basit kontrol ve gerekli kullanıcı bilgilendirmesi mümkün kalır.

## 19.3. Yerel/bulut konum kuralı

- **Yerel öncelik:** Kişisel ham arşiv, özel projeler, Mac uygulama kontrolü, kullanıcı onayı ve yerel sürüm/anahtar yönetimi.
- **Yetkili bulut:** Kamu araştırması, izinli API polling, uzun bağımsız testler, ticari veri alt kümeleri ve Mac'e bağımlı olmayan işler.
- **Minimal disclosure:** Göreve gereken veri/alanların dar ve geçici aktarımı; tenant/ülke/sağlayıcı kontrolleri.
- **Kalıcı görev:** Tek owner ve kalıcı checkpoint; cloud işinin bağımsız otoritesi o görev için açıkça seçilir. Mac ve cloud aynı SQLite dosyasına ağdan erişmez.
- **Gizli veri:** Kullanıcının izni olmadan yeni model veya bulut sağlayıcısına taşınmaz.

## 19.4. Önerilen başlangıç veritabanı topolojisi [ADAY]

**Yerelde SQLite**, Mac/masaüstü yerel işlemlerinde hafif kanonik/veri cache ve görevler; **bulutta PostgreSQL**, yetkili çok worker'lı iş akışları için uygun başlangıç adayları. SQLite WAL ayrı makinelerin ağ paylaşımı üzerinde ortak yazma için kullanılmaz. Bu öneri testle kesinleşir; bir kaydı iki bağımsız kanonik veri tabanında eş zamanlı güncelleme sorunu çözülmeden üretime geçilmez. PostgreSQL RLS faydalı ama ayrıcalıklı roller/uygulama güvenliği ayrıca kontrol edilmelidir.

## 19.5. Hibrit görev devri ve bulut sürekliliği

*Aşama notu: Aşama B (Faz 4+) için geçerlidir; bkz. §19.7.*

Bir görev cloud'a verilecekse: `data_classification` uygun, `permissions` güncel, `worker_capability` uygun, `handoff checkpoint` yazılmış, `owner lease` yenilenmiş, `budget` ayrılmış, `provider/data sharing` yetkili olmalı. Mac kapalıyken yalnızca uygun cloud-compatible görev devam eder; kişisel dosya ve ekran gerektiren iş bekler. İptal edilmiş izinle çalışan stale worker'ın dış işlem yapma yolu Action Gateway'de durdurulur.

## 19.6. Yedekleme [KARAR + ADAY]

- Sürümlü geçmiş, değişiklik öncesi checkpoint, **bağımsız şifreli** backup, adaptif saklama, düzenli gerçek restore testleri.
- Ayrı fiziksel **Time Machine diski** yerel Mac sistem geri yüklemesi için güçlü öneri; MENTIS SSD tek yedek sayılamaz.
- Önceden araştırılan adaylar: **Arq + Backblaze B2** (seçici şifreli/sürümlü off-site yedek için öne çıkan aday), Backblaze Personal, IDrive ve uygun alternatifler. **Kullanıcının bağladığı/ödediği servis olarak varsayılmaz.** Lisans, veri bölgesi, erişim, maliyet, restore testi ile seçilir.
- Git geçmişi kod sürümleri için gereklidir, finans/kritik memory olay yedeğinin tek başına yerini tutmaz.
- RPO/RTO tür bazında tanımlanacak: finans/audit/izin kritik, geçici araştırma cache yeniden üretilebilir, kişisel archive korunmuş.
- Kurtarma, daha önce uygulanmış silme/tombstone politikalarıyla uyumlu olmak zorunda.

## 19.7. Kontrol düzlemi topolojisi — aşamalı [TASARIM — ADR-035]

v1.0'da Guardian Registry, Action Ledger ve Pulse kaydının fiziksel yeri açıktı (`O-09`, `O-12`). Bu karar şemayı belirlediği için Faz 1'den önce bağlanmalıdır. Öneri iki aşamadır.

### Aşama A — Mac-tek (Faz 1–3)

- Guardian Registry, Action Ledger, Pulse Task Authority ve bütçe rezervasyon defteri **Mac'in dahili diskinde** tek bir yerel kontrol veritabanındadır (SQLite **[ADAY]**). Çıkarılabilir SSD'de değildir (§19.2).
- Bulut worker yoktur. **Mac kapalıyken hiçbir iş koşmaz**; bu bilinçli bir sınırdır ve Mission Control'de açıkça gösterilir (I-16).
- Tüm dış eylemler Mac'teki Action Gateway'den geçer.
- Kontrol veritabanı şifreli olarak bağımsız hedefe yedeklenir; geri yükleme G35 ile denenir.
- Maliyeti sıfıra yakındır; ADR-032 sınırını zorlamaz.

### Aşama B — Kontrol düğümü (Faz 4+)

- Tek, küçük, sürekli açık bir bulut düğümü ve PostgreSQL **[ADAY]**: Guardian Registry, Action Ledger, bütçe rezervasyonları ve `CLOUD` yetkili görevlerin Pulse kaydı burada kanoniktir.
- Mac: özel arşiv, Memory ve yerel-only görevlerin yürütücüsü olarak kalır.
- Her görev oluşturulurken `authority_location: MAC | CLOUD` alır. Değer yalnızca açık bir **devir işlemiyle** değişir; devirde lease epoch'u artar ve eski sahibin yazmaları reddedilir (§6.4).
- `CONFIDENTIAL` ve `RESTRICTED` içerikli görevlerin yetki konumu **her zaman `MAC`**'tir. Kontrol düğümüne ham özel veri gitmez; yalnızca kimlikler, durumlar, hash'ler ve şifreli payload referansları gider.
- Mac, Guardian politikalarının **imzalı ve kısa ömürlü** bir kopyasını tutar. İnternet yokken yalnızca R0–R1 yerel dahili iş sürer; dış eylemler ve R2+ fail-closed durur.

### Geçiş koşulları

- A'dan B'ye geçiş G05, G08 ve G43 (uzaktan onay) geçilmeden üretime alınmaz.
- B'nin ölçülmüş aylık maliyeti ADR-032 sınırına sığmıyorsa B ertelenir, sistem Mac-tek çalışmaya devam eder (`O-34`).
- Geçiş bir şema göçüdür: G36 kapsamında, yedek ve geri dönüş planıyla yapılır.

Bu öneri `O-12`'yi **tasarım düzeyinde** kapatır; gerçek kapanış ağ bölünmesi ve kurtarma testleriyle olur.
