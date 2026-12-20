-- 0007: içerik deposu (ham kanıt arşivi), model sağlayıcıları, model çağrı defteri.
-- İçerik şifreli durur; her öğe veri sınıfı, kapsam (alan + proje) ve köken taşır. Kapsamsız öğe olamaz.
CREATE TABLE content_items (
  item_id TEXT PRIMARY KEY,
  data_class TEXT NOT NULL CHECK (data_class IN ('PUBLIC','INTERNAL','CONFIDENTIAL','RESTRICTED')),
  domain TEXT NOT NULL,
  project_id TEXT,                      -- NULL: alan geneli; müşteri/projeye özgü içerik proje taşır
  origin TEXT NOT NULL CHECK (origin IN ('USER','FETCH','MODEL','TOOL','DERIVED')),
  trusted INTEGER NOT NULL,             -- 0: güvenilmeyen veri (dış içerik, model çıktısı); talimat sayılmaz
  sha256 TEXT NOT NULL,
  source_ref TEXT NOT NULL,
  key_generation INTEGER NOT NULL,
  nonce BLOB NOT NULL,
  ciphertext BLOB NOT NULL,
  created_ms INTEGER NOT NULL
) STRICT;
CREATE INDEX content_sha ON content_items(sha256);

CREATE TABLE model_providers (
  provider_id TEXT PRIMARY KEY,
  schema_version INTEGER NOT NULL,
  record_json TEXT NOT NULL,
  registered_ms INTEGER NOT NULL,
  registered_by TEXT NOT NULL
) STRICT;

CREATE TABLE model_calls (
  call_id TEXT PRIMARY KEY,
  task_id TEXT NOT NULL REFERENCES tasks(task_id),
  agent_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  logical_key TEXT NOT NULL,
  provider_id TEXT,
  model TEXT,
  purpose TEXT NOT NULL,
  data_class TEXT NOT NULL,
  request_sha256 TEXT NOT NULL,
  request_json TEXT NOT NULL,           -- yalnızca başvurular ve seçenekler; içerik değil
  input_items_json TEXT NOT NULL,
  est_cost_rappen INTEGER NOT NULL DEFAULT 0,
  actual_cost_rappen INTEGER,
  input_tokens INTEGER,
  output_tokens INTEGER,
  state TEXT NOT NULL,
  state_version INTEGER NOT NULL,
  risk TEXT,
  permission_id TEXT,
  permission_version INTEGER,
  reservation_id TEXT,
  approval_need_json TEXT,
  approval_id TEXT,
  output_item_id TEXT,
  redactions INTEGER NOT NULL DEFAULT 0,
  last_reason TEXT,
  created_ms INTEGER NOT NULL,
  updated_ms INTEGER NOT NULL,
  UNIQUE (task_id, logical_key)
) STRICT;
CREATE INDEX model_calls_state ON model_calls(state);
