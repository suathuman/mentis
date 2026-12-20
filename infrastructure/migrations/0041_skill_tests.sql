-- Beceri sınaması (ADR-118): taslağın masa başı sınaması — uygulayıcı model prosedürü bir örnek vaka üzerinde uygular, başka bir model ölçüte göre değerlendirir.
CREATE TABLE skill_tests (
  test_id TEXT PRIMARY KEY,
  skill_id TEXT NOT NULL,
  task_id TEXT NOT NULL,
  passed INTEGER,
  probability REAL,
  quality REAL,
  note TEXT NOT NULL,
  created_ms INTEGER NOT NULL
);
CREATE INDEX skill_tests_skill ON skill_tests (skill_id);
