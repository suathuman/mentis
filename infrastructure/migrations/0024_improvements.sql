-- Öz değerlendirme (ADR-076): sistemin kendi gelişimi için ürettiği öneriler. Öneri iş başlatmaz; kullanıcı kabul ya da reddeder.
CREATE TABLE improvements (
  improvement_id TEXT PRIMARY KEY,
  record_json TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('ONERI','KABUL','YAPILDI','REDDEDILDI')),
  source_task_id TEXT,
  created_ms INTEGER NOT NULL,
  updated_ms INTEGER NOT NULL
);
