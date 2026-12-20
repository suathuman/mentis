-- EXCERPTABLE kaynağın içinde alıntıya açık alt klasörler (ADR-063). Boş liste: kaynağın tamamı. Kademe LOCAL_ONLY ise anlamı yoktur.
ALTER TABLE archive_sources ADD COLUMN excerpt_prefixes_json TEXT NOT NULL DEFAULT '[]';
