-- Teslimat kanıtı (I-27): bir işin, önceden sabitlenmiş kabul testlerinden yalıtılmış ortamda geçtiğinin kaydı.
CREATE TABLE delivery_proofs (
  proof_id TEXT PRIMARY KEY,
  task_id TEXT NOT NULL,
  skill_areas_json TEXT NOT NULL,
  spec_sha256 TEXT NOT NULL,
  tests_sha256 TEXT NOT NULL,
  code_sha256 TEXT NOT NULL,
  code_item_id TEXT NOT NULL,
  attempt INTEGER NOT NULL,
  passed INTEGER NOT NULL,
  isolation_verified INTEGER NOT NULL,
  summary TEXT NOT NULL,
  created_ms INTEGER NOT NULL
) STRICT;
CREATE INDEX delivery_proofs_task ON delivery_proofs(task_id);
