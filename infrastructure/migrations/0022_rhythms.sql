-- Ritimler (ADR-074): sistemin kendiliğinden, zamanı gelince başlattığı işler. Her ritim kullanıcının imzalı kaydıdır;
-- bir hedefe bağlıdır ve koşu başına maliyet tavanı taşır. Koşu kaydı (ritim, dönem) çiftinde tektir: aynı dönem iki kez başlamaz.
CREATE TABLE rhythms (
  rhythm_id TEXT PRIMARY KEY,
  version INTEGER NOT NULL,
  record_json TEXT NOT NULL,
  enabled INTEGER NOT NULL DEFAULT 1,
  registered_ms INTEGER NOT NULL,
  registered_by TEXT NOT NULL
);
CREATE TABLE rhythm_runs (
  rhythm_id TEXT NOT NULL,
  period_key TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('CREATED','DONE','SKIPPED','FAILED')),
  task_ids_json TEXT NOT NULL DEFAULT '[]',
  summary TEXT NOT NULL DEFAULT '',
  created_ms INTEGER NOT NULL,
  PRIMARY KEY (rhythm_id, period_key)
);
