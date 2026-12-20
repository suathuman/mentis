-- Odak döngüsü ve karar kaydı (plan 13.11.2026 adım 4–5; ADR-109).
CREATE TABLE focus_log (
  focus_id TEXT PRIMARY KEY,
  phase TEXT NOT NULL,
  top_json TEXT NOT NULL,
  drop_text TEXT NOT NULL,
  reason TEXT NOT NULL,
  metric TEXT NOT NULL,
  prior_outcome TEXT NOT NULL,
  task_id TEXT,
  created_ms INTEGER NOT NULL
);
CREATE TABLE decisions (
  decision_id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  options_json TEXT NOT NULL,
  chosen TEXT NOT NULL,
  reason TEXT NOT NULL,
  assumptions_json TEXT NOT NULL,
  expected TEXT NOT NULL,
  review_at_ms INTEGER NOT NULL,
  outcome TEXT,
  lesson TEXT,
  actor TEXT NOT NULL,
  created_ms INTEGER NOT NULL,
  closed_ms INTEGER
);
