-- Göç 0043'ün geri alınması (yalnız eski koda dönülecekse; önce experiment_usage ve rezervasyon sütunları dışa aktarılır).
-- Diğer tablolara dokunmaz. Eski kod (göç 1–42) bu veritabanını yeniden kabul eder.
BEGIN IMMEDIATE;
DROP INDEX experiment_usage_end;
DROP TABLE experiment_usage;
DROP INDEX model_calls_window;
ALTER TABLE model_calls DROP COLUMN dispatched_ms;
ALTER TABLE model_calls DROP COLUMN reserved_input_tokens;
DELETE FROM schema_migrations WHERE version = 43;
COMMIT;
