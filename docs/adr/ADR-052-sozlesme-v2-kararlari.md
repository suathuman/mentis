> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-052: Sözleşme sürüm 2 — izin–araç bağı, onay kuralı, idempotency alanları, şema sürümleme

**Durum:** KARAR (Faz 1) — onaylı uygulama planı §4 (K6)

## Karar
| Açık karar | Kapanış |
|---|---|
| `O-42` | Şemalar `contracts/schemas/v<n>/` altındadır; kayıt `schema_version` ile saklanır; eski sürüm okunurken yükseltici zinciri uygulanır; bilinmeyen sürüm açık hatadır. Eski sürüm örnekleri `contracts/examples/v<n>/` altındadır. |
| `O-39` | Tool Manifest v2: `provider`, `permission_action`. Permission v2: `resource.targets` (hedef desenleri; boş liste hiçbir hedefe izin vermez). Bir eylem ancak görevin Guardian'daki etki kaydı, izin ve manifest aynı `permission_action` üzerinde buluşursa yetkilenir. Ajan takma adı izin `roles` listesinde aranır. |
| `O-40` | `risk_rules.yaml` v2: `approval_policy`. R0–R2, iznin `limits.auto_risk_ceiling` değerine (en çok R2) kadar işlem onayısız; üstü onay ister. R3 her zaman onay ve kullanıcı varlığı ister. R4 yalnızca yerel yeniden kimlik doğrulamayla onaylanır. Hesap sırası: manifest tabanı, ajan ipucu, en yüksek `at_least`, sonra `raise_by` toplamı; üst sınır R4. Eşik `null` iken: para hareketi en az R3 ve onay zorunlu; birden fazla alıcı toplu sayılır ve onay zorunlu. |
| `O-43` | `PENDING_…` limit taşıyan izin o çağrıyı yetkilendirmez (`pending_limit: DENY`). |
| `O-45` | Her kural kimliğinin kodda bir yüklemi vardır; eşleşme birebir değilse kural tablosu yüklenmez. |
| `O-41` | Action v2: `execution.logical_key`, `attempt`, `outcome`. `idempotency_key` = mantıksal anahtar + deneme. Aynı anahtar ve aynı içerik ilk sonucu döndürür; aynı anahtar farklı içerik reddedilir. Mutabakat "yok" derse aynı mantıksal anahtarla yeni kayıt açılır ve baştan yetkilendirilir; geri alınamaz ve sağlayıcı anahtarı olmayan araçta bu yeni kayıt her durumda taze onay ister (G03-S6). En çok üç deneme. |
| `O-44` | Bkz. ADR-050. |

## §5.3'ten bilinçli sıkılaştırma
§5.3, R3 için "dar ön yetki veya işlem onayı" der. Faz 1'de R3 her zaman işlem onayı ister; dar ön yetkiyle otomatik R3, Faz 3'te gerçek dış iletişim başlamadan önce yeniden ele alınmalıdır.

## Sonuçlar
- Kural tablosu Guardian'da **kabul edilmiş içerik** olarak tutulur; dosya değişirse yeni tablo R4 onayıyla kabul edilene kadar eskisi geçerlidir ve eski politika sürümüyle verilmiş onaylar geçersizleşir.
- Onay bağlı olduğu eyleme özgüdür: çökme sonrası "yapılmadı" çıkan bir dosya yazması yeniden denenirken kullanıcıdan yeniden onay istenir.

## Kapanma kanıtı
`tools/check_spec.py`; `tests/test_G01_contracts.py`, `test_G04_guardian.py`, `test_G41_risk.py`, `test_G03_idempotency.py`, `test_G36_old_data.py`.
