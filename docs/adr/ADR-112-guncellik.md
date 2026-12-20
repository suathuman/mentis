> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-112: Yöntemlerin güncelliği

**Durum:** KARAR — 13 Kasım 2026. [Büyük geliştirme planı](../plan-2026-11-13-buyuk-gelistirme.md) adım 7 (ilk parça). Kullanıcı talimatı: "İki yıl önce çalışmış bir reklam stratejisini bugün de aynı şekilde çalışıyormuş gibi kabul etmemeli. Platform değişikliklerini, yeni kuralları, güncel maliyetleri ayrıca araştırmalı."

## Karar
1. Her yöntem kaydı, dayandığı videonun **yayın tarihini** taşır (paket metnindeki video başlık satırından okunur; model üretmez).
2. Tarihi 12 aydan eski yöntem, işe verilen kanıt satırında "ESKİ (N ay): platform kuralı, fiyat ve arayüz değişmiş olabilir; güncelliğini doğrulamadan uygulama" notuyla görünür.
3. Sistem öz değerlendirmede kaç yöntemin eski olduğunu görür ve güncellik araştırmasını kendi öğrenme sorusu olarak yazar (rapor sonrası adım zaten "güncel fiyat ve kota" soruları üretiyor).
4. Video ön elemesindeki "platforma bağlı" puanı (ADR-105) hangi videoların güncelliğe duyarlı olduğunu kaynak sicilinde gösterir.

## Kalan (bu kararın dışında)
- **Tekrar tespiti:** aynı şeyi söyleyen yöntemlerin karar modeliyle eşleştirilip tek kanıt sayılması. Yapılmadı.
- Güncelliği araştırılıp doğrulanan yöntemin notunun kaldırılması (doğrulama kaydı): beceri merdiveniyle birlikte.

**Testler:** `tests/test_kullanim.py`.
