-- Fırsat kartı (plan 13.11.2026 adım 6; ADR-110): girişim başına 18 ölçüt, her biri değer + kanıt düzeyi + dayanak. En son kart tutulur.
CREATE TABLE venture_cards (
  venture_id TEXT PRIMARY KEY,
  card_json TEXT NOT NULL,
  task_id TEXT,
  created_ms INTEGER NOT NULL
);
