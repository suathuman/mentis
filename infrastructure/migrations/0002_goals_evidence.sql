-- 0002: hedef kayıtları ve kanıt kayıtları (COMPLETED yalnızca kayıtlı kanıtla).
CREATE TABLE goals (
  goal_id TEXT PRIMARY KEY,
  schema_version INTEGER NOT NULL,
  record_json TEXT NOT NULL,
  created_ms INTEGER NOT NULL
) STRICT;
CREATE TABLE evidence (
  evidence_id TEXT PRIMARY KEY,
  schema_version INTEGER NOT NULL,
  task_id TEXT NOT NULL REFERENCES tasks(task_id),
  kind TEXT NOT NULL,
  record_json TEXT NOT NULL,
  created_ms INTEGER NOT NULL
) STRICT;
CREATE INDEX evidence_task ON evidence(task_id, kind);
