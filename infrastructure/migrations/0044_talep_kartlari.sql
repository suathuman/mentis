-- MBS-015: talep hattı (VEN-TALEP-HATTI). MENTIS'in kendi ritminde yazdığı iç fırsat kartları ve kullanıcının sonradan KABUL/RET kararı.
-- Kart bir TASLAKTIR: hiçbir şey gönderilmez, yayımlanmaz, satın alınmaz; teslim edilebilirlik doğrulanmamıştır (I-27). Satır silinmez.
-- durum: SECILDI (model seçti, kart henüz yok) → KARTLI (kart yazıldı) | KART_YAZILAMADI | KART_GECERSIZ.
CREATE TABLE talep_kartlari (
  card_id TEXT PRIMARY KEY,
  opp_id TEXT NOT NULL UNIQUE,
  task_id TEXT,
  durum TEXT NOT NULL CHECK (durum IN ('SECILDI','KARTLI','KART_YAZILAMADI','KART_GECERSIZ')),
  card_json TEXT NOT NULL,
  karar TEXT CHECK (karar IS NULL OR karar IN ('TEKLIF_HAZIRLA','IZLE','ELE')),
  gerekce TEXT,
  kullanici_karari TEXT CHECK (kullanici_karari IS NULL OR kullanici_karari IN ('KABUL','RET')),
  kullanici_notu TEXT,
  created_ms INTEGER NOT NULL,
  updated_ms INTEGER NOT NULL
) STRICT;
CREATE INDEX talep_kartlari_gun ON talep_kartlari (created_ms);
