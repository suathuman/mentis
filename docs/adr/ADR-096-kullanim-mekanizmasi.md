> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-096: Kullanım mekanizması — öğrenilen bilgi işe ulaşır

**Durum:** KARAR — 12 Kasım 2026. Kullanıcı talimatı: "Öğrenmesi yetmez; öğrendiğini her zaman en iyi biçimde kullanabilmeli. Öğrenme hiç durmasın, yeni öğrenilen bilgi çok kaliteli kullanılsın. Böyle ayrıntıları ben söylemeden fark edip kur."

## Sorun (akıl hocasının kontrolünde görülen)
1. Bir kanalın bütün videolarından çıkan notlar zengin (her video için adım adım yöntem), ama işe yalnız paket başına on tek satırlık ilke ulaşıyordu. "Nasıl yapılır" bilgisi dosyada kalıyordu.
2. İlkeler işe göre seçilmiyordu: her iş aynı dengeli listeyi görüyordu.
3. Öğrenilen bir bilginin herhangi bir işte kullanılıp kullanılmadığı bilinmiyordu.

## Karar
1. **Yöntem kitaplığı:** çalışma notlarındaki her video bölümü ayrı bir kayıt olur (ana fikir, yöntem adımları, örnekler, dayanak, kullanım; kimlik `YNT-…`). Ayrıştırma kodladır; biçime uymayan bölüm alınmaz. Her kayıt "tek kaynak: anlatıcının anlatımı, bağımsız doğrulanmadı" notunu taşır.
2. **İşe göre seçim:** bilgi demeti artık bir sorgu alır. İlkelerde yerlerin %60'ı işle en ilgili olanlara, kalanı dengeli seçime verilir; yöntemlerde en ilgili olanlar verilir. Seçim yerel ve ücretsizdir (ortak sözcük köklerinin nadirlik ağırlıklı toplamı; model yok). Sınırı: anlam değil sözcük eşleşmesi. Karar modeliyle yeniden sıralama sıradaki adımdır.
3. **Her işe ulaşma:** girişim gözden geçirmesi (kurucu ve eleştirmen) yürürlükteki girişimlerin ve kullanıcının son fikirlerinin metnini sorgu olarak kullanır; `mentis yap` emrin kendisini sorgu olarak kullanır.
4. **Kullanım izi:** işlerin talimatı, dayanılan ilke ve yöntemin kimliğiyle yazılmasını ister. Çıktıda geçen ve gerçekten var olan kimlikler kaydedilir. Sistem öz değerlendirmede "kaç bilgi birikti, kaçı bir işte anıldı" satırını görür; hiç kullanılmayan bilgi görünür olur.

## Sınırlar
- Kimliğin anılması, bilginin işi iyileştirdiğini göstermez; yalnız işe ulaştığını gösterir. Yarar ölçümü ayrı yürür (ADR-092) ve ilk girişim sonuçlarıyla sınanacak.
- Yöntemlerdeki gelir ve sonuç sayıları anlatıcının beyanıdır; talimat bunları kanıt saymamayı söyler.
- Otomatik altyazı hataları yöntem metnine taşınır.

**Komutlar:** `mentis yontem ara "<sorgu>"`, `mentis yontem damit`, `mentis yontem kullanim`. **Testler:** `tests/test_kullanim.py`.
