-- Şema sürümü 2'de (Faz 1 adım 5) yazılmış gerçek veri: RUNNING görev, checkpoint, olaylar.
-- G36-S1 ve G36-S4 bu dosyadan kurulan veritabanını güncel koda göç ettirir. ELLE DEĞİŞTİRME.
BEGIN TRANSACTION;
CREATE TABLE audit_log (
  seq INTEGER PRIMARY KEY AUTOINCREMENT,
  at TEXT NOT NULL,
  actor TEXT NOT NULL,
  kind TEXT NOT NULL,
  subject TEXT NOT NULL,
  decision TEXT NOT NULL,
  policy_version TEXT,
  reason TEXT NOT NULL,
  detail_json TEXT NOT NULL,
  prev_hash TEXT NOT NULL,
  hash TEXT NOT NULL
) STRICT;
INSERT INTO "audit_log" VALUES(1,'2025-11-01T12:26:40.000Z','user','task.create','TASK-OLD-V2','RECORDED',NULL,'görev oluşturuldu','{"agent_id": "sample_agent"}','sha256:0000000000000000000000000000000000000000000000000000000000000000','sha256:7ad4c2b2d01e5fa067faa53563f08fa348c71a15563e21371302cc22ebc9fcf8');
INSERT INTO "audit_log" VALUES(2,'2025-11-01T12:26:40.000Z','o','task.transition','TASK-OLD-V2','ALLOW',NULL,'izinli geçiş','{"from": "CREATED", "to": "PLANNED", "v": 2}','sha256:7ad4c2b2d01e5fa067faa53563f08fa348c71a15563e21371302cc22ebc9fcf8','sha256:a41dade86258953d727b769505784199e3e42e60a346bf66bc4f3debdbd919cc');
INSERT INTO "audit_log" VALUES(3,'2025-11-01T12:26:40.000Z','o','task.transition','TASK-OLD-V2','ALLOW',NULL,'izinli geçiş','{"from": "PLANNED", "to": "READY", "v": 3}','sha256:a41dade86258953d727b769505784199e3e42e60a346bf66bc4f3debdbd919cc','sha256:4b2045b06cfc81e01534919a379be082f159764ffc020231a4ed82ced6ed2fe4');
INSERT INTO "audit_log" VALUES(4,'2025-11-01T12:26:40.000Z','worker:old-worker','task.transition','TASK-OLD-V2','ALLOW',NULL,'izinli geçiş','{"from": "READY", "to": "RUNNING", "v": 4}','sha256:4b2045b06cfc81e01534919a379be082f159764ffc020231a4ed82ced6ed2fe4','sha256:76fe2f1cf760ec5f7628f0e06f471e422b04311dc562b089fc2bf708afadaf13');
CREATE TABLE events (
  seq INTEGER PRIMARY KEY AUTOINCREMENT,
  event_id TEXT NOT NULL UNIQUE,
  schema_version INTEGER NOT NULL,
  type TEXT NOT NULL,
  record_json TEXT NOT NULL,
  published_ms INTEGER
) STRICT;
INSERT INTO "events" VALUES(1,'EVT-77A0EC84D8E9482398123E3400EAFA71',1,'task.created','{"schema_version": 1, "event_id": "EVT-77A0EC84D8E9482398123E3400EAFA71", "type": "task.created", "occurred_at": "2025-11-01T12:26:40.000Z", "recorded_at": "2025-11-01T12:26:40.000Z", "producer": "pulse", "subject_entity": {"type": "task", "id": "TASK-OLD-V2"}, "aggregate_version": 1, "correlation_id": "TASK-OLD-V2", "causation_id": null, "refs": {"domain": "CORE", "project_id": "PRJ-DEMO", "goal_id": "GOAL-CORE-DEMO", "task_id": "TASK-OLD-V2", "action_id": null}, "classification": "INTERNAL", "payload_ref": null, "source_provenance": {"source": "pulse"}, "verification_status": "VERIFIED", "retention_policy": "OPERATIONAL_DEFAULT"}',NULL);
INSERT INTO "events" VALUES(2,'EVT-D83808839DAE47969625CE1C13488DB7',1,'task.planned','{"schema_version": 1, "event_id": "EVT-D83808839DAE47969625CE1C13488DB7", "type": "task.planned", "occurred_at": "2025-11-01T12:26:40.000Z", "recorded_at": "2025-11-01T12:26:40.000Z", "producer": "pulse", "subject_entity": {"type": "task", "id": "TASK-OLD-V2"}, "aggregate_version": 2, "correlation_id": "TASK-OLD-V2", "causation_id": null, "refs": {"domain": "CORE", "project_id": "PRJ-DEMO", "goal_id": "GOAL-CORE-DEMO", "task_id": "TASK-OLD-V2", "action_id": null}, "classification": "INTERNAL", "payload_ref": null, "source_provenance": {"source": "pulse"}, "verification_status": "VERIFIED", "retention_policy": "OPERATIONAL_DEFAULT"}',NULL);
INSERT INTO "events" VALUES(3,'EVT-A5E437864D2842EBAAC1EE223AB8FE9B',1,'task.ready','{"schema_version": 1, "event_id": "EVT-A5E437864D2842EBAAC1EE223AB8FE9B", "type": "task.ready", "occurred_at": "2025-11-01T12:26:40.000Z", "recorded_at": "2025-11-01T12:26:40.000Z", "producer": "pulse", "subject_entity": {"type": "task", "id": "TASK-OLD-V2"}, "aggregate_version": 3, "correlation_id": "TASK-OLD-V2", "causation_id": null, "refs": {"domain": "CORE", "project_id": "PRJ-DEMO", "goal_id": "GOAL-CORE-DEMO", "task_id": "TASK-OLD-V2", "action_id": null}, "classification": "INTERNAL", "payload_ref": null, "source_provenance": {"source": "pulse"}, "verification_status": "VERIFIED", "retention_policy": "OPERATIONAL_DEFAULT"}',NULL);
INSERT INTO "events" VALUES(4,'EVT-343AEF0B2ECD439D809D3AA8566C4613',1,'task.running','{"schema_version": 1, "event_id": "EVT-343AEF0B2ECD439D809D3AA8566C4613", "type": "task.running", "occurred_at": "2025-11-01T12:26:40.000Z", "recorded_at": "2025-11-01T12:26:40.000Z", "producer": "pulse", "subject_entity": {"type": "task", "id": "TASK-OLD-V2"}, "aggregate_version": 4, "correlation_id": "TASK-OLD-V2", "causation_id": null, "refs": {"domain": "CORE", "project_id": "PRJ-DEMO", "goal_id": "GOAL-CORE-DEMO", "task_id": "TASK-OLD-V2", "action_id": null}, "classification": "INTERNAL", "payload_ref": null, "source_provenance": {"source": "pulse"}, "verification_status": "VERIFIED", "retention_policy": "OPERATIONAL_DEFAULT"}',NULL);
CREATE TABLE evidence (
  evidence_id TEXT PRIMARY KEY,
  schema_version INTEGER NOT NULL,
  task_id TEXT NOT NULL REFERENCES tasks(task_id),
  kind TEXT NOT NULL,
  record_json TEXT NOT NULL,
  created_ms INTEGER NOT NULL
) STRICT;
CREATE TABLE goals (
  goal_id TEXT PRIMARY KEY,
  schema_version INTEGER NOT NULL,
  record_json TEXT NOT NULL,
  created_ms INTEGER NOT NULL
) STRICT;
CREATE TABLE inbox (
  consumer TEXT NOT NULL,
  event_id TEXT NOT NULL,
  processed_ms INTEGER NOT NULL,
  PRIMARY KEY (consumer, event_id)
) STRICT;
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL) STRICT;
CREATE TABLE schema_migrations (version INTEGER PRIMARY KEY, name TEXT NOT NULL, sha256 TEXT NOT NULL, applied_at TEXT NOT NULL);
INSERT INTO "schema_migrations" VALUES(1,'core','2c4664a5823a5c06a0a83a9deb937050d92697044126518597d5cb4468bd9b38','2026-11-11 07:55:54');
INSERT INTO "schema_migrations" VALUES(2,'goals_evidence','41bc678de89940ffb294fa3a155092f2b8f678213d6f0da13d2dd4b91c912807','2026-11-11 07:55:54');
CREATE TABLE task_activity (
  task_id TEXT PRIMARY KEY,
  event_count INTEGER NOT NULL,
  last_event_type TEXT NOT NULL,
  last_event_at TEXT NOT NULL
) STRICT;
CREATE TABLE tasks (
  task_id TEXT PRIMARY KEY,
  schema_version INTEGER NOT NULL,
  record_json TEXT NOT NULL,
  state TEXT NOT NULL,
  state_version INTEGER NOT NULL,
  parent_task_id TEXT REFERENCES tasks(task_id),
  goal_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  agent_id TEXT NOT NULL,
  lease_owner TEXT,
  lease_expires_ms INTEGER,
  fencing_token INTEGER NOT NULL DEFAULT 0,
  checkpoint_seq INTEGER NOT NULL DEFAULT 0,
  checkpoint_json TEXT,
  created_ms INTEGER NOT NULL,
  updated_ms INTEGER NOT NULL
) STRICT;
INSERT INTO "tasks" VALUES('TASK-OLD-V2',1,'{"schema_version": 1, "task_id": "TASK-OLD-V2", "parent_task_id": null, "goal_id": "GOAL-CORE-DEMO", "project_id": "PRJ-DEMO", "owner_domain": "CORE", "objective": "Deterministik örnek iş", "inputs": {"steps": 5, "step_ms": 1}, "required_capabilities": ["sample_steps"], "requested_effects": [], "external_communication": false, "dependencies": {"task_ids": [], "mode": "ALL_REQUIRED"}, "success_criteria": {"evaluator": "sample_steps_evaluator", "rule": "özet"}, "evidence_required": ["result_artifact"], "resource_policy_ref": "CORE-DEMO", "time_limit": "bounded", "retry_policy": "SAFE_IDEMPOTENT", "checkpoint_required": true, "authority_location": "MAC", "state": "CREATED", "state_version": 1}','RUNNING',4,NULL,'GOAL-CORE-DEMO','PRJ-DEMO','sample_agent','old-worker',1762000001000,1,1,'{"next_step": 2, "digest": "53a6a04db4783aaee66fae4ccca1d7d58f113441f10a8bbc88f508fd33603224", "log": [{"step": 0, "pid": 1}, {"step": 1, "pid": 1}]}',1762000000000,1762000000000);
CREATE TRIGGER audit_no_update BEFORE UPDATE ON audit_log BEGIN SELECT RAISE(ABORT, 'audit_log yalnızca eklenir'); END;
CREATE TRIGGER audit_no_delete BEFORE DELETE ON audit_log BEGIN SELECT RAISE(ABORT, 'audit_log yalnızca eklenir'); END;
CREATE INDEX tasks_state ON tasks(state);
CREATE INDEX events_unpublished ON events(seq) WHERE published_ms IS NULL;
CREATE INDEX evidence_task ON evidence(task_id, kind);
INSERT INTO "sqlite_sequence" VALUES('events',4);
INSERT INTO "sqlite_sequence" VALUES('audit_log',4);
COMMIT;
