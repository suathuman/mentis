> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-067: İlk EVOLUTION ölçümü ve teslimatta model basamağı

**Durum:** KARAR — 11 Kasım 2026

## Bağlam
EVOLUTION'ın amacı ölçülmüş iyileşmedir (`I-14`): değişiklik, önceden kayıtlı bir karar kuralıyla, korunan bir test setinde sınanır. Teslimat hattı o güne dek yalnızca en pahalı modeli kullanıyordu.

## Ölçüm
- **Set:** `teslimat-v1` — beş teslimat işi (günlük net kâr, SSS eşleştirme, süre ayrıştırma, kişi tekilleştirme, Türkçe adres parçası). Her vakanın kabul testleri gizlidir. Ölçüt `acceptance_tests_v1`: yanıttaki kod, testlerden yalıtılmış ortamda geçerse 1, yoksa 0.
- **Karar kuralı (koşudan önce kayıtlı):** asgari 5 örnek, marj 0,15.
- **Sonuç (ilk deneme, geri bildirimsiz):** Opus 5/5 (18 rappen), Sonnet 5/5 (10 rappen), Haiku 5/5 (5 rappen). Karşılaştırma: ikisi de "nötr" (kalite farkı 0).

## Karar
Teslimat adımı bir **model basamağı** alabilir: ilk deneme en ucuz modelle yapılır; kabul testleri geçmezse bir üst modele çıkılır. Kalite güvencesi modelin adı değil, kabul testleridir.

## Sınırlar — sonucu abartmamak için
- Set, bu modelleri ayırt edemeyecek kadar kolay çıktı (tavan etkisi). Sonuç "bu tür küçük, tanımı açık işlerde ucuz model yeterli"dir; "modeller eşdeğer" değildir.
- Beş vaka, tek koşu; tekrarlı ölçüm yok.
- Maliyetler liste fiyatından üst sınır olarak yazılıyor; Haiku'nun fiyatı kayıtta gerçek liste fiyatından yüksek girilmiş durumda.
- Daha zor vakalar eklenmeden bu set yeni kararlar için kullanılmamalı.

## Kapanma kanıtı
`tests/test_G19_evolution.py`; gerçek kurulumda üç koşu ve basamaklı ilk teslimat (Haiku, ilk denemede 5/5, 1 rappen): [değerlendirme](../hedef-degerlendirme.md).
