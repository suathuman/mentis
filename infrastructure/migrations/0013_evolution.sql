-- 0013: EVOLUTION temel ölçümü (G19): korunan test setleri ve değerlendirme koşuları.
CREATE TABLE eval_sets (
  set_id TEXT PRIMARY KEY,
  sha256 TEXT NOT NULL,                 -- setin içerik özeti: değişen set koşulmaz
  stored_path TEXT NOT NULL,            -- MENTIS ev dizininde; işçi sandbox'ı okuyamaz
  metric_id TEXT NOT NULL,
  metric_sha256 TEXT NOT NULL,          -- ölçütün kod özeti: koşudan sonra değişirse koşu geçersizdir
  min_samples INTEGER NOT NULL,         -- önceden kayıtlı karar kuralı
  margin REAL NOT NULL,
  registered_by TEXT NOT NULL,
  registered_ms INTEGER NOT NULL
) STRICT;

CREATE TABLE eval_runs (
  run_id TEXT PRIMARY KEY,
  set_id TEXT NOT NULL REFERENCES eval_sets(set_id),
  method TEXT NOT NULL,
  set_sha256 TEXT NOT NULL,
  metric_sha256 TEXT NOT NULL,
  sample_size INTEGER NOT NULL,
  score REAL NOT NULL,
  cost_rappen INTEGER NOT NULL,
  evaluator TEXT NOT NULL,
  detail_json TEXT NOT NULL,
  ran_ms INTEGER NOT NULL
) STRICT;
