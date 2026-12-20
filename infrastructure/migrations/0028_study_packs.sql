-- Çalışma hattı (ADR-093): kullanıcının verdiği bir kaynağın (ör. bir kanalın bütün video altyazıları) tamamı okunur.
-- Düzey 0: altyazı paketi → not; düzey 1: not grupları → ara sentez; düzey 2: büyük sentez raporu.
CREATE TABLE study_packs (
  pack_id TEXT PRIMARY KEY,
  collection TEXT NOT NULL,
  level INTEGER NOT NULL CHECK (level IN (0,1,2)),
  title TEXT NOT NULL,
  sources_json TEXT NOT NULL,
  input_items_json TEXT NOT NULL,
  task_id TEXT NOT NULL UNIQUE,
  created_ms INTEGER NOT NULL
);
CREATE INDEX study_packs_collection ON study_packs (collection, level);
