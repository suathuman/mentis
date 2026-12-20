-- 0006: görev "bulaşma" sınıfı (O-48, G42-S6). Kontrol süreci işçiye verdiği her içeriğin veri sınıfını buraya işler;
-- o görevden çıkan her model, fetch ve eylem isteğinin sınıfı en az bu kadardır. Yalnızca yükselir.
ALTER TABLE tasks ADD COLUMN taint_class TEXT NOT NULL DEFAULT 'PUBLIC';
