-- ADR-139: model payının Gateway'de denetlenmesi. Uçuştaki çağrı tahmini giriş belirteciyle sayılır (rezervasyon); kayan pencere
-- çağrının gönderildiği andan ölçülür (bekletilip sonra gönderilen çağrı eksik sayılmaz). Yalıtılmış deneyler başlamadan önce
-- canlı defterde pay ayırır (RESERVED), bitince gerçek kullanımla aynı satır kapanır (FINAL). Kayıt silinmez; kapanış bir kez yapılır.
ALTER TABLE model_calls ADD COLUMN reserved_input_tokens INTEGER;
ALTER TABLE model_calls ADD COLUMN dispatched_ms INTEGER;
CREATE INDEX model_calls_window ON model_calls (COALESCE(dispatched_ms, created_ms));
CREATE TABLE experiment_usage (
  experiment_id TEXT PRIMARY KEY,
  family TEXT NOT NULL CHECK (family IN ('claude', 'openai')),
  state TEXT NOT NULL CHECK (state IN ('RESERVED', 'FINAL')),
  input_tokens INTEGER NOT NULL CHECK (input_tokens >= 0),
  output_tokens INTEGER NOT NULL CHECK (output_tokens >= 0),
  calls INTEGER NOT NULL CHECK (calls >= 0),
  window_start_ms INTEGER NOT NULL,
  window_end_ms INTEGER NOT NULL CHECK (window_end_ms >= window_start_ms),
  reserved_tokens INTEGER CHECK (reserved_tokens IS NULL OR reserved_tokens >= 0),
  summary_sha256 TEXT UNIQUE,
  reserve_ref TEXT,
  approval_ref TEXT,
  imported_ms INTEGER,
  CHECK (state = 'RESERVED' OR (summary_sha256 IS NOT NULL AND approval_ref IS NOT NULL AND imported_ms IS NOT NULL))
) STRICT;
CREATE INDEX experiment_usage_end ON experiment_usage (family, window_end_ms);
