# ADR-151 — İlke yükleme deneyi: ilgi eşiği (MBS-013 §4)

**Durum:** ÖNERİ (v22, adim/v22-ogren). Benimseme ayrı, kayıtlı bir karardır; bu ADR yalnız ölçümü kurar.

## Bağlam
19.11 A/B (24 çift): ilkeli sürüm −2,5 puan, %90 aralık [−8,5; +3,5]: fayda gösterilemedi. 3.444 ilkenin %77'si ZAYIF. `principles.select` yerlerin %60'ını (24/40)
güce bakmadan işe ilgi sıralamasına verir; ZAYIF ilke bağlama ağırlıkla bu yoldan girer. Sabit "zayıf ilke tavanı" keyfî olurdu; önce ölçülür.

## Karar
1. **Kollar.** `kontrol`: bugünkü plan ve seçim (sorgu yok), birebir. `ilgili`: öğrenme planının ilke adımına sorgu olarak ZATEN modele giden soru metni eklenir (`research.learning_plan(task_id=...)`; yeni veri akışı yok) VE ilgi yerlerinde ZAYIF ilke, ilgi puanı o sıralamadaki en iyi puanın `ESIK_ORAN` (0,5) katından azsa yüklenmez.
   KAYNAKLI ilkelere dokunulmaz. Puan korpusa göredir (`log(1+n/df)` nadirlik ağırlığı) → mutlak eşik anlamsız, eşik ORANSAL. 0,5 canlı veride kalibre edilmedi.
2. **Boşalan yer** ilgi sırasındaki sonraki uygun ilkeye (KAYNAKLI ya da eşiği geçen ZAYIF), o da yoksa dengeli seçime (kaynaklı önce) gider. Elenen ZAYIF dengeli
   seçimin kuyruğuna da girmez: müdahale temiz kalsın. Yer boş bırakılmaz (kota değil, seçim değişikliği).
3. **Atama.** `sha256(görev_kimliği|tuz)` ilk baytının biti, görev başına, deterministik, tuz önceden kayıtlı (`SALT`). Yalnız `knowledge.bundle` konusu `ilkeler` ve görev
   `TASK-OGRENME-*`: sonuç ölçütü (doğruluk denetimi) yalnız bu hatta var. Kol denetim kaydına (`detail.kol`, `altinda`, `esik`) yazılır; başka yere yazılmaz.
4. **Tek anahtar:** `principles.EXPERIMENT_ON`. False → kimse kola atanmaz, seçim eskisi gibi.
5. **Sonuç.** Görevin raporunun doğruluk puanı (`learning_evals`, `dogruluk-v1`, `report`=görev). Puanlayıcı yalnız rapordan kodla seçilen iddiaları ve sabit istemi görür
   (`research_eval.claims/verify_block/VERIFY_PROMPT`); demet, ilke kimliği ya da kol girdisine girmez (testle sabitlenmiş).
6. **Çözümleme** `mentis olcum deney` (yalnız okuma): kol başına n, ortalama, fark, %90 bootstrap aralığı (tohum sabit). Kural: her kolda ≥20 puanlı görev; alt sınır > 0 →
   BENIMSE; üst sınır < 0 → GERI_AL; aksi halde DEVAM. Çıktı kolu kendiliğinden değiştirmez. Benimseme önce öğrenme kolunda, sonra diğerlerinde.

## Bilinen sınır ve çözüm
`learning_plan` bugün ilke demetine sorgu vermez; sorgu yoksa ilgi yeri yoktur ve eşik bir şey değiştirmez. Bu yüzden `ilgili` kolu iki şeyi birlikte uygular
(sorgu + eşik): ölçülen şey "sorguyla ilgi sıralı yükleme + zayıf ilke eşiği" paketinin bugünkü sorgusuz yüklemeye karşı etkisidir; eşiğin tek başına etkisi
değildir (bunun için ayrı bir "yalnız sorgu" kolu gerekir; yazılmadı). Kol plan kurulurken `arm_for(görev)` ile belirlenir; `kontrol` planı değişmez
(`tests/test_principles.py` birebir plan sınaması geçerli). `altinda` ve çözümleme çıktısındaki "ilke elenen görev" sayısı etkinin gerçekten oluştuğunu gösterir.
