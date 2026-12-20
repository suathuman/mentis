# Değişiklik kaydı

## Denetim turu, özerk kip, arşiv, ilk gerçek model — 11 Kasım 2026

Kullanıcı talimatı: yapılanları denetle, Touch ID gerekmesin, dijital ayak izini topla. Ayrıntı: [hedef değerlendirmesi](docs/hedef-degerlendirme.md).

- **İkinci bağımsız inceleme (Faz 2):** 11 doğrulanmış + 8 olası hata düzeltildi; `tests/test_review2_fixes.py`. Göç 0015.
- **ADR-058 özerk onay kipi:** `risk_rules.yaml` → `approval_profiles`; kimlik doğrulamasız Secure Enclave anahtarı; `mentis init --autonomous`, `mentis profile`. I-28 için uygulama notu (docs/26). R4 onayı, temsilci onayı, iletişim izni, veri matrisi ve CHF 300 sınırı değişmedi.
- **ADR-059 kişisel arşiv:** `kernel/archive.py`, göç 0016, `mentis archive`. Sır dosyaları alınmaz; sınıf `RESTRICTED`.
- **ADR-067 EVOLUTION:** ölçüt `acceptance_tests_v1`, `mentis evolution`, `ops/evrim/`, teslimatta `model_ladder`; strateji döngüsü (`strategy_bundle`).
- **ADR-066 teslimat hattı:** `kernel/delivery.py`, plan adımı `deliver`, göç 0021, `ops/teslimat/`.
- **ADR-065 değerlendirme ve deney:** `domains/ventures/scoring.py`, göç 0020, `mentis ventures score|demand|top|experiment-create|experiments`; `tools/icloud_parca.py`.
- **ADR-064 keşif:** `domains/ventures/signals.py`, plan adımları `fetch_each` / `pick_item` / `ingest_signals`, göç 0019, `ops/kesif/`.
- **3B Universe (ilk sürüm):** `apps/ilerleme/universe.html`, `graph.py`; three.js 0.160.0 (MIT) `apps/ilerleme/vendor/` altında, lisans dosyasıyla.
- **ADR-063 alıntı kapısı:** `release_excerpts`, plan adımları `archive_excerpts` / `remember_cited`, göç 0018, çıkış matrisinde adı yazılı sağlayıcı.
- **ADR-062 arşiv dizini:** `kernel/archive_index.py`, göç 0017, `mentis archive index|search|tier|index-status`; ilerleme ekranı (`apps/ilerleme`, `make ilerleme`).
- **ADR-061 kullanıcı kararları:** keşif sistemde, gönderim kimliği sistemde, arşiv iki kademe, the operating company yetkilisi kaydı.
- **ADR-060 ilk gerçek model:** `kernel/gateways/claude_cli.py`, `mentis model`.
- **Gerçek kurulum** yapıldı; SSD'ye gerçek yedek alındı.
- **Açık kararlar:** `O-50`, `O-51` eklendi; `O-16`, `O-36`, `O-46`, `O-49` güncellendi.

## Faz 2 — (A) kısmı — 11 Kasım 2026

Kullanıcı "devam et" dedi; Faz 2'nin dış hesap, para ve karar gerektirmeyen kısmı yazıldı. Ayrıntı: [Faz 2 raporu](docs/faz-2-rapor.md).

- **Belgeler:** `docs/faz-2-senaryolari.md` (81 senaryo), `docs/faz-2-uygulama-plani.md` (her adım için hedef denetimi), `docs/faz-2-rapor.md`; ADR-053–057.
- **Sözleşmeler:** `model_provider` ve `source` eklendi (şema, örnek, altı geçersiz fixture); `state_machines.yaml` → `model_call`. `tools/check_spec.py` Faz 2 senaryolarını da denetler.
- **Kod:** işçi sandbox'ı ve görev bulaşma sınıfı; içerik deposu; Model ve Fetch Gateway; Source Registry; Memory ve silme zinciri; araştırma sınırları; kaynak tahsisi; bildirimler; yetenek kabul hattı; VENTURES hattı ve dış iletişim kapısı; EVOLUTION ölçüm düzeneği; CORE dilimi. Dokuz yeni veritabanı göçü.
- **Açık kararlar:** `O-48` kapandı; `O-36`, `O-46`, `O-49` güncellendi.
- **Sınır:** gerçek model, gerçek kaynak ve gerçek gönderim yok; harcama CHF 0; hiçbir Faz 2 kapısı `reliable` değil.

## Faz 1 uygulaması — 11 Kasım 2026

Kullanıcı [uygulama planını](docs/faz-1-uygulama-plani.md) K1–K6 ile birlikte onayladı; 14 adım yazıldı. Ayrıntı: [Faz 1 raporu](docs/faz-1-rapor.md).

- **Kod:** `kernel/`, `apps/`, `workers/`, `infrastructure/`, `tests/`, `demo/`, `bin/mentis`, `Makefile`, `pyproject.toml`.
- **Sözleşme değişiklikleri (ADR-052):** şemalar `contracts/schemas/v<n>/` altına alındı; Action, Permission ve Tool Manifest sürüm 2 oldu (eski örnekler `contracts/examples/v1/`); `risk_rules.yaml` sürüm 2 (`approval_policy`, `null_threshold`, `evaluation_order`, `pending_limit`); altı yeni geçersiz fixture. `tools/check_spec.py` şema sürümlemeyi, fixture sürümünü ve onay politikasını denetler.
- **Senaryo:** G03-S6 eklendi (toplam 78).
- **ADR:** 045–052 (Faz 1 yığını, süreç modeli, yerel CI, kontrol düzlemi değişiklikleri, onay imzası, anahtar/yedek, ekran, sözleşme v2).
- **Açık kararlar:** `O-39`–`O-45` kapandı; `O-46`, `O-47` Faz 1 durumuyla güncellendi.
- **Belgeler:** `docs/faz-1-rapor.md`, `docs/faz-1-gosterim.md`; runbook'lar gerçek komutlarla dolduruldu; §5.4 ve §5.5 örnekleri sürüm 2'ye güncellendi.
- **Bağımsız inceleme:** bir doğrulanmış hata ve altı zayıflık düzeltildi; ikisi açık karar oldu (`O-48`, `O-49`).
- **Yapılmayan:** elle tatbikatlar (gerçek kimlik doğrulama, uyku, temiz hesap). Hiçbir kapı `reliable` raporlanmadı.

## v1.1 sonrası düzeltmeler — 11 Kasım 2026

Hiçbir [KARAR], değişmez veya ticari hedef sayısı değişmedi. Sözleşme dosyalarına (`contracts/`) dokunulmadı.

- `tools/check_spec.py`: yalnızca kök `.md` dosyalarını ve `docs/`'u tarar (kod ve bağımlılık klasörleri eklenince yanlış hata üretmesin); jsonschema yoksa uyarı değil hata verir.
- Yanlış açık karar atıfları: Faz 2 planında `O-16` → `O-23`, `O-20` → `O-21`; Faz 3 planında `O-22` → `O-04`.
- Faz 2 ön koşuluna `O-05` eklendi (eşikler `null` iken her ücretli model çağrısı onay ister).
- §8.8: Graphiti örnek sunucuları hakkındaki doğrulanmamış iddia, MENTIS'in kendi ilkesi olarak yeniden yazıldı.
- §19.1: SSD'nin 11.11.2026'da görülen gerçek üst dizinleri not edildi.
- Aşağıdaki "Bilinen sınırlar"da "JSON Schema dosyaları henüz yok" satırı düzeltildi.
- `docs/25`: Faz 1 öncesi incelemede bulunan sözleşme boşlukları `O-39`–`O-47` olarak eklendi.
- `docs/faz-1-senaryolari.md`: 5 senaryo eklendi (toplam 77): G04-S8, G04-S9, G34-S8, G34-S9, G43-S8; G34-S6 yalnızca ajan düzeyine daraltıldı.

## v1.1 — 10 Kasım 2026

v1.0'ın hiçbir [KARAR]'ı değiştirilmedi. Dört yeni kullanıcı kararı eklendi, iç tutarsızlıklar giderildi, mimari boşluklar için onay bekleyen tasarım önerileri yazıldı.

### Yeni kullanıcı kararları

| ADR | Karar |
|---|---|
| ADR-031 | CORE ve VENTURES ince dikey dilimlerle birlikte inşa edilir. |
| ADR-032 | Aylık CHF 0–300 her şey dahil toplam harcama üst sınırıdır. |
| ADR-033 | İlk sözleşme ve fatura tarafı the operating company'dir. |
| ADR-034 | Şartname bölünmüş belge seti olarak tutulur. |

### Kapatılan mimari boşluklar (öneri — onay bekliyor, `O-32`)

| v1.0'daki boşluk | v1.1 çözümü | Yer |
|---|---|---|
| Guardian/Pulse kaydının fiziksel yeri belirsizdi | Aşamalı topoloji: Mac-tek, sonra kontrol düğümü; `authority_location` | ADR-035, §19.7 |
| Mac kapalıyken onay kanalı ve arayüzsüz stop yoktu | Companion; CLI stop; anahtar iptali runbook'u | ADR-040, §17.8 |
| Ajan kendi riskini beyan edebiliyordu | Risk yalnızca Guardian'da; Tool Manifest; kural tablosu | ADR-036, §5.10 |
| Model ve web çıkışı Guardian dışındaydı | Action/Model/Fetch geçitleri; veri sınıfı × hedef matrisi | ADR-037, §3, §5.11 |
| Onayı verenin kullanıcı olduğu kanıtlanmıyordu | Yerel yeniden kimlik doğrulama, imzalı tek kullanımlık onay | ADR-038, §5.12 |
| Mac kaybında arşiv kurtarma tanımsızdı | Anahtar hiyerarşisi ve çevrimdışı kurtarma anahtarı | ADR-039, §5.13 |
| Kapılar ölçülemezdi | Dört kapı türü; her kapıya ölçülebilir ölçüt | ADR-044, §23 |
| Efor ve takvim yoktu; Gün 0 süresiz kayabiliyordu | Zaman kutusu, kapsam kısma sırası, Gün 0 gecikme sınırı | §24.5, `O-33`, `O-37` |
| Bütçenin kapsamı muğlaktı | Kök sınır; sabit giderlerin ay başı rezervasyonu | ADR-032, §5.7 |
| Fatura kesecek taraf belirsizdi | the operating company; temsilci onayı kuralı | ADR-033, ADR-043, §5.14 |
| Bütçe defterinin sahibi yoktu; Finance yalnızca VENTURES altındaydı | Rezervasyon Guardian'da, gerçekleşen Finance Ledger'da; ortak çekirdek | ADR-042, §3.3 |

### Düzeltilen tutarsızlıklar

- **Goal sözleşmesi:** Örnek, zorunlu alan listesiyle birebir uyumlu hâle getirildi (11 eksik alan eklendi, alan adları eşitlendi).
- **Event sözleşmesi:** `subject_entity`, `source_provenance`, `retention_policy` örneğe eklendi.
- **Task sözleşmesi:** `success` → `success_criteria` + `evidence_required`; `authorized_effects` → `requested_effects`; `authority_location` eklendi; `REWORK` durum listesine girdi.
- **Action sözleşmesi:** `risk` → `risk_hint` + `guardian_assessment`; `EXPIRED` ve `COMPENSATED` durumları eklendi.
- **Permission sözleşmesi:** `schema_version` eklendi.
- **İddia türleri:** `USER_INSTRUCTION` enum'a eklendi; §8.3'teki tanımsız `FACT` etiketi `OBSERVATION` oldu.
- **Bozuk YAML:** §14.5 fırsat örneği düzeltildi; §22'deki dengesiz backtick giderildi.
- **Tek kaynak:** Zorunlu alanlar `contracts/required_fields.yaml`'da; bölümlerdeki örnekler `contracts/examples/`'tan üretilir.
- **Yol haritası:** G36–G39 bir faza bağlandı. Yedek (G35) Faz 4'ten Faz 1'e, uyum (G38) ve iletişim izni (G24) dış iletişimden önceye alındı.
- **Değişmezler:** I-21–I-28 eklendi; her değişmezin kapısı var, değişmeze bağlı olmayan kapılar "kalite kapısı" olarak işaretli.
- **Yeni kapılar:** G41–G45 (risk türetme, çıkış, onay bağlama, anahtar kurtarma, temsilci yetkisi).
- **Etiket kapsamı:** Neyin dokunulmaz olduğu tek kuralla tanımlandı (§0).
- **Öncelik listesi:** §4.4'teki beşinci madde bir öncelik basamağı değildi; ayrı çalışma kuralı oldu.
- **Diyagram:** §3'te tüm dış yollar Guardian'dan geçiyor.
- **Repo yapısı:** `core/` → `kernel/`; `domains/core-workspace` → `domains/core`; Finance ortak çekirdeğe; `docs/contracts` kaldırıldı.
- **Kanonik sahip tablosu:** Bütçe, gider, onay, Tool Manifest, kaynak kaydı, model performansı ve olay kaydı eklendi.
- **ADR'ler:** ADR-031–044 tam biçimde `docs/adr/` altında; modüler monolit kararı kayda geçti (ADR-041).
- **Bağlantılar:** Bozuk 10 içindekiler bağlantısı dosya bağlantılarıyla değişti; LangGraph adresi güncellendi, JS bağlantısı çıkarıldı.
- **Depo notları:** §22'ye 10.11.2026 kontrol sonuçları eklendi.
- **Yazım:** "kanit", "kross-sell", "webhook çiftliği", açıklanmayan "9 oturum" ifadesi.

### Eklenen yardımcı dosyalar

- `BASLANGIC.md`: Claude Code'a verilecek ilk mesaj.
- `docs/faz-1-is-plani.md`: Faz 1'in 14 adımı, kapıları ve "bitti" tanımı.
- `docs/threat-model/README.md`: 22 tehdit → kontrol → değişmez → kapı.
- `docs/runbooks/README.md`: acil durdurma, geri yükleme ve Mac kaybı şablonları.
- Aşama notları: §5.8, §6.7 ve §19.5'teki bulut davranışının Faz 4'ten itibaren geçerli olduğu yazıldı; G13 ilk fazı model çağrılarının geldiği Faz 2 oldu.

### Makinece okunur sözleşmeler

- `contracts/schemas/`: on sözleşme için JSON Schema (başlangıç). Örnekler şemadan geçiyor.
- `contracts/fixtures/invalid/`: reddedilmesi gereken 19 örnek (ajanın kendi riskini yazması, süresiz izin, çok kullanımlık onay, kanıtsız tamamlanma vb.).
- `contracts/state_machines.yaml`: görev ve eylem için izinli geçişler. v1.0 yalnızca durum adlarını sayıyordu.
- `contracts/risk_rules.yaml`, `contracts/egress_matrix.yaml`: §5.10 ve §5.11 tablolarının veri hâli.
- Örneklerdeki yer tutucu zaman damgaları gerçek biçimli değerlerle değişti.

### Kaynak doğrulaması

- `docs/kaynak-dogrulama.md`: yaklaşık 40 dış kaynağın 10.11.2026'da açılıp okunma sonucu.
- İsviçre ve Birleşik Krallık ticari e-posta özetleri FDPIC ve ICO rehberlerinden doğrulandı.
- **Düzeltme:** v1.0, Graphiti README'sinde bir "üretim uyarısı" olduğunu söylüyordu; ana README'de bulunamadı, ifade düzeltildi.
- SIMAP için "API varsayılmaz" notuna, bir API dokümanı adresine işaret eden bulgu eklendi (sayfa okunamadı).

### Yeni planlama dosyaları

- `docs/faz-1-senaryolari.md`: 13 Faz 1 kapısı için 72 asgari test senaryosu.
- `docs/faz-2-is-plani.md`, `docs/faz-3-is-plani.md`: adımlar, ön koşullar, "bitti" tanımı.
- `docs/sozluk.md`: terimlerin sade karşılıkları.

### Değişmeyenler

Bölüm 11, 12, 13, 16, 18 ve 20'nin metni v1.0 ile aynıdır (yalnızca başlık düzeyi ve üst bilgi satırı değişti).

### Bilinen sınırlar

- Tasarım önerileri kodla veya testle doğrulanmadı.
- ADR-001–030'un ayrıntılı gerekçeleri yazılmadı.
- JSON Schema dosyaları başlangıç düzeyindedir (`contracts/schemas/`); derinleştirilmeleri Faz 1 işidir.
- Doğrulanamayan dış bilgiler `O-38`'de listelidir.

## v1.0 — 3 Kasım 2026

İlk bütünleşik şartname (tek dosya).
