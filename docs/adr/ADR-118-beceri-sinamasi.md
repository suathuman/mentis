> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-118: Beceri sınaması — masa başı, bağımsız hakemle

**Durum:** KARAR — 13 Kasım 2026. ADR-113'ün üçüncü basamağı. Kullanıcı talimatı: "Bir becerinin gerçekten öğrenildiğini yalnız bilgi kaydı değil, çalıştırılabilmesi, test edilebilmesi ve sonuçlarının ölçülebilmesi göstermeli."

## Karar
1. Her beceri taslağı bir **masa başı sınamadan** geçer: uygulayıcı (Codex) taslağın adımlarını gerçek bir örnek vakaya sırayla uygular — vaka, karar modelinin "hizmet talebi" dediği kayıtlı bir ilanın metnidir. Dış dünyaya dokunan adım yalnız taslak hazırlanır ve "uygulanmadı: izin gerekir" diye işaretlenir.
2. **Hakem başka bir model ailesidir** (karar modeli): çıktının başarı ölçütünü karşılama olasılığı, somutluk düzeyi (0–3) ve uydurma olasılığı. Geçme kuralı kodda: ölçüt ≥ 0,70, somutluk ≥ 2, uydurma < 0,50 ve yeterli uzunlukta çıktı. Kimse kendi işini notlamaz.
3. Geçen taslak "beceri", geçemeyen "sınandı — geçemedi" olur; işe giden kanıt satırı bunu açıkça söyler. Geçen beceri bile "iç ortam; gerçek sonuçla henüz ölçülmedi" notunu taşır.
4. Claude kotası kullanılmaz.

## Ek düzeltme
Tekrar tespitinin eşiği 0,75'ten 0,85'e çıkarıldı: elle okunan 8 eşleşmenin 2'si sınırdaydı. Eski eşleşmeler de yeni eşiğe göre süzülür.

## Sınırlar
- Masa başı sınama, yöntemin gerçek dünyada işe yaradığını göstermez; yalnız sistemin onu uygulanabilir biçimde yürütebildiğini gösterir. Gerçek ölçüm deneylerle gelir (kullanıcı kararı bekleyen kanal izni).
- Hakemin doğruluğu ölçülmedi; ilk 5 sınama elle okunacak.

**Testler:** `tests/test_beceri.py`, `tests/test_tekrar.py`.
