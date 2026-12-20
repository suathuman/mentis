-- 0003: Guardian kaydı — izinler, görev etkileri, araç manifestleri, kural tablosu, cihazlar, onaylar,
-- durdurma kayıtları, kontrol düzlemi değişiklikleri, sarılı anahtarlar, şifreli payload'lar.
CREATE TABLE permissions (
  permission_id TEXT NOT NULL,
  version INTEGER NOT NULL,
  schema_version INTEGER NOT NULL,
  record_json TEXT NOT NULL,
  granted_ms INTEGER NOT NULL,
  granted_by TEXT NOT NULL,           -- onay kimliği veya 'init'
  revoked_ms INTEGER,
  revoked_reason TEXT,
  PRIMARY KEY (permission_id, version)
) STRICT;

-- Guardian'ın kanonik görev etkileri: görev kaydındaki requested_effects değişse de bu değişmez.
CREATE TABLE task_grants (
  task_id TEXT PRIMARY KEY REFERENCES tasks(task_id),
  effects_json TEXT NOT NULL,
  granted_ms INTEGER NOT NULL
) STRICT;

CREATE TABLE tool_manifests (
  tool_id TEXT NOT NULL,
  version INTEGER NOT NULL,
  schema_version INTEGER NOT NULL,
  record_json TEXT NOT NULL,
  registered_ms INTEGER NOT NULL,
  registered_by TEXT NOT NULL,
  PRIMARY KEY (tool_id, version)
) STRICT;

CREATE TABLE seen_targets (
  tool_id TEXT NOT NULL,
  target_ref TEXT NOT NULL,
  first_action_id TEXT NOT NULL,
  first_seen_ms INTEGER NOT NULL,
  PRIMARY KEY (tool_id, target_ref)
) STRICT;

-- Kabul edilmiş risk kural tabloları. Dosya değişse de Guardian yalnızca active=1 olan içeriği kullanır.
CREATE TABLE rule_tables (
  hash TEXT PRIMARY KEY,
  version INTEGER NOT NULL,
  content TEXT NOT NULL,
  accepted_ms INTEGER NOT NULL,
  accepted_by TEXT NOT NULL,
  active INTEGER NOT NULL
) STRICT;
CREATE UNIQUE INDEX rule_tables_one_active ON rule_tables(active) WHERE active = 1;

CREATE TABLE devices (
  device_id TEXT PRIMARY KEY,
  kind TEXT NOT NULL,                 -- LOCAL_SECURE_ENCLAVE | LOCAL_SOFTWARE | REMOTE_PASSKEY
  public_key_pem TEXT NOT NULL,
  presence_bound INTEGER NOT NULL,    -- 1: her imza kullanıcı varlığı (biyometri/parola) ister
  enrolled_ms INTEGER NOT NULL,
  enrolled_by TEXT NOT NULL,
  revoked_ms INTEGER
) STRICT;

-- Tüketilmiş onaylar. approval_id birincil anahtar: aynı onay ikinci kez yazılamaz.
CREATE TABLE approvals (
  approval_id TEXT PRIMARY KEY,
  subject_id TEXT NOT NULL,
  record_json TEXT NOT NULL,
  consumed_ms INTEGER NOT NULL
) STRICT;

CREATE TABLE stops (
  stop_id INTEGER PRIMARY KEY AUTOINCREMENT,
  level TEXT NOT NULL CHECK (level IN ('GLOBAL','TASK','AGENT','PROJECT','TOOL')),
  target TEXT NOT NULL,
  reason TEXT NOT NULL,
  actor TEXT NOT NULL,
  created_ms INTEGER NOT NULL,
  lifted_ms INTEGER,
  lifted_by TEXT
) STRICT;
CREATE INDEX stops_active ON stops(level, target) WHERE lifted_ms IS NULL;

-- Kontrol düzlemi değişiklik istekleri (izin verme, kural tablosu kabulü, kök bütçe...). Hepsi R4 onayıyla uygulanır.
CREATE TABLE control_changes (
  change_id TEXT PRIMARY KEY,
  kind TEXT NOT NULL,
  payload_json TEXT NOT NULL,
  payload_hash TEXT NOT NULL,
  state TEXT NOT NULL CHECK (state IN ('PENDING','APPLIED','REJECTED','EXPIRED')),
  requested_by TEXT NOT NULL,
  created_ms INTEGER NOT NULL,
  decided_ms INTEGER,
  approval_id TEXT
) STRICT;

CREATE TABLE wrapped_keys (
  purpose TEXT NOT NULL,
  generation INTEGER NOT NULL,
  wrapped_by TEXT NOT NULL CHECK (wrapped_by IN ('ROOT','RECOVERY')),
  nonce BLOB NOT NULL,
  ciphertext BLOB NOT NULL,
  created_ms INTEGER NOT NULL,
  PRIMARY KEY (purpose, generation, wrapped_by)
) STRICT;

CREATE TABLE payloads (
  ref TEXT PRIMARY KEY,
  key_generation INTEGER NOT NULL,
  nonce BLOB NOT NULL,
  ciphertext BLOB NOT NULL,
  created_ms INTEGER NOT NULL
) STRICT;
