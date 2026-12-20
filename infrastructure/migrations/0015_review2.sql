-- 0015: ikinci bağımsız incelemenin (11.11.2026) düzeltmeleri.
-- Türetilmiş içerik, türediği kaynağın kökenini taşır: model/dış içerik iki adımda "gözlem"e dönüşemez.
ALTER TABLE content_items ADD COLUMN root_origin TEXT;
UPDATE content_items SET root_origin = origin WHERE root_origin IS NULL;
-- Kabul edilen yeteneğin sağladığı araç kimliği onayla sabitlenir.
ALTER TABLE capabilities ADD COLUMN tool_id TEXT;
-- Fetch hız sınırı için uçuştaki istekler (yarış: satır ağ çağrısından ÖNCE yazılır).
CREATE TABLE fetch_reservations (
  fetch_id TEXT PRIMARY KEY,
  source_id TEXT NOT NULL,
  created_ms INTEGER NOT NULL
) STRICT;
