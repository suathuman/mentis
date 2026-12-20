-- Fırsat değerlendirmesi (§14.6) ve ticari deney kaydı (§14.7).
CREATE TABLE opportunity_scores (
  opp_id TEXT NOT NULL REFERENCES opportunities(opp_id),
  scorer_version INTEGER NOT NULL,
  scored_ms INTEGER NOT NULL,
  assessment_json TEXT NOT NULL,          -- boyut başına: skor ya da "kanıt yok", gerekçe ve kanıt başvurusu
  PRIMARY KEY (opp_id, scorer_version)
) STRICT;

CREATE TABLE experiments (
  experiment_id TEXT PRIMARY KEY,
  record_json TEXT NOT NULL,              -- hipotez, segment, teklif, kanal, bütçe, süre, ölçüt, dur/devam ölçütü, zarar sınırı
  criteria_sha256 TEXT NOT NULL,          -- ölçütler başlamadan sabitlenir; başladıktan sonra değişemez
  status TEXT NOT NULL CHECK (status IN ('PLANNED','RUNNING','DONE','STOPPED','INSUFFICIENT_EVIDENCE')),
  result_json TEXT,
  created_ms INTEGER NOT NULL,
  started_ms INTEGER,
  closed_ms INTEGER
) STRICT;
