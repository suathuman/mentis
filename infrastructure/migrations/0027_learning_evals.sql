-- Öğrenme ölçümü (ADR-081): aynı soru ilkeli ve ilkesiz araştırılır; rapor biçim ölçütleri kodla hesaplanır. Karar kuralı sette yazılıdır.
CREATE TABLE learning_evals (
  eval_id TEXT PRIMARY KEY,
  set_id TEXT NOT NULL,
  rule_json TEXT NOT NULL,
  pairs_json TEXT NOT NULL,
  verdict TEXT NOT NULL,
  summary TEXT NOT NULL,
  created_ms INTEGER NOT NULL
);
