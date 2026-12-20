-- Çakışma uyarısı (ADR-099; sistemin kendi önerisi): öğrenilmiş bir ilke ya da yöntem kullanıcının kısıtlarıyla çelişiyor mu?
-- Yargıyı karar modeli verir (olasılık); eşik ve sonuç koddadır. Her bilgi bir kez denetlenir.
CREATE TABLE knowledge_flags (
  ref_id TEXT PRIMARY KEY,
  flags_json TEXT NOT NULL,
  task_id TEXT NOT NULL,
  created_ms INTEGER NOT NULL
);
