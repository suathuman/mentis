-- Tekrar tespiti (plan 13.11.2026 adım 7, ikinci parça; ADR-115): aynı kuralı söyleyen ilkeler tek kayıt sayılır. Tekrar, yeni ve bağımsız kanıt değildir.
CREATE TABLE principle_links (
  principle_id TEXT PRIMARY KEY,
  same_as TEXT,
  probability REAL,
  task_id TEXT,
  created_ms INTEGER NOT NULL
);
CREATE INDEX principle_links_same ON principle_links (same_as);
