-- 0005: lease sırrı. Fencing token küçük bir sayaçtır ve tahmin edilebilir; işçi yüzeyindeki her çağrı ayrıca
-- lease alınırken üretilen rastgele sırrı taşımak zorundadır (başka işçinin görevine dokunulamasın diye).
ALTER TABLE tasks ADD COLUMN lease_secret TEXT;
