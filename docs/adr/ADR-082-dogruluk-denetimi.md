> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-082: Doğruluk denetimi — rapordaki iddia, gösterdiği sayfada gerçekten var mı

**Durum:** KARAR — 12 Kasım 2026. ADR-081'in ilk ölçümü tavana takıldı (iki sürüm de 87–97); biçim ölçütü iyi ile kötü araştırmayı ayıramıyor. Bu kayıt daha sert ölçütü tanımlar.

## Karar
1. **İddia seçimi kodla yapılır.** Rapordan, sayı içeren ve tek bir bağlantıya dayanan satırlar alınır; rapor boyunca eşit aralıkla en çok 6 tanesi seçilir. Seçim modele bırakılmaz (kolay olanı seçemesin).
2. **Denetçi ayrı bir çağrıdır.** Web araştırma sağlayıcısı her bağlantıyı açar ve hüküm verir: `DESTEKLIYOR`, `KISMEN`, `DESTEKLEMIYOR`, `ACILAMADI`. İddialar veri bloğu olarak verilir (talimat değil); denetçi raporun geri kalanını görmez.
3. **Puan.** Doğruluk = (destekliyor + ½ kısmen) / denetlenen. Açılamayan ve yanıtsız iddia paydaya girmez ama ayrıca raporlanır. Dörtten az denetlenebilir iddia varsa oran **verilmez**.
4. **Komut.** `mentis olcum dogruluk [-n N] [--task KALIP]`; sonuç `learning_evals` tablosuna yazılır.

## Sınırlar
- Denetçi de bir modeldir ve yanılabilir; iki denetçinin uyuşması ölçülmedi.
- Yalnızca sayı içeren, tek bağlantılı satırlar denetlenir; nitel iddialar ve kaynaksız cümleler kapsam dışıdır. Yani ölçülen, "kaynak gösterilen sayıların doğruluğu"dur; raporun bütününün doğruluğu değildir.
- Rapor başına 6 iddia küçük bir örneklemdir.
- Maliyet: rapor başına bir araştırma çağrısı.

## Sıradaki
Doğruluk puanını ilkeli/ilkesiz karşılaştırmada ölçüt olarak kullanmak; düşük doğruluklu rapordan damıtılan ilkelerin gücünü düşürmek (ADR-080 halka 6).

## Kapanma kanıtı
`tests/test_research_eval.py`; gerçek kurulumda ilk denetim: [değerlendirme, 2. bölüm](../hedef-degerlendirme-2.md).
