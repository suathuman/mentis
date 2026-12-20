-- Öğrenme soruları (ADR-079): müfredatın sistemin kendi eklediği kısmı. Çekirdek sorular depodaki dosyadadır; sistem öz
-- değerlendirmede eksik gördüğü konuyu buraya ekler. Soru herkese açık bilgidir; ekleme haftalık sayıyla sınırlıdır.
CREATE TABLE learning_items (
  item_id TEXT PRIMARY KEY,
  track TEXT NOT NULL,
  question TEXT NOT NULL,
  why TEXT NOT NULL,
  origin TEXT NOT NULL CHECK (origin IN ('SYSTEM','USER')),
  norm TEXT NOT NULL UNIQUE,
  created_ms INTEGER NOT NULL
);
