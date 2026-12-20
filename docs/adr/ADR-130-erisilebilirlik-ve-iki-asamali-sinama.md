> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-130: Talep ≠ kâr — erişilebilirlik değerlendirmesi; iki aşamalı beceri sınaması

**Durum:** KARAR — 14 Kasım 2026. Kullanıcı talimatları: "Büyük bir pazarda harcama yapılması, bizim o pazardan kâr edebileceğimiz anlamına gelmez." "CHF 300 keşfi sınırlandırmasın; ilk deneyler Guardian sınırlarında kalsın." "Orijinal başarı eşiklerini koru."

## Karar
1. **Kart alanları:** neden biz, ilk adım maliyeti (deney başına en çok CHF 20), kademeli büyüme yolu (önce kanıt, sonra ilk ücretli müşteri, finansman ancak doğrulanmış sonuçtan sonra) ve üst kart (alt segment için).
2. **Toplam sermaye fırsatı elemez.** "Erişilebilir" ölçütü artık şu demektir: giriş engeli düşük ya da orta ve ilk adım en çok CHF 20. Guardian sınırları ve harcama yetkileri değişmedi.
3. **Alt segment araştırması:** `subsegment_plan` Codex'te koşar. Mevcut kartları güçlü girişim saymaz; her biri için daha erişilebilir alt segmentler arar (küçük bütçeli alıcı, alt hizmet, özel sektör karşılığı, uzmanlaşmış ürün). Kanıtı yoksa öyle yazar.
4. **Kart kanıtı korunur:** girişim değerlendirmesi son yedi günün kartlarını okur.
5. **İki aşamalı beceri sınaması:** tek vaka sınamasını geçmek beceri yapmaz. Ardından sınama planının **tam ölçeği** koşar ve hakem ölçütü **yazıldığı gibi** değerlendirir: kısmi puan ve ölçek küçültme yok, eşikler 0,70 / 2,0 / 0,50 aynı. Yalnız bu aşamayı geçen taslak BECERI olur. Durum kodları değişmedi; aşama sınama kayıtlarından türetilir (göç yok).

## TED günlük paketleri (öneri, kullanıcı kararı)
- Adres: `GET https://ted.europa.eu/packages/daily/YYYYNNNNN` (yıl + sayı).
- Biçim: tar.gz içinde XML; örnek paket 21,9 MB (14.11 başlık ölçümü).
- Mevcut Fetch Gateway bunu taşıyamaz: tek yanıt sınırı 2 MB ve içerik Mac'teki şifreli veritabanına yazılır.
- Mimariyi değiştirmeden çalışmaz. En dar öneri **dosyaya çekme kipi**: yalnız GET, aynı izin ve kaynak denetimi, en çok 50 MB, doğrudan SSD'ye yazılır, özeti fetch_log'a kaydedilir, kodla ayrıştırılıp kategori satırlarına indirgenir. Onay bekliyor.

## Özel sektör harcaması (araştırma notu)
Özel harcama nadiren açıktır. Aday, ücretsiz ve GET ile erişilebilen kaynaklar ve kanıt düzeyleri:
- **Kamu "£25 bin üstü harcama" yayınları** (CSV, OGL): gerçekleşmiş ödeme düzeyi, ama kamu.
- **Uygulama mağazası ve araç pazarı listeleri:** ücretli plan ve kullanıcı sayısı platform beyanıdır.
- **Rakiplerin herkese açık fiyat sayfaları:** fiyat kanıtıdır, ödeme kanıtı değildir.

Her biri için koşullar okunmadan kaynak eklenmez [DOĞRULANACAK].

**Test:** `tests/test_beceri.py`, `tests/test_kesif.py`.
