-- Öğrenilmiş ilkeler (ADR-080): öğrenme raporlarının "uygulanabilir ilkeler" bölümünden damıtılır. Web'den türediği için güvenilmeyen
-- veridir; görevlere talimat olarak değil kanıt olarak verilir. Kaynak göstermeyen ilke ZAYIF işaretlenir.
CREATE TABLE principles (
  principle_id TEXT PRIMARY KEY,
  track TEXT NOT NULL,
  rule TEXT NOT NULL,
  basis TEXT NOT NULL,
  limit_text TEXT NOT NULL,
  urls_json TEXT NOT NULL,
  strength TEXT NOT NULL CHECK (strength IN ('KAYNAKLI','ZAYIF')),
  source_task_id TEXT NOT NULL,
  norm TEXT NOT NULL UNIQUE,
  created_ms INTEGER NOT NULL
);
