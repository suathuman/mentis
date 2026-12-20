> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-091: Başarısız dönemin bir kez yeniden denenmesi; öğrenmede "boşluk önce" sırası

**Durum:** KARAR — 12 Kasım 2026. Kullanıcı talimatı: "MENTIS'in çalışmalarını düzenli kontrol et, sürekli geliştir; her alanda yetkinliği olsun." Dayanak: aynı günkü düzenli kontrolde görülen iki kusur.

## 1. Başarısız dönem bir kez yeniden denenir
**Gözlem:** haftalık strateji koşusu (2026-W46) bir maliyet payı hatası yüzünden düştü. Hata düzeltildi, ama ritim "bir dönem bir kez" kuralı gereği o haftayı bir daha denemedi; strateji bir hafta boş kalacaktı.

**Karar:** günlük ve haftalık ritimde, başarısız dönem **en çok bir kez** yeniden denenir.
- En erken başarısızlıktan bir saat sonra (fırtına yok).
- Yalnız başarısız görevler yeniden üretilir; kimlikleri `-R1` ekiyle yenidir. Tamamlanan görevler yinelenmez.
- Kayıt ayrı bir koşudur (`<dönem>#r1`); bağlı ritim (ör. işleyici) yeniden denemeyi ayrıca izler.
- Aralıklı ritimde yeniden deneme yoktur: sonraki dilim zaten yakındır.
- Yeniden deneme yetki ya da tavan doğurmaz: görev yine hedef kuralından, izinden, bütçeden ve geçitlerden geçer; ritmin koşu başına tavanı ikinci koşuda da uygulanır.

## 2. Öğrenmede "boşluk önce"
**Gözlem:** yetkinlik haritasında "katma değer ve değer önerisi" alanında 1 kaynaklı ilke ve 0 araştırılmış soru varken "araştırma" alanında 54 ilke birikmişti. Öğrenme ritmi soruları yalnız eklenme sırasıyla seçiyordu; harita boşluğu gösteriyor ama sırayı etkilemiyordu.

**Karar:** her koşuda yerlerin yarısı haritanın en zayıf alanlarına düşen sıradaki sorulara verilir (alan başına bir soru); kalan yarı müfredat sırasıyla dolar. Soru sayısı, izin ve harcama tavanı değişmez; yalnız sıra değişir. Eşleme anahtar sözcükledir (kaba gösterge, ADR-087).

## Sınır ve ölçüm
- Kronik başarısız görev (ör. bulunmayan başlığı arayan keşif görevi) günde bir boş yeniden deneme üretir; maliyeti sıfırdır ama gürültüdür. Asıl çözüm kaynağın değiştirilmesidir (sırada).
- "Boşluk önce"nin yararı ölçülecek: iki hafta sonra en zayıf beş alanın kaynaklı ilke sayısı ile bugünkü değerleri karşılaştırılır (bugün: 1, 2, 2, 4, 5).

**Testler:** `tests/test_rhythm.py` (yeniden deneme: bir kez, bir saat sonra, yalnız başarısız görev, bağlı ritim), `tests/test_ogrenme.py` (sıra).
