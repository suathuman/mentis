> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-089: MENTIS aracını kendisi kurar; model seçimi bir politikadır

**Durum:** KARAR — 12 Kasım 2026. Kullanıcı talimatı: "Kuracağın araçları MENTIS'e kurdur, sonra sen test et. Kalite en üst düzey olsun; neye hangi modelin kullanılacağını kendi belirlesin; tasarruf iyi ama optimumu bulsun."

## Kurma düzeni
1. Akıl hocası (Claude Code oturumu) aracın şartnamesini ve **gizli kabul testlerini** yazar.
2. Sistem kodu kendisi yazar: teslimat hattı, yalıtılmış ortam, en çok üç deneme, model basamağı.
3. Akıl hocası çıkan kodu **bağımsız testlerle** yeniden sınar (sistemin görmediği durumlar: gerçek veri biçimi, bozuk girdi, hız) ve içe aktarımlarını tarar.
4. İkisini de geçen kod depoya alınır; iki test seti kalıcı test olur.

## İlk sonuç: altyazı ayrıştırıcısı (`domains/core/captions.py`)
- 1. tur: en ucuz model 6 gizli testten 5'ini geçti; sistem kendiliğinden bir üst modele çıktı ve 6/6 geçti. Bağımsız sınamada 4 testten 3'ü geçti; düşen, gerçek otomatik altyazı biçimiydi. **Eksik koddaki değil şartnamedeydi**: sistem yazılanı aynen yapmıştı.
- 2. tur (düzeltilmiş şartname): 7/7 gizli test; bağımsız sınamada 4/4. Kod yalnızca `re` ve `html` kullanıyor; ağ, dosya ya da süreç çağrısı yok. Toplam maliyet 9 rappen.
- Çıkarım (tek örnek): sistem, iyi tanımlı küçük bir aracı iki turda doğru kuruyor; kalite, şartnamenin ve testlerin kalitesiyle sınırlı. Çok dosyalı ve dış bağımlılıklı işler denenmedi.

## Model politikası (`ops/bilgi/model-politikasi.yaml`)
- **Kalite önce.** Denetleyen testi olmayan düşünme işleri (strateji, öz değerlendirme, girişim önerisi) en güçlü modelle yapılır.
- **Test ya da denetim kaliteyi güvenceliyorsa** ucuz modelle başlanır: teslimatta kabul testi, araştırmada ayrı doğruluk denetimi.
- **Girişimin kaderini belirleyen pazar soruları** (sistemin girişimleri için kendi sorduğu sorular) en güçlü modelle araştırılır.
- Politika veridir ve öz değişim hattının izinli kapsamındadır: sistem ölçüm sonuçlarına göre kendi politikasını değiştirebilir (ADR-088).

## Sınırlar
- Altyazı ayrıştırıcısı yalnızca metni işler; altyazıyı bir videodan **getiren** parça yazılmadı (platform koşulları okunmadan yazılmayacak).
- Model politikası henüz ölçümle beslenmiyor; sayıları akıl hocası yazdı.

## Kapanma kanıtı
`tests/test_captions.py`, `tests/test_research_eval.py`; görev kayıtları `TASK-KUR-ALTYAZI-001/002`.
