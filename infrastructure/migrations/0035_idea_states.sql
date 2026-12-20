-- Fikir yaşam döngüsü (plan 13.11.2026 adım 3; ADR-108): mevcut fikir kaydının (hafıza kaydı) üstünde tür, niyet ve aşama. İkinci bir fikir deposu değildir.
CREATE TABLE idea_states (
  record_id TEXT PRIMARY KEY,
  kind TEXT NOT NULL,
  intent TEXT NOT NULL,
  stage TEXT NOT NULL,
  updated_ms INTEGER NOT NULL
);
CREATE TABLE idea_events (
  record_id TEXT NOT NULL,
  stage TEXT NOT NULL,
  actor TEXT NOT NULL,
  note TEXT NOT NULL,
  at_ms INTEGER NOT NULL
);
CREATE INDEX idea_events_record ON idea_events (record_id, at_ms);
