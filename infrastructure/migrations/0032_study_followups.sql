-- Rapor sonrası uygulama adımı (ADR-101): her büyük çalışma raporundan sonra sistem kendi doğrulama/derinleştirme sorularını ve gelişim önerilerini yazar.
CREATE TABLE study_followups (
  collection TEXT PRIMARY KEY,
  task_id TEXT NOT NULL,
  created_ms INTEGER NOT NULL
);
