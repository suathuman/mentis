-- Girişim tekilleştirme ve ret nedeni sınıfı (ADR-121). Kayıt silinmez: mükerrer kayıt kanonik kayda bağlanır; her durdurma sınıflı nedenle yazılır.
CREATE TABLE venture_links (
  alias_id TEXT PRIMARY KEY,
  canonical_id TEXT NOT NULL,
  reason TEXT NOT NULL,
  created_ms INTEGER NOT NULL
);
CREATE TABLE venture_rejections (
  rejection_id TEXT PRIMARY KEY,
  venture_id TEXT NOT NULL,
  version INTEGER NOT NULL,
  reason_class TEXT NOT NULL,
  note TEXT NOT NULL,
  actor TEXT NOT NULL,
  created_ms INTEGER NOT NULL
);
CREATE INDEX venture_rejections_v ON venture_rejections (venture_id);
