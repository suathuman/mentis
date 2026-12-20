-- Girişim portföyü (ADR-075): sistemin para kazanmayı denediği ya da önerdiği her iş modeli. Kayıt bir ÖNERİDİR; tahmin, yazılı
-- varsayımlardan hesaplanır ve gerçekleşen gelirle karışmaz (I-12).
CREATE TABLE ventures (
  venture_id TEXT PRIMARY KEY,
  version INTEGER NOT NULL,
  record_json TEXT NOT NULL,
  stage TEXT NOT NULL,
  origin TEXT NOT NULL CHECK (origin IN ('MODEL','USER','SYSTEM')),
  accepted_by_user INTEGER NOT NULL DEFAULT 0,
  created_ms INTEGER NOT NULL,
  updated_ms INTEGER NOT NULL
);
