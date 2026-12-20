-- Fırsat eleme (ADR-095): karar modelinin her ilan için verdiği etiket ve olasılıklar. Karar kodda kalır; bu tablo yalnız yargıyı saklar.
CREATE TABLE opportunity_screens (
  opp_id TEXT PRIMARY KEY,
  label TEXT NOT NULL,
  confidence REAL,
  solo REAL,
  budget REAL,
  task_id TEXT NOT NULL,
  created_ms INTEGER NOT NULL
);
