-- Kullanım mekanizması (ADR-096). Yöntem kitaplığı: çalışma notlarındaki adım adım yöntemler (ilkeden zengin: nasıl yapılır).
-- Kullanım izi: hangi ilke/yöntem hangi işin çıktısında kimliğiyle anıldı.
CREATE TABLE playbooks (
  playbook_id TEXT PRIMARY KEY,
  collection TEXT NOT NULL,
  title TEXT NOT NULL,
  url TEXT NOT NULL,
  idea TEXT NOT NULL,
  method TEXT NOT NULL,
  examples TEXT NOT NULL,
  basis TEXT NOT NULL,
  use_note TEXT NOT NULL,
  source_task_id TEXT NOT NULL,
  norm TEXT NOT NULL UNIQUE,
  created_ms INTEGER NOT NULL
);
CREATE TABLE knowledge_use (
  ref_id TEXT NOT NULL,
  task_id TEXT NOT NULL,
  created_ms INTEGER NOT NULL,
  PRIMARY KEY (ref_id, task_id)
);
