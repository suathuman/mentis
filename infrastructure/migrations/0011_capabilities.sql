-- 0011: yetenek kabul hattı (G14). Aday → izole değerlendirme → doğrulama (lisans) → kullanıcı onayıyla etkinleştirme.
CREATE TABLE capabilities (
  capability_id TEXT NOT NULL,
  version INTEGER NOT NULL,
  schema_version INTEGER NOT NULL,
  record_json TEXT NOT NULL,
  state TEXT NOT NULL CHECK (state IN ('CANDIDATE','TESTED','VERIFIED','ACTIVE','QUARANTINED','REJECTED','RETIRED')),
  artifact_path TEXT NOT NULL,
  artifact_sha256 TEXT NOT NULL,         -- kabul edilen sürümün içerik özeti: dosya değişirse yüklenmez
  license_ref TEXT,
  evaluation_json TEXT,
  admitted_by TEXT,
  updated_ms INTEGER NOT NULL,
  PRIMARY KEY (capability_id, version)
) STRICT;
