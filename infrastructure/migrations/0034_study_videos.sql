-- Kaynak sicili ve ön eleme (plan 13.11.2026, adım 1–2): her video ayrı kayıt — içeriğine ne düzeyde erişildi, karar modeli ne dedi, işlendi mi.
CREATE TABLE study_videos (
  collection TEXT NOT NULL,
  video_id TEXT NOT NULL,
  title TEXT NOT NULL,
  url TEXT NOT NULL,
  published TEXT NOT NULL,
  duration_s INTEGER,
  access TEXT NOT NULL CHECK (access IN ('TAM_DOKUM','YOK')),
  chars INTEGER NOT NULL,
  text_item_id TEXT,
  triage_json TEXT,
  status TEXT NOT NULL CHECK (status IN ('BEKLIYOR','PAKETLENDI','ALTYAZI_YOK')),
  created_ms INTEGER NOT NULL,
  PRIMARY KEY (collection, video_id)
);
