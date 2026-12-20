-- Bir talep sinyalinden deterministik olarak çıkarılmış olgular (uzaktan mı, bütçe anılmış mı, ilan zamanı). Fırsat sözleşmesinin dışında tutulur.
CREATE TABLE signal_facts (
  opp_id TEXT PRIMARY KEY REFERENCES opportunities(opp_id),
  parser TEXT NOT NULL,
  facts_json TEXT NOT NULL,
  created_ms INTEGER NOT NULL
) STRICT;
