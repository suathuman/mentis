-- 0016: kişisel dijital arşiv (§8.2, O-16). Ham dosyalar şifreli blob olarak arşiv kökünde durur; burada yalnızca dizin var.
CREATE TABLE archive_sources (
  source_id TEXT PRIMARY KEY,
  kind TEXT NOT NULL CHECK (kind IN ('LOCAL_DIR')),
  root TEXT NOT NULL,
  purpose TEXT NOT NULL,                -- kullanım amacı
  retention TEXT NOT NULL,              -- saklama politikası
  data_class TEXT NOT NULL,             -- varsayılan RESTRICTED: hiçbir model sağlayıcısına gitmez
  domain TEXT NOT NULL,
  exclude_json TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('ACTIVE','REVOKED')),
  registered_by TEXT NOT NULL,
  registered_ms INTEGER NOT NULL
) STRICT;

CREATE TABLE archive_files (
  file_id INTEGER PRIMARY KEY AUTOINCREMENT,
  source_id TEXT NOT NULL REFERENCES archive_sources(source_id),
  rel_path TEXT NOT NULL,
  size INTEGER NOT NULL,
  mtime_ms INTEGER NOT NULL,
  sha256 TEXT,                          -- NULL: içerik alınmadı (skip_reason dolu)
  skip_reason TEXT,
  ext TEXT NOT NULL,
  run_id TEXT NOT NULL,
  seen_ms INTEGER NOT NULL,
  UNIQUE (source_id, rel_path)
) STRICT;
CREATE INDEX archive_files_sha ON archive_files(sha256);

CREATE TABLE archive_blobs (
  sha256 TEXT PRIMARY KEY,
  size INTEGER NOT NULL,
  key_generation INTEGER NOT NULL,
  stored_ms INTEGER NOT NULL
) STRICT;

CREATE TABLE archive_runs (
  run_id TEXT PRIMARY KEY,
  source_id TEXT NOT NULL,
  started_ms INTEGER NOT NULL,
  finished_ms INTEGER,
  stats_json TEXT NOT NULL
) STRICT;
