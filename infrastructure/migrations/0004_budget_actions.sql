-- 0004: bütçe (rezervasyon Guardian'da), gerçekleşen gider (Finance Ledger), eylem defteri (Action Ledger).
CREATE TABLE budget_nodes (
  path TEXT PRIMARY KEY,              -- 'system', 'system/domain:CORE', 'system/domain:CORE/project:X', ...
  limit_rappen INTEGER,               -- NULL: kendi sınırı yok, üst düğümlerin sınırı geçerli
  updated_ms INTEGER NOT NULL
) STRICT;

CREATE TABLE fixed_costs (
  name TEXT PRIMARY KEY,
  amount_rappen INTEGER NOT NULL CHECK (amount_rappen >= 0)
) STRICT;

CREATE TABLE reservations (
  reservation_id TEXT PRIMARY KEY,
  path TEXT NOT NULL,
  period TEXT NOT NULL,               -- Europe/Zurich takvim ayı, 'YYYY-MM'
  kind TEXT NOT NULL CHECK (kind IN ('VARIABLE','FIXED')),
  amount_rappen INTEGER NOT NULL CHECK (amount_rappen >= 0),
  spent_rappen INTEGER NOT NULL DEFAULT 0 CHECK (spent_rappen >= 0),
  state TEXT NOT NULL CHECK (state IN ('HELD','SETTLED','RELEASED','EXPIRED')),
  pinned INTEGER NOT NULL DEFAULT 0,  -- 1: gönderim başladı; süre dolsa da kendiliğinden geri dönmez
  expires_ms INTEGER NOT NULL,
  action_id TEXT,
  created_ms INTEGER NOT NULL,
  CHECK (spent_rappen <= amount_rappen)
) STRICT;
CREATE INDEX reservations_period ON reservations(period, state);
CREATE UNIQUE INDEX reservations_fixed_once ON reservations(period, path) WHERE kind = 'FIXED';

-- Gerçekleşen gider. Sahibi Finance Ledger'dır (ADR-042); yalnızca eklenir.
CREATE TABLE ledger_entries (
  entry_id TEXT PRIMARY KEY,
  at TEXT NOT NULL,
  period TEXT NOT NULL,
  path TEXT NOT NULL,
  amount_rappen INTEGER NOT NULL,
  reservation_id TEXT NOT NULL UNIQUE REFERENCES reservations(reservation_id),
  action_id TEXT,
  description TEXT NOT NULL
) STRICT;
CREATE TRIGGER ledger_no_update BEFORE UPDATE ON ledger_entries BEGIN SELECT RAISE(ABORT, 'ledger yalnızca eklenir'); END;
CREATE TRIGGER ledger_no_delete BEFORE DELETE ON ledger_entries BEGIN SELECT RAISE(ABORT, 'ledger yalnızca eklenir'); END;

-- Eylem defteri. state/state_version/outcome sütunları yetkilidir.
CREATE TABLE actions (
  action_id TEXT PRIMARY KEY,
  schema_version INTEGER NOT NULL,
  record_json TEXT NOT NULL,
  state TEXT NOT NULL,
  state_version INTEGER NOT NULL,
  outcome TEXT,
  task_id TEXT NOT NULL REFERENCES tasks(task_id),
  agent_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  tool TEXT NOT NULL,
  target_ref TEXT,
  logical_key TEXT NOT NULL,
  attempt INTEGER NOT NULL,
  idempotency_key TEXT NOT NULL UNIQUE,
  risk TEXT,
  permission_id TEXT,
  permission_version INTEGER,
  cost_rappen INTEGER NOT NULL DEFAULT 0,
  reservation_id TEXT,
  approval_need_json TEXT,            -- WAITING_APPROVAL iken: istenen yöntemler, bağlama özeti, gerekçe
  retry_of TEXT,                      -- sonucu "yapılmadı" çıkan önceki denemenin kimliği
  authorized_ms INTEGER,
  dispatched_ms INTEGER,
  result_json TEXT,
  last_reason TEXT,
  created_ms INTEGER NOT NULL,
  updated_ms INTEGER NOT NULL,
  UNIQUE (logical_key, attempt)
) STRICT;
CREATE INDEX actions_state ON actions(state);
CREATE INDEX actions_task ON actions(task_id);

-- Proje kökleri: fs.write_project_file yalnızca kayıtlı kökün içine yazar. Kayıt kontrol düzlemi değişikliğidir.
CREATE TABLE projects (
  project_id TEXT PRIMARY KEY,
  root_path TEXT NOT NULL,
  registered_ms INTEGER NOT NULL,
  registered_by TEXT NOT NULL
) STRICT;
