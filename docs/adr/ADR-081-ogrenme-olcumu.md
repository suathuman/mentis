> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-081: Öğrenme ölçümü — ilkeli ve ilkesiz araştırmanın kodla puanlanan karşılaştırması

**Durum:** KARAR — 12 Kasım 2026. ADR-080'in beşinci halkası.

## Karar
1. **Ölçüm seti.** `ops/olcum/arastirma-v1.yaml`: müfredatta olmayan dört pazar sorusu ve koşudan önce yazılı karar kuralı (en az 4 çift; eşik ±5 puan).
2. **Koşu.** Her soru iki kez araştırılır: öğrenilmiş araştırma ilkeleri bloğuyla ve bloksuz. Talimat ve model aynıdır; tek fark bloktur.
3. **Puanı kod hesaplar, model değil.** Beş ölçüt, sabit ağırlık (toplam 100): farklı alan adı sayısı (25), birincil kaynak izi (25), sayı içeren satırlarda kaynak oranı (25), yöntem notu (10), "bulunamayanlar" maddeleri (15).
4. **Hüküm.** `IYILESTIRDI`, `KOTULESTIRDI`, `GOSTERILEMEDI` ya da veri azsa `YETERSIZ`. "Gösterilemedi" bir sonuçtur ve öyle kaydedilir.
5. **Komutlar.** `mentis olcum rapor` (var olan raporların ölçütleri; ücretsiz), `mentis olcum arastirma` (karşılaştırma koşusu).

## Sınırlar
- Ölçüt raporun **doğru** olduğunu ölçmez; iyi araştırmanın görünür izlerini sayar. Bağlantıların iddiayı desteklediği denetlenmez. Ölçüt oyuna gelebilir: model yalnızca bağlantı sayısını artırarak puan toplayabilir.
- "Birincil kaynak" alan adı kalıbıyla tahmin edilir (resmî kurumlar, üniversiteler, satıcının kendi fiyat sayfası); kaba bir göstergedir.
- Dört çift küçük bir örneklemdir; tek koşu rastgele farkı ayırt edemez. Sonuç yön göstergesidir.
- Yalnızca araştırma kolunu ölçer; düşünme, para ve piyasa kolları için ayrı setler gerekir.

## Kapanma kanıtı
`tests/test_research_eval.py`; gerçek kurulumda ilk ölçüm: [değerlendirme, 2. bölüm](../hedef-degerlendirme-2.md).
