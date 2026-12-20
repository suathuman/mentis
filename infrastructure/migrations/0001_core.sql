-- 0001: çekirdek — meta, denetim kaydı, görevler, olay outbox/inbox.
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL) STRICT;

-- Yalnızca eklenen, zincirleme özetli denetim kaydı. Gizli veri yazılmaz (yalnızca kimlik ve özet).
CREATE TABLE audit_log (
  seq INTEGER PRIMARY KEY AUTOINCREMENT,
  at TEXT NOT NULL,
  actor TEXT NOT NULL,
  kind TEXT NOT NULL,
  subject TEXT NOT NULL,
  decision TEXT NOT NULL,
  policy_version TEXT,
  reason TEXT NOT NULL,
  detail_json TEXT NOT NULL,
  prev_hash TEXT NOT NULL,
  hash TEXT NOT NULL
) STRICT;
CREATE TRIGGER audit_no_update BEFORE UPDATE ON audit_log BEGIN SELECT RAISE(ABORT, 'audit_log yalnızca eklenir'); END;
CREATE TRIGGER audit_no_delete BEFORE DELETE ON audit_log BEGIN SELECT RAISE(ABORT, 'audit_log yalnızca eklenir'); END;

-- Görevler. state ve state_version sütunları yetkilidir; record_json sözleşmenin geri kalanını taşır.
CREATE TABLE tasks (
  task_id TEXT PRIMARY KEY,
  schema_version INTEGER NOT NULL,
  record_json TEXT NOT NULL,
  state TEXT NOT NULL,
  state_version INTEGER NOT NULL,
  parent_task_id TEXT REFERENCES tasks(task_id),
  goal_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  agent_id TEXT NOT NULL,
  lease_owner TEXT,
  lease_expires_ms INTEGER,
  fencing_token INTEGER NOT NULL DEFAULT 0,
  checkpoint_seq INTEGER NOT NULL DEFAULT 0,
  checkpoint_json TEXT,
  created_ms INTEGER NOT NULL,
  updated_ms INTEGER NOT NULL
) STRICT;
CREATE INDEX tasks_state ON tasks(state);

-- Olay outbox'ı: durum değişikliğiyle aynı işlemde yazılır; dağıtıcı published_ms'i doldurur.
CREATE TABLE events (
  seq INTEGER PRIMARY KEY AUTOINCREMENT,
  event_id TEXT NOT NULL UNIQUE,
  schema_version INTEGER NOT NULL,
  type TEXT NOT NULL,
  record_json TEXT NOT NULL,
  published_ms INTEGER
) STRICT;
CREATE INDEX events_unpublished ON events(seq) WHERE published_ms IS NULL;

-- Inbox: tüketici, etkisini ve bu kaydı tek işlemde yazar; tekrar gelen olay etkisizdir.
CREATE TABLE inbox (
  consumer TEXT NOT NULL,
  event_id TEXT NOT NULL,
  processed_ms INTEGER NOT NULL,
  PRIMARY KEY (consumer, event_id)
) STRICT;

-- Örnek tüketicinin etkisi: görev başına olay sayacı ve son olay (ekranın "son teyit" bilgisi buradan).
CREATE TABLE task_activity (
  task_id TEXT PRIMARY KEY,
  event_count INTEGER NOT NULL,
  last_event_type TEXT NOT NULL,
  last_event_at TEXT NOT NULL
) STRICT;
