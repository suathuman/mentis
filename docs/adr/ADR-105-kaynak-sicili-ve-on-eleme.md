> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-105: Kaynak sicili ve video ön elemesi

**Durum:** KARAR — 13 Kasım 2026. [Büyük geliştirme planı](../plan-2026-11-13-buyuk-gelistirme.md) adım 1–2. Kullanıcı talimatı: "Videonun yalnız başlığına bakıp izlendiğini söylemesin; hangi bölümüne gerçekten erişildiğini kaydetsin. Bütün videoları eşit kalitede kabul etmesin. Her kaynak için ayrı kayıt tutulsun."

## Karar
1. **Video başına kayıt:** içeriğe erişim düzeyi (tam döküm / altyazı yok), uzunluk, tarih, karar modelinin değerlendirmesi ve işlenme durumu (bekliyor / paketlendi / altyazı yok). Başlık ve açıklama tek başına "erişildi" sayılmaz.
2. **Ön eleme (karar modeli):** her video için başlık, açıklama ve dökümün başı ile ortasından parçalar verilir; sorular: ana konu (16 alan), somut yöntem anlatıyor mu, tanıtım mı, platforma ya da fiyata bağlı mı (güncellik duyarlılığı), değer düzeyi (0–3). Sıralama puanı kodda hesaplanır.
3. **Dalga dalga işleme:** ön eleme bitince en değerli %30 kendiliğinden paketlenir ve mevcut çalışma hattına girer (not → ilke ve yöntem → sentez → rapor → rapor sonrası). Kalan videolar sicilde "bekliyor" olarak durur; sonraki dalga `mentis calis dalga <ad> --oran 0.6` ile alınır. Hiçbir video silinmez ya da "işlendi" diye gösterilmez.
4. **Kaynak sicili** (`mentis calis sicil`): kaynak başına video sayısı, tam döküm, altyazısız, ön elemeden geçen, paketlenen, bekleyen, konu dağılımı, güncelliğe duyarlı video sayısı, not paketi, yöntem, ilke, **işte kullanılan** bilgi sayısı, bağımsız doğrulanan ve beceriye dönüşen sayı. Hepsi tablolardan hesaplanır. Son iki sayı bugün sıfırdır ve sıfır olarak görünür.

## Neden
Beş yeni kanalda 1.209 uzun içerik var. Hepsini aynı yolla not etmek paylaşılan hesap kotasıyla 55–85 saat sürer. Ön elemenin maliyeti video başına bir rappen'in çok altındadır.

## Sınırlar
- Karar modeli dökümün tamamını değil başını ve ortasını görür; yanlış puan mümkündür. İlk kanalda 20 video elle denetlenecek; uyum %85'in altındaysa sorular düzeltilir.
- "Güncelliğe duyarlı" işareti doğrulama değildir; hangi yöntemin bugün geçerliliğinin araştırılması gerektiğini gösterir.
- Altyazıların alınması hâlâ akıl hocası oturumunda yapılıyor (plan adım 14, kullanıcı kararı).

**Testler:** `tests/test_study.py`.
