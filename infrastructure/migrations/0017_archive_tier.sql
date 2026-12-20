-- Arşiv kaynağının çıkış kademesi (ADR-061, ADR-062). Varsayılan LOCAL_ONLY: açıkça yükseltilmeyen kaynak hiçbir sağlayıcıya gitmez.
ALTER TABLE archive_sources ADD COLUMN egress_tier TEXT NOT NULL DEFAULT 'LOCAL_ONLY' CHECK (egress_tier IN ('LOCAL_ONLY','EXCERPTABLE'));
