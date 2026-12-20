> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-032: Aylık CHF 0–300 her şey dahil toplam harcama üst sınırı

**Durum:** KARAR — kullanıcı, 10 Kasım 2026

## Bağlam
v1.0 'ilk ek operasyon/deney bütçesi' diyordu; altyapı, model ve yedek giderlerinin dahil olup olmadığı belirsizdi.

## Karar
Aylık CHF 300, MENTIS'in tüm harcamalarının üst sınırıdır: model/API, bulut, yedekleme, veri sağlayıcıları, abonelikler ve ticari deneyler dahil.

## Değerlendirilen alternatifler
- Yalnızca deney bütçesi (altyapı ayrı).
- Mevcut abonelikler hariç.

## Sonuçlar
- Budget Governor'ın kök limiti budur (§5.7, I-26).
- Ücretli veri sağlayıcıları ve sürekli açık bulut düğümü ancak ölçülmüş maliyet sınıra sığarsa devreye girer (O-34).
- Mevcut aboneliklerin tutarı doğrulanmadı; gider envanteri Faz 0 işidir (O-29).

## Kapanma kanıtı
G06; bir aylık ölçülmüş gider (O-27).
