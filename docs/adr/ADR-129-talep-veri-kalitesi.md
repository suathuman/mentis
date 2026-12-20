> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-129: Toplu talep verisinin kalitesi ve erişilebilirlik ölçütleri

**Durum:** KARAR — 14 Kasım 2026. Kullanıcı talimatı: "100 kayıt sınırını, mükerrerleri ve çerçeve tavan değerlerini doğru ele al; büyük sözleşmelerin arkasındaki küçük ve ulaşılabilir ihtiyaçları araştır."

## Karar
1. **Tekilleştirme:** aynı sözleşme (ocid + düzey + tedarikçiler) bir kez sayılır. İlk pilotta 51 yeniden yayım atıldı.
2. **Çerçeve anlaşmaları:**
   - Çerçeveden yapılan gerçek alım (call-off) gerçek sözleşmedir.
   - Çerçeve kuruluşunun değeri tavandır; toplama girmez.
   - Kategori ortancasının 50 katını ve £50 milyonu aşan değer "aykırı" sayılır, toplamdan çıkarılır ve ayrıca gösterilir. Örnek: inşaat £40,4 milyardan £160 milyona indi.
3. **100 kayıt sınırı:** kesilen günler yarım günlük pencerelerle yeniden çekilir. Tamamlanan gün kesik sayılmaz. Kalan kesikler "eksik sayım" diye yazılır.
4. **Erişilebilirlik ölçütleri** (kategori başına): £100 bin altı sözleşme sayısı, KOBİ kazanan payı, farklı tedarikçi sayısı, en büyük tedarikçinin payı ve en çok kazanan üç tedarikçi (alt yüklenicilik açısı için).
5. **Kâşif dört açıyla okur:** büyük sözleşmenin arkasındaki küçük ticari ihtiyaç, büyük tedarikçiye alt hizmet, özel sektör karşılığı ve uzmanlaşmış ürün.
6. **Yeni kart alanları:** açı, giriş engeli, müşteri edinme yolu, başlangıç sermayesi, teslim kapasitesi.
7. **Kalite ölçütüne eklenenler:** "erişilebilir" (giriş engeli düşük ya da orta ve sermaye ≤ CHF 300) ve "müşteri edinme yolu yazılı".
8. Kazanılmış sözleşme hiçbir yerde gerçekleşmiş ödeme olarak gösterilmez.

## TED ve Stack Exchange (taslak, etkin değil)
- **TED:** ilanlar serbestçe yeniden kullanılabilir; arama anahtarsız. Ama arama `POST /v3/notices/search` ve Fetch Gateway tasarım gereği yalnız GET yapar. Seçenekler kullanıcı kararına bırakıldı: (A) salt okunur POST istisnası (mimari değişiklik) ya da (B) GET ile günlük toplu paketler [DOĞRULANACAK].
- **Stack Exchange:** koşul sayfaları bu ortamdan okunamadı [DOĞRULANACAK].

**Test:** `tests/test_talep.py`, `tests/test_kesif.py`.
