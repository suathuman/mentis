-- 0010: araştırma koşusu sınırları (G16), kaynak tahsisi (G39), bildirimler (G37).
CREATE TABLE research_runs (
  task_id TEXT PRIMARY KEY REFERENCES tasks(task_id),
  budget_rappen INTEGER NOT NULL,
  deadline_ms INTEGER NOT NULL,
  max_steps INTEGER NOT NULL,
  max_no_gain_rounds INTEGER NOT NULL,
  steps_used INTEGER NOT NULL DEFAULT 0,
  spent_rappen INTEGER NOT NULL DEFAULT 0,
  rounds INTEGER NOT NULL DEFAULT 0,
  no_gain_streak INTEGER NOT NULL DEFAULT 0,
  findings INTEGER NOT NULL DEFAULT 0,
  last_round_ms INTEGER NOT NULL,
  state TEXT NOT NULL CHECK (state IN ('RUNNING','STOPPED')),
  stop_reason TEXT,
  started_ms INTEGER NOT NULL
) STRICT;

-- Korunmuş alanlara ayrılan kapasite ve bütçe payı. Değişiklik kontrol düzlemi değişikliğidir.
CREATE TABLE allocations (
  domain TEXT PRIMARY KEY,
  reserved_slots INTEGER NOT NULL CHECK (reserved_slots >= 0),
  reserved_budget_rappen INTEGER NOT NULL CHECK (reserved_budget_rappen >= 0)
) STRICT;

CREATE TABLE deferrals (
  task_id TEXT PRIMARY KEY REFERENCES tasks(task_id),
  reason TEXT NOT NULL,
  first_ms INTEGER NOT NULL,
  last_ms INTEGER NOT NULL,
  times INTEGER NOT NULL
) STRICT;

CREATE TABLE notifications (
  notification_id TEXT PRIMARY KEY,
  dedupe_key TEXT NOT NULL UNIQUE,      -- aynı olay = tek bildirim
  severity TEXT NOT NULL CHECK (severity IN ('CRITICAL','INFO')),
  kind TEXT NOT NULL,
  subject TEXT NOT NULL,                -- yalnızca kimlik; içerik taşımaz
  summary TEXT NOT NULL,
  event_occurred_ms INTEGER NOT NULL,
  created_ms INTEGER NOT NULL,
  delay_ms INTEGER NOT NULL,
  read_ms INTEGER
) STRICT;

-- Kaydı hangi görevin yazdığı (araştırma turunda "yeni bulgu" sayımı görev başınadır).
ALTER TABLE memory_records ADD COLUMN task_id TEXT;
