-- 0012: VENTURES ince dilimi (G23, G24, G25, G38): kuruluşlar, sinyaller, fırsatlar, iletişim izni,
-- ülke/kanal politikası, fizibilite, teklif taslağı. Onay cihazının kimliği (kullanıcı / tüzel kişi temsilcisi).
CREATE TABLE organizations (
  org_id TEXT PRIMARY KEY,
  registry_country TEXT,
  registry_id TEXT,                     -- resmî sicil kimliği; isim benzerliği eşleştirme değildir
  legal_name TEXT NOT NULL,
  domain TEXT,
  created_ms INTEGER NOT NULL
) STRICT;
CREATE UNIQUE INDEX organizations_registry ON organizations(registry_country, registry_id) WHERE registry_id IS NOT NULL;

CREATE TABLE signals (
  signal_id TEXT PRIMARY KEY,
  source_id TEXT NOT NULL,
  external_id TEXT NOT NULL,
  opp_id TEXT NOT NULL,
  item_id TEXT NOT NULL,                -- ham kanıt (içerik deposu)
  seen_ms INTEGER NOT NULL,
  UNIQUE (source_id, external_id)
) STRICT;

CREATE TABLE opportunities (
  opp_id TEXT PRIMARY KEY,
  schema_version INTEGER NOT NULL,
  record_json TEXT NOT NULL,
  org_id TEXT REFERENCES organizations(org_id),
  dedupe_key TEXT NOT NULL UNIQUE,
  closes_at_ms INTEGER,
  country TEXT,
  application_channel TEXT,
  created_ms INTEGER NOT NULL,
  updated_ms INTEGER NOT NULL
) STRICT;

CREATE TABLE contact_permissions (
  perm_id TEXT PRIMARY KEY,
  contact_ref TEXT NOT NULL,
  channel TEXT NOT NULL,
  purpose TEXT NOT NULL,
  basis TEXT NOT NULL CHECK (basis IN ('OPT_IN','EXISTING_RELATIONSHIP','PUBLIC_TENDER_CHANNEL','INBOUND_REQUEST')),
  evidence_item_id TEXT NOT NULL,       -- izin kanıtı: kanıtsız izin kaydı olamaz
  recorded_by TEXT NOT NULL,
  granted_ms INTEGER NOT NULL,
  withdrawn_ms INTEGER
) STRICT;
CREATE INDEX contact_permissions_lookup ON contact_permissions(contact_ref, channel, purpose);

-- Ülke/kanal politikası: yalnızca kullanıcı onayıyla ve kaynağıyla yazılır (ajan çıkarımıyla değil).
CREATE TABLE compliance_policies (
  policy_id TEXT PRIMARY KEY,
  country TEXT NOT NULL,
  channel TEXT NOT NULL,
  allowed INTEGER NOT NULL,
  rule_summary TEXT NOT NULL,
  source_ref TEXT NOT NULL,
  verified_ms INTEGER NOT NULL,
  review_at_ms INTEGER NOT NULL,
  approved_by TEXT NOT NULL,
  UNIQUE (country, channel)
) STRICT;

CREATE TABLE proposals (
  proposal_id TEXT PRIMARY KEY,
  opp_id TEXT NOT NULL REFERENCES opportunities(opp_id),
  text_item_id TEXT NOT NULL,
  sha256 TEXT NOT NULL,
  capability_refs_json TEXT NOT NULL,
  state TEXT NOT NULL CHECK (state IN ('OFFER_DRAFT','TECHNICAL_FEASIBILITY','APPROVED_TO_SEND','DISCARDED')),
  updated_ms INTEGER NOT NULL
) STRICT;

CREATE TABLE feasibility (
  feas_id TEXT PRIMARY KEY,
  proposal_id TEXT NOT NULL REFERENCES proposals(proposal_id),
  proposal_sha256 TEXT NOT NULL,        -- teklif içeriği değişirse bu kayıt geçersizdir
  verdict TEXT NOT NULL CHECK (verdict IN ('FEASIBLE','INFEASIBLE','UNCERTAIN')),
  reasons_json TEXT NOT NULL,
  created_ms INTEGER NOT NULL
) STRICT;

ALTER TABLE devices ADD COLUMN identity TEXT NOT NULL DEFAULT 'USER';
