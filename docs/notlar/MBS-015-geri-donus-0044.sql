-- Göç 0044'ün geri alınması (talep hattı, MBS-015). ÖNCE dışa aktar: sqlite3 control.db ".dump talep_kartlari" > talep_kartlari.sql (kartlar ve kullanıcı kararları kaybolmasın).
-- Servis durmuş olmalı. Diğer tablolara dokunmaz; eski kod (göç 1–43) bu veritabanını yeniden kabul eder. VEN-TALEP-HATTI kaydı ventures tablosunda kalır (eski kodda
-- 'IC_HAT' aşaması portföyde bilinmez: geri dönmeden önce `mentis ventures stop VEN-TALEP-HATTI "iç hat kapatıldı"` ya da kaydı dışa aktarıp bırak).
BEGIN IMMEDIATE;
-- Eski kodun STAGE_TR[...] araması 'IC_HAT' aşamasında KeyError verir: iç hat kaydı kullanıcı kararıyla durdurulmuş aşamaya alınır (kayıt silinmez).
UPDATE ventures SET stage='DURDURULDU', record_json=json_set(record_json, '$.stage', 'DURDURULDU') WHERE stage='IC_HAT';
DROP INDEX talep_kartlari_gun;
DROP TABLE talep_kartlari;
DELETE FROM schema_migrations WHERE version = 44;
COMMIT;
