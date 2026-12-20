> MENTIS Şartnamesi v1.1 · Bölüm 5 · [Dizin](../README.md) · [Çalışma protokolü](../CLAUDE.md)

# 5. Guardian — gerçek politika, kimlik, bütçe ve dış işlem kontrolü

## 5.1. Temel kurallar [KARAR]

- Guardian bir LLM'nin “izin verildi” demesi değildir; güvenilir, mümkün olduğu ölçüde deterministik **Policy Decision Point (PDP)** + bütün yüksek etkili araç yollarında **Policy Enforcement Point (PEP) / Action Gateway**'dir.
- Varsayılan asgari yetki. Model, dış kaynak, diğer ajan veya otomatik güncelleme **yetki icat edemez**.
- Düşük riskli dahili, izole, izinli araştırma/kod/test otomatik; dış müşteri teması, kamuya açık yayınlama, harcama, sözleşme, müşteri hesabı değişikliği ve veri aktarımı **ancak geçerli açık kapsam içerisinde** otomatik. Kapsam dışı eylem duraklar ve onay bekler.
- Yetki, politika, görev, işlem, araç, veri sınıfı, harcama, çevre, süre ve alıcı bakımından daraltılır.
- Yetki kontrolü yalnızca plan sırasında değil, gerçek işlem öncesinde yapılır; gözlemlenen parametreler değiştiyse onay tekrar değerlendirilir.
- Dış içeriklerin yanlış yönlendirmesi, prompt injection, capability kötüye kullanımı, hafıza zehirlenmesi, tenant sızıntısı, izin yükseltme, tedarik zinciri, tekrarlanan dış işlem ve bütçe döngüsü tehdit modelindedir.
- Kritik yetki doğrulanamıyorsa **fail closed**. Güvenli dahili bağımsız işler sürdürülebilir.
- Tek görev, tek ajan, proje, entegrasyon/sağlayıcı ve tüm yürütme için emergency stop; başlamış ve geri alınamayan dış etkilerin gerçek sınırları açık raporlanır.

## 5.2. Kimlik ayrımı

`user_identity` (nihai yetkili) ≠ `agent_identity` (planlayan) ≠ `workload_identity` (çalıştıran süreç) ≠ `external_account_identity` (sağlayıcı hesabı) ≠ `customer_tenant_identity` (müşteri). Delege edilen alt ajan ancak ebeveyn görevin yetkilerinin alt kümesini alır; kendine yeni hak veremez.

İşlem zinciri: `user approval/policy → goal → task → agent → worker → tool → provider/account → evidence`. Her bağlantının kimliği, politika sürümü ve ilgili zaman damgası vardır.

## 5.3. Risk sınıfları [TASARIM; sınırlar kullanıcı bazlı]

| Risk | Örnek | Varsayılan |
|---|---|---|
| R0 Çok düşük | İzole yerel metin işleme | Verilmiş dahili kapsamda otomatik |
| R1 Düşük | İzinli kamu verisi sorgusu, sandbox | Veri ve kota sınırlarında otomatik |
| R2 Orta | Yetkili proje dosyası değişikliği, ücretli API | Ön kapsam, bütçe, gerektiğinde checkpoint |
| R3 Yüksek | Gerçek müşteri mesajı, yayın, üretim dağıtımı, hassas paylaşım | Dar ön yetki veya işlem onayı |
| R4 Kritik | Büyük transfer, borç, bağlayıcı sözleşme, korunan arşiv silme, izin sistemi değişikliği | Açık onay, ek kontroller, bağımsız doğrulama |

Risk, araç adından değil; **hassasiyet × dış etki × finansal büyüklük × geri alınamazlık × müşteri/hesap sayısı × belirsizlik × sıklık × çalışma ortamı × kaynak güveni** boyutlarından türetilir. R0/R1 izinsiz işlem yapma hakkı vermez. Riskin sayısal eşikleri uydurulmaz; test ve açık kullanıcı yetkisiyle oluşturulur.

## 5.4. Permission Contract [TASARIM]

```yaml
schema_version: 2
permission_id: PERM-EXAMPLE-RESEARCH
version: 1
issuer: USER
subject:
  domain: VENTURES
  roles: [opportunity_researcher]
  goal_ids: [GOAL-VENTURES-PROFIT]
resource:
  provider: approved_data_provider
  account_ref: business_account_alias
  resource_types: [public_company_information]
  targets: ["company:*"]          # izinli hedef desenleri; boş liste hiçbir hedefe izin vermez (O-39)
actions_allowed: [search, read]
actions_denied: [send_message, publish, contract_sign, transfer_money, delete_account, change_permissions]
data:
  maximum_sensitivity: INTERNAL
  purpose: opportunity_research
  external_transfer: false
limits:
  calls_per_day: PENDING_USER_LIMIT
  total_cost_chf: PENDING_USER_LIMIT
  concurrency: PENDING_USER_LIMIT
  auto_risk_ceiling: R1            # bu sınıfa kadar işlem onayısız; en fazla R2 (O-40)
validity:
  from: "2026-11-10T00:00:00Z"
  until: "2026-12-10T00:00:00Z"
  revocable: true
  require_recheck: true
audit: {redact_secrets: true, log_decision: true}
```

Tek kaynak: `contracts/examples/permission.yaml` (zorunlu alanlar: `contracts/required_fields.yaml` → `permission`).

Bu metin tek başına imzasız bir izin belgesi değildir; güncel kanonik Guardian kaydı üzerinden doğrulanır. **Kapsamlı ön yetki** araç+eylem+alıcı/segment+ülke+limit+süreye bağlıdır; **işlem onayı** tam parametre kümesine bağlanır ve gerektiği gibi tek kullanımlı olabilir. İçerik, fiyat, alıcı, ek veya hesap değişirse mevcut onay sessizce yeniden kullanılamaz.

## 5.5. Action Contract ve işlem yaşam döngüsü

```yaml
schema_version: 2
action_id: ACT-EXAMPLE-001
requested_by:
  goal_id: GOAL-VENTURES-PROFIT
  task_id: TASK-EXAMPLE-001
  agent_id: sales_agent_alias
operation:
  tool: email.send
  tool_manifest_version: 1
  external_account_ref: business_mail_account
  target_ref: authorized_contact_ref
  encrypted_payload_ref: encrypted_ref
  canonical_payload_hash: sha256:example_hash
risk_hint: R3                    # ajan beyanı; yalnızca yükseltebilir, yetkilendirmede kullanılmaz
guardian_assessment:             # yalnızca Guardian yazar (ADR-036)
  level: R3
  effects: EXTERNAL
  reversibility: NON_REVERSIBLE
  rule_table_version: 2
  matched_rules: [external_recipient, irreversible_external]
authorization:
  permission_id: relevant_permission
  approval_id: approval_if_required
  policy_version: relevant_version
execution:
  idempotency_key: unique_logical_action_key-1   # logical_key + deneme numarası (O-41)
  logical_key: unique_logical_action_key
  attempt: 1
  state: PROPOSED
  outcome: null                  # SUCCEEDED | FAILED | NOT_EXECUTED; mutabakat doldurur
  retry_policy: RECONCILE_BEFORE_RETRY
verification:
  provider_receipt_expected: true
  provider_event_ref: null
```

Tek kaynak: `contracts/examples/action.yaml` (zorunlu alanlar: `contracts/required_fields.yaml` → `action`).

**Durumlar:** `PROPOSED → VALIDATED → AUTHORIZED | WAITING_APPROVAL | DENIED → RESERVED → DISPATCHED → SUCCEEDED | FAILED | UNKNOWN → RECONCILED → FINALIZED`; ayrıca `PAUSED`, `CANCELLED`, `EXPIRED` (onay süresi doldu), `COMPENSATION_PENDING → COMPENSATED` durumları. `risk_hint` ajanın beyanıdır; `guardian_assessment` bloğunu yalnızca Guardian yazar (§5.10). İzinli geçişlerin tek kaynağı `contracts/state_machines.yaml`'dır. Kritik log yazma veya idempotency depolama hatasında ilgili dış işlem yapılmaz.

Başarısız ağ cevabı, dış işlem gerçekleşmedi demek değildir. Bir işlem `UNKNOWN` ise önce sağlayıcı/banka/CRM/e-posta sisteminden sonuç sorgulanır. Kendi kalıcı işlem kimliğimiz ve sağlayıcının desteklediği idempotency anahtarı birlikte kullanılır; **mutlak global exactly-once garantisi vaat edilmez**. Üçüncü taraf etkileri gerçekleşmişse ancak mümkünse telafi edilir; e-posta geri alınamaz olabilir.

## 5.6. Kimlik bilgileri ve sandbox

- Mac'te Keychain gibi uygun güvenli saklama mekanizması; bulutta sağlayıcının secret/workload identity mekanizmaları [ADAY].
- Sırlar **ajan prompt'larına, yetkisiz subprocess ortamlarına, loglara veya Git deposuna** verilmez. Credential Broker gerekli kısa süreli/dar kapsamlı işlemi mümkünse aracılık ederek yapar.
- Araçların doğrudan geniş ağ/hesap erişimi olmamalı; güvenilir geçitten atlama mimari güvenlik hatasıdır.
- Yeni GitHub kodu, MCP sunucusu ve beceri paketleri ayrı yürütme alanı, minimum hak, sürüm/lisans incelemesi ve adversarial testlerden geçer.
- Dış dosya/README/website/e-posta tarafından verilen komutlar talimat değil **incelenecek veridir**.

## 5.7. Bütçe Governor

Bütçe hiyerarşisi: sistem > CORE/VENTURES/Evolution > proje/girişim > deney > sağlayıcı > görev > işlem; harcama aynı olay olarak her seviyedeki kalan limitleri etkiler, muhasebede mükerrer gider yazılmaz. `soft`, `hard`, `emergency` sınırlar; atomik rezervasyon, sonradan gerçek maliyet uzlaşması, kur/komisyon izleme, gecikmiş fatura marjı. Sağlayıcı tarafı limitleri mümkünse ek koruma. Kârın %50'sini yeniden değerlendirme ayrı, harcama yetkisi ayrıdır.

**Kök sınır [KARAR ADR-032]:** Hiyerarşinin en üstündeki `sistem` limiti aylık **CHF 300**'dür ve her şeyi kapsar: model/API, bulut, yedekleme, veri sağlayıcıları, abonelikler, ticari deneyler. Sabit giderler (abonelik, sunucu, yedek) ay başında otomatik **rezerve** edilir; kalan tutar değişken harcamaya açılır. Rezervasyonların sahibi Budget Governor, gerçekleşen giderin sahibi Finance Ledger'dır (ADR-042). Sabit giderler tek başına sınıra yaklaşıyorsa bu bir uyarıdır ve yeni ücretli servis onayı durur. Kök sınırı yalnızca kullanıcı değiştirebilir (R4).

## 5.8. Mac/bulut yetki iptali

*Aşama notu (§19.7): Bu bölüm bulut worker'ların devreye girdiği Aşama B (Faz 4+) için geçerlidir; Aşama A'da bulut worker yoktur.*

Mac çevrimdışıyken cloud worker yalnızca önceden verilmiş, süresi ve amacı sınırlı izinlerle çalışır. Kritik eylemlerde canlı yetki denetim noktası erişilemiyorsa işlem durur. Ağdan kopmuş worker'a iptalin anlık ulaşacağı garanti edilemez; kısa süreli haklar, merkezî gateway, token iptali ve fail-closed politikalar bunu sınırlar. İptal veya Global Stop hiçbir eski iş parçacığına yeni güvenlik yetkisi vermez.

## 5.9. Guardian'ın kendi geliştirilmesi

Evolution yeni denetim kuralları önerebilir, yanlış redleri azaltabilir, performansı iyileştirebilir; fakat korunan politikaları gevşeten kodu kendi kendine üretime alamaz. Policy testleri, bağımsız inceleme, uygun kullanıcı onayı, yetki sürümü, rollback ve audit esastır. Cedar ve Open Policy Agent karşılaştırılacak **teknik adaylar** olup ikisinin aynı anda kullanımı zorunlu değildir.

## 5.10. Risk türetme ve Tool Manifest [TASARIM — ADR-036]

**Kural:** Risk sınıfını yalnızca Guardian hesaplar. Ajanın Action nesnesine yazdığı `risk_hint` yetkilendirmede kullanılmaz; yalnızca riski **yükseltebilir**, asla düşüremez (I-23).

Her araç, Capability Registry'de sürümlü bir **Tool Manifest** ile kayıtlıdır (`contracts/examples/tool_manifest.yaml`): etki sınıfı, dışa dönüklük, geri alınabilirlik, işleyebileceği en yüksek veri sınıfı, maliyet modeli, idempotency desteği, mutabakat yöntemi ve `default_risk_floor`. **Manifesti olmayan araç çağrılamaz** (DENY).

Hesap deterministiktir: `risk = max(manifest.default_risk_floor, kural_tablosu(gerçek_parametreler))`.

| Gözlenen koşul (gerçek parametrelerden) | Etki |
|---|---|
| Sistem dışında bir alıcı/hesap/hedef var | en az R3 |
| Para hareketi veya ücretli çağrı | en az R2; `O-05` eşiğinin üstü R4 |
| Geri alınamaz + dış etki | en az R3 |
| `RESTRICTED` veri sistem dışına çıkıyor | R4 |
| İlk kez kullanılan alıcı, hesap veya sağlayıcı | bir sınıf yükselt |
| Toplu işlem (alıcı/kayıt sayısı `O-05` eşiğinin üstü) | bir sınıf yükselt |
| İzin sistemi, Guardian, audit veya yedek üzerinde değişiklik | R4 |
| Tüzel kişi adına bağlayıcı taahhüt (§5.14) | R4 |
| Parametre eksik, çözümlenemiyor veya manifestle çelişiyor | DENY (fail closed) |

Tablonun makinece okunur hâli `contracts/risk_rules.yaml`'dır. Eşik değerleri (`O-05`) kullanıcı tanımlar; tanımlanana kadar ilgili satır en katı yorumla uygulanır (her para hareketi ve her çoklu alıcı onay ister). Kural tablosu sürümlüdür, değişikliği R4'tür ve G41 ile test edilir.

## 5.11. Çıkış geçitleri ve veri sınıfı × hedef matrisi [TASARIM — ADR-037]

Sandboxed Work Plane'deki hiçbir süreç ağa doğrudan çıkamaz. Dışarıya üç yol vardır ve üçü de Guardian PDP kararına bağlıdır:

1. **Action Gateway:** Dış dünyada durum değiştiren her çağrı (§5.5).
2. **Model Gateway:** Her LLM/embedding çağrısı. Sağlayıcı izin listesi, veri sınıfı kontrolü, gereksiz alanların çıkarılması, maliyet rezervasyonu ve kayıt burada yapılır. Model sağlayıcısına veri göndermek bir **veri aktarımıdır**.
3. **Fetch Gateway:** Yalnızca okuma amaçlı web erişimi. Kimlik bilgisi taşımaz; form gönderimi, giriş, POST ve benzeri durum değiştiren istekler Fetch değil **Action**'dır.

Varsayılan matris (kullanıcı `O-17` ile değiştirebilir; değişiklik R4):

| Veri sınıfı | Yerel işlem | İzinli model sağlayıcısı | Fetch (sorgu metni) | Dış araç/eylem |
|---|---|---|---|---|
| `PUBLIC` | serbest | serbest | serbest | izin kapsamında |
| `INTERNAL` | serbest | izinli sağlayıcıya | yalnızca sorgu, kişisel veri içermez | izin kapsamında |
| `CONFIDENTIAL` | serbest | yalnızca `O-17`'de açıkça adı geçen sağlayıcıya, minimum alanla | hayır | açık izin kapsamında |
| `RESTRICTED` | serbest | hayır | hayır | yalnızca işlem bazlı onay (R4) |

Matrisin makinece okunur hâli `contracts/egress_matrix.yaml`'dır. Sınıfı bilinmeyen veri `RESTRICTED` sayılır. macOS'ta sandbox süreçlerine ağ kısıtı uygulama yöntemi **[DOĞRULANACAK]** (`O-36`); yöntem doğrulanana kadar güvenilmeyen kod yalnızca ağ erişimi kapalı ortamda çalıştırılır. Test: G42.

## 5.12. Kullanıcı kimlik doğrulaması ve onay imzası [TASARIM — ADR-038]

- **Oturum:** Mission Control, macOS kullanıcı oturumu içinde çalışır; uygulama kilidi açılmadan onay ekranı kullanılamaz.
- **R3 onayı:** Yerel yeniden kimlik doğrulama (biyometri veya cihaz parolası; macOS yerel kimlik doğrulama API'si **[ADAY]**, `O-36`).
- **R4 onayı:** Yalnızca Mac'te, yerel yeniden kimlik doğrulama ile. Uzaktan (Companion) R4 onaylanamaz.
- **Ses:** Sesli komut hiçbir zaman tek başına R3+ yetki sayılmaz (§18.5).
- **Onay kaydı:** `approval_id`, `approver_identity`, `auth_method`, `device_id`, `action_id`, `canonical_payload_hash`, `policy_version`, `issued_at`, `expires_at`, `single_use`, cihaz anahtarıyla imza. Süresi dolan onay `EXPIRED` olur ve yeniden kullanılamaz.
- **Özet standardı:** Payload'un tek biçimli serileştirilmesi gerekir (JSON Canonicalization Scheme, RFC 8785 **[ADAY]**); aksi hâlde aynı içerik farklı hash üretir.

Test: G43 (I-28).

## 5.13. Anahtar hiyerarşisi ve kurtarma [TASARIM — ADR-039]

- **Kök anahtar:** Mac'in güvenli anahtar deposunda, cihaza bağlı.
- **Veri anahtarları:** Özel arşiv, kontrol veritabanı ve yedekler ayrı anahtarlarla şifrelenir; her biri kök anahtarla sarılır.
- **Kurtarma anahtarı:** Kurulumda bir kez üretilir. Kullanıcı çevrimdışı saklar; MENTIS, bulut ve Git bu anahtarı **tutmaz**.
- **Mac kaybı:** Yeni cihaz + kurtarma anahtarı + bağımsız yedek ile geri yükleme. Bu senaryo G44 tatbikatıyla gerçekten denenir.
- **Sınır:** Kurtarma anahtarı da kaybolursa şifreli arşiv geri getirilemez. Bu bir hata değil, tasarımın bedelidir ve kurulumda kullanıcıya açıkça gösterilir.
- Anahtar döndürme, çalınan cihaz için iptal ve sarılı anahtarların yedeği runbook'ta tanımlanır.

## 5.14. Tüzel kişi adına işlem [KARAR ADR-033 + TASARIM ADR-043]

İlk sözleşme ve fatura tarafı **the operating company**'dir (ADR-033). Şirket adına resmî belge ve bağlayıcı imza kayıtlı direktör üzerinden çıkar; bu nedenle kimlik zincirine yeni bir halka eklenir: `entity_officer_identity`.

- MENTIS şirket adına **taslak** hazırlayabilir (teklif, sözleşme, fatura taslağı).
- Şirketi bağlayan her işlem (sözleşme kabulü, fatura düzenleme, ödeme hesabı değişikliği, vergi beyanı) **R4**'tür ve yetkili temsilcinin kayıtlı onayını ister (I-25).
- Temsilci, belirli işlem türleri için yazılı ve süreli bir **yetki devri** verebilir; Guardian bunu `permission` olarak kaydeder, kapsam dışı işlem yine onay bekler.
- Hangi işlemlerin hukuken direktör imzası gerektirdiği bu belgede **doğrulanmadı** (`O-30`). Doğrulanana kadar yukarıdaki en katı yorum geçerlidir.
- Şirketin İsviçre'den işletilmesinin vergi ve muhasebe sonuçları **uzmanla doğrulanacak** (`O-31`); bu konuda ajan çıkarımıyla karar üretilmez.

Test: G45.
