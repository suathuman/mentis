-- 0008: Source Registry ve Fetch Gateway defteri.
CREATE TABLE sources (
  source_id TEXT PRIMARY KEY,
  schema_version INTEGER NOT NULL,
  record_json TEXT NOT NULL,
  status TEXT NOT NULL,                 -- yetkili durum (karantina/iptal onay istemeden yapılabilir: yetki daraltır)
  status_reason TEXT,
  registered_ms INTEGER NOT NULL,
  registered_by TEXT NOT NULL
) STRICT;

CREATE TABLE fetch_log (
  fetch_id TEXT PRIMARY KEY,
  task_id TEXT NOT NULL REFERENCES tasks(task_id),
  agent_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  logical_key TEXT NOT NULL,
  source_id TEXT NOT NULL,
  host TEXT,
  path TEXT,
  query_sha256 TEXT,                    -- sorgu metni kaydedilmez; özeti kaydedilir
  query_class TEXT,
  state TEXT NOT NULL CHECK (state IN ('DENIED','DONE','FAILED')),
  http_status INTEGER,
  bytes INTEGER,
  duration_ms INTEGER,
  item_id TEXT,
  cost_rappen INTEGER NOT NULL DEFAULT 0,
  reason TEXT,
  created_ms INTEGER NOT NULL,
  UNIQUE (task_id, logical_key)
) STRICT;
CREATE INDEX fetch_source_time ON fetch_log(source_id, created_ms);
