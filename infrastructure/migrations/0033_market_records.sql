-- Pazar radarı (ADR-097): kaynak-bağımsız pazar kaydı — ne satılıyor, kaça, kaç kişi alıyor, ne kadar beğeniliyor.
-- Sayılar platformun kendi beyanıdır. Her kayıt en son görüldüğü hâliyle tutulur; ilk görülme anı ayrıca saklanır.
CREATE TABLE market_records (
  record_id TEXT PRIMARY KEY,
  source_id TEXT NOT NULL,
  query TEXT NOT NULL,
  title TEXT NOT NULL,
  url TEXT NOT NULL,
  pricing TEXT NOT NULL,
  buyers INTEGER,
  buyers_30d INTEGER,
  rating REAL,
  reviews INTEGER,
  categories_json TEXT NOT NULL,
  first_seen_ms INTEGER NOT NULL,
  seen_ms INTEGER NOT NULL
);
CREATE INDEX market_records_query ON market_records (source_id, query);
