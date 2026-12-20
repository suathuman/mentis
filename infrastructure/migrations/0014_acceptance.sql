-- 0014: kullanıcı kabul kaydı (G21). value_verified yalnızca imzalı kullanıcı kabulüne dayanarak raporlanır.
CREATE TABLE acceptances (
  task_id TEXT PRIMARY KEY REFERENCES tasks(task_id),
  note TEXT NOT NULL,
  approval_id TEXT NOT NULL,
  accepted_ms INTEGER NOT NULL
) STRICT;
