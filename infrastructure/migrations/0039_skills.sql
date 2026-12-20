-- Beceri merdiveni (plan 13.11.2026 adım 8; ADR-113): yöntem (metin) → beceri taslağı (hipotez + prosedür + sınama planı) → sınanmış beceri.
CREATE TABLE skills (
  skill_id TEXT PRIMARY KEY,
  playbook_id TEXT NOT NULL UNIQUE,
  title TEXT NOT NULL,
  card_json TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('TASLAK','SINANDI','BECERI','EMEKLI')),
  task_id TEXT,
  created_ms INTEGER NOT NULL,
  updated_ms INTEGER NOT NULL
);
