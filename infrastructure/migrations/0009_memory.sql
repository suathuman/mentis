-- 0009: asgari Memory (G09–G12) ve ölçüm kayıtları (EŞİK kapıları için).
CREATE TABLE memory_records (
  record_id TEXT PRIMARY KEY,
  domain TEXT NOT NULL,
  project_id TEXT,                      -- NULL: alan geneli
  data_class TEXT NOT NULL,
  claim_type TEXT NOT NULL,
  kind TEXT NOT NULL CHECK (kind IN ('DECISION','FACT','NOTE','PREFERENCE','SUMMARY')),
  subject_key TEXT NOT NULL,            -- iddianın konusu (aynı konu = karşılaştırılabilir iddialar)
  text_item_id TEXT NOT NULL REFERENCES content_items(item_id),
  text_sha256 TEXT NOT NULL,
  source_item_id TEXT NOT NULL REFERENCES content_items(item_id),   -- ham arşiv işaretçisi: kaynaksız iddia olamaz
  source_sha256 TEXT NOT NULL,
  independence_group TEXT NOT NULL,
  valid_from_ms INTEGER NOT NULL,       -- gerçek dünyada geçerlilik
  valid_to_ms INTEGER,
  recorded_ms INTEGER NOT NULL,         -- MENTIS'in öğrendiği an
  supersedes TEXT,
  superseded_by TEXT,
  derived_from TEXT,                    -- türetilmiş kayıt (özet) hangi kayıttan
  contradicts_json TEXT NOT NULL DEFAULT '[]',
  created_by TEXT NOT NULL
) STRICT;
CREATE INDEX memory_subject ON memory_records(domain, subject_key);
CREATE VIRTUAL TABLE memory_fts USING fts5(record_id UNINDEXED, body, tokenize='unicode61 remove_diacritics 2');

-- Silinmiş içeriğin özetleri: aynı ham kaynak yeniden içe aktarılamaz (G12-S4).
CREATE TABLE banned_hashes (
  sha256 TEXT PRIMARY KEY,
  reason TEXT NOT NULL,
  banned_ms INTEGER NOT NULL
) STRICT;

-- Ölçüm kayıtları. EŞİK kapılarında eşik ölçümden SONRA kullanıcı tarafından kaydedilir (ADR-044, O-35).
CREATE TABLE measurements (
  measurement_id TEXT PRIMARY KEY,
  gate TEXT NOT NULL,
  metric TEXT NOT NULL,
  value REAL NOT NULL,
  sample_size INTEGER NOT NULL,
  dataset_sha256 TEXT NOT NULL,
  detail_json TEXT NOT NULL,
  measured_ms INTEGER NOT NULL
) STRICT;
