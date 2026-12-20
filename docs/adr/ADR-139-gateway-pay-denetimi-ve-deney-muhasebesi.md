# ADR-139 — Model payının Gateway'de denetlenmesi ve deney kullanımının merkezî muhasebesi

**Durum:** ÖNERİ. Yalıtılmış çalışma ağacında uygulandı ve sınandı (MBS-003A.3, 17.11.2026; MBS-003A.4'te risk incelemesiyle düzeltildi): dal `adim/pay-denetimi`, ADR-137 üstüne.
Canlıya alınmadı: kullanıcı onayı, birleştirme ve servisin yeniden başlatılması gerekir.
**İlgili:** ADR-116 (Claude payı), ADR-117 (Codex), ADR-098 (limit beklemesi), ADR-126 (bütçe tanımı), ADR-137 (kota ölçümü), MBS-002 §5.

## Bağlam (kanıt)
- **Denetim noktaları.** Günlük pay ve limit beklemesi yalnızca iki yerde denetleniyordu:
  - görev alınırken: `kernel/pulse/__init__.py`, `_claim_blocked`;
  - iş üretilirken: `kernel/rhythm.py`.
- **Gateway'de denetim yoktu.** `ModelGateway.execute` belirteç payına bakmıyordu.
  - CHF rezervasyonu belirteç payını temsil etmiyor. Codex'te tahmini CHF 0. Claude çağrıları CHF tahmini taşıyor (canlı, 7 gün: ~CHF 42,6), ama bu aylık CHF tavanına bağlıdır, günlük abonelik payına değil.
  - Alınmış görev pay denetimini atlıyordu: planında model adımı görünmeyen görevler ve önceden alınmış görev (`running_task`).
- **MBS-001.** Pilot üç ayrı ev klasöründe 66 Codex çağrısı yaptı (1,36 M giriş belirteci). Canlı defter aynı 24 saatte 0,51 M gördü; kullanımın ~%73'ü kayıt dışı kaldı.
- **Canlı aşım (17.11.2026, salt-okuma).**
  - Claude payı 2.000.000; kayan 24 saat 2.037.935.
  - Son çağrı pay dolmadan alındı, gerçek kullanımıyla payı aştırdı.
  - Uçuştaki çağrı `input_tokens` NULL olduğu için 0 sayılıyordu. Eşzamanlı işler aynı kalan payı görüyordu.
- **Tahmin.** İstem uzunluğu araç kullanan sağlayıcıda gerçeği göstermiyor. Canlı araştırma çağrıları istemden bağımsız olarak 9 bin–305 bin giriş belirteci kullandı.

## Karar
1. **Gateway'de pay denetimi (savunma derinliği; pulse denetimi kalır).** `execute`, çağrının sağlayıcı ailesi (yalnız `claude`, `openai`) için pulse'un kuralını uygular:
   - Limit beklemesi herkesi durdurur.
   - Günlük pay yalnız MENTIS'in kendi işini durdurur; kullanıcı komutu (`TASK-YAP-`) MENTIS payına takılmaz (ADR-116 korunur).
   - Pay doluysa:
     - çağrı gönderilmez ve **AUTHORIZED kalır** (sonlu duruma düşmez);
     - görev `PAUSED`'a alınır; süpürücü onu `READY`'ye döndürür; pulse pay açılana kadar almaz;
     - işçi aynı mantıksal anahtarla aynı çağrıya döner. İkinci deneme (`#2`) açılmaz, görev düşmez.
   - Denetim kaydı: `model.quota_hold`.
   - Yedek sağlayıcı da payı dolu bir aileye düşülmez.
2. **Rezervasyon.**
   - Gönderimde (`DISPATCHED`) `reserved_input_tokens` ve `dispatched_ms` yazılır. Değer, aynı sağlayıcının son 20 başarılı çağrısının **en büyüğüdür** (A.3'te üst çeyrekti; geri test aşağıda); geçmiş yoksa istem tahmini kullanılır.
   - Kayan 24 saat **gönderim anından** ölçülür (`COALESCE(dispatched_ms, created_ms)`, ifade dizini). A.3 sürümünde pencere oluşturulma anına bağlıydı: saatlerce bekletilip sonra gönderilen çağrı, gönderildiği anda pencereden düşmüş sayılıyordu (A.4 bulgusu; test eklendi).
   - `used_24h` her çağrıyı `COALESCE(gerçek, rezervasyon)` ile sayar:
     - başarılı çağrı gerçek değerle sayılır;
     - `FAILED` sayılmaz (gönderilmedi);
     - `UNKNOWN` rezervasyonla sayılır (gerçekleşmiş kabul edilir; ADR-098 ile aynı);
     - yanıtsız kalan rezervasyon 24 saatlik pencereden kendiliğinden çıkar.
3. **Sığma kuralı.**
   - MENTIS'in işi için kullanılan + bu çağrının rezervasyonu payı aşıyorsa çağrı bekletilir.
   - Pencerenin yeterince boşalacağı an hesaplanır ve `meta.model_hold:<aile>` olarak yazılır. Pulse o ana kadar aileye giden işi almaz; böylece al-bırak döngüsü olmaz.
   - Payı tek başına aşan çağrı, pencere boşken yapılabilir (pay kilitlenmez).
   - Bu kural ADR-116'nın "pay doldu" tanımını **sıkılaştırır**, gevşetmez: son çağrının payı aşması engellenir.
4. **Deney kullanımı merkezî defterde.**
   - `tools/deney_pay.py on-denetim` canlı defteri **salt-okuma** açar. Kalan pay deneyin ön kayıtlı tavanından küçükse çıkış 3. Göç öncesi defterde de çalışır. Bu yalnız bir ön bakıştır; ayırma yapmaz.
   - **Ayırma (A.4):** deney başlamadan `usage.reserve` kontrol değişikliği (R4, kullanıcı imzalı) canlı defterde tavanı kadar `RESERVED` satırı yazar. Kalan pay, değişikliğin tek yazma işleminde denetlenir: aynı anda başlayan iki deney aynı boşluğu kullanamaz. Ayırma en çok 24 saat açık kalır; kapanmazsa süresi + 24 saat sonra pencereden düşer.
   - `tools/deney_pay.py ozet --baslangic <ms>` deneyin kendi defterinden yalnız başlangıç sonrası çağrıların özetini üretir (canlı kopyadan türetilmiş evde kopyalanan geçmiş sayılmaz). Özet karması deney kimliğini değil **çağrıların kendisini** kapsar.
   - `usage.import` ayırması olan deneyde **aynı satırı** gerçek kullanımla `FINAL`'e çevirir (ayırma + gerçek iki kez sayılmaz). Kapanmış deney ikinci kez, aynı çağrılar başka kimlikle de içe aktarılamaz.
5. **Göç 0043.** `model_calls.reserved_input_tokens`, `model_calls.dispatched_ms`, pencere ifade dizini ve `experiment_usage` tablosu (RESERVED/FINAL) eklenir. Kayıt silinmez. Geri dönüş betiği ve prova: `docs/notlar/MBS-003A4-rapor.md` §4.
6. **Kullanıcı komutu istisnası korunur.** `TASK-YAP-` kimliği yalnız kullanıcının `mentis yap` komutunda üretilir (14 görev oluşturma yolu tarandı; işçi yüzeyinde görev oluşturma yöntemi yok). Ritim bu öneki taşıyan görev üretemez (savunma; test edildi).

## Şartname ve ADR karşılaştırması
| Karşılaştırılan | Sonuç |
|---|---|
| ADR-116 / ADR-117 | Pay değerleri değişmez. Kullanıcı komutu istisnası Gateway'de de aynen uygulanır (test edildi). |
| ADR-098 | Uyumlu. Gateway işi düşürmez, bekletir. Deneme sayacı artmaz (test edildi). |
| ADR-137 | Bu dal ADR-137 üstüne kuruldu. ADR-139 sayılacak bileşeni (yeni girdi / önbellek) değiştirmez; ADR-116'nın bugün saydığı `input_tokens`'ı korur. Sıra: 137 → 139. |
| ADR-126 | Uyumlu: abonelik kotası nakit sayılmaz. |
| I-02, I-03, I-23, I-24, I-26 | Etkilenmez: yetki genişlemez, veri sınıfı ve CHF rezervasyonu aynı yerde kalır. |
| Durum makinesi | Yeni durum yok. `RUNNING → PAUSED → READY` ve model çağrısının `AUTHORIZED` kalması mevcut geçişlerle yapılır. |

## Güvence sınırı (MBS-003A.4, ölçüldü)
Rezervasyon geçmişe dayalı bir **tahmindir; mutlak güvence değildir**. Araç kullanan sağlayıcıda tek çağrının girişi önceden bilinemez.
Canlı kopya üzerinde geri test (her başarılı çağrı, kendinden önceki son 20 çağrıyla tahmin edildi):

| Sağlayıcı | n | Üst çeyrek: aşan / en büyük aşım | Son 20'nin en büyüğü: aşan / en büyük aşım / medyan boşluk |
|---|---|---|---|
| claude_code_research | 340 | %25,3 / 236.418 | %7,9 / 127.125 / 115.622 |
| claude_code_cli | 77 | %29,9 / 44.976 | %9,1 / 28.859 / 32.880 |
| openai_codex_cli | 342 | %20,5 / 48.886 | %6,4 / 48.661 / 32.745 |

- Denetim ve gönderim aynı `BEGIN IMMEDIATE` işlemindedir; canlıda tek işçi vardır, uçuşta en çok bir çağrı bulunur. Bu yüzden payın aşımı **en çok bir çağrının tahmin hatası kadardır** (ölçülen en kötü: Claude araştırmada ~127 bin, payın ~%6'sı). "Aşım olmaz" denemez; "aşım sınırlıdır" denebilir.
- Gerçek sert sınır sağlayıcınındır (5 saatlik, haftalık ve kullanım limitleri). MENTIS onu yalnız tepkiyle görür (`model_pause`, ADR-098): canlıda 12–14.11 arasında 14 limit beklemesi kaydı var, sonuncusu 14.11 18:02. Aynı abonelik kullanıcının kendi Claude Code oturumlarınca da tüketilir; bu kullanım MENTIS defterinde görünmez.
- 13.11'de pay 2 M'e alındıktan sonra da (14.11) limit beklemesi oldu; payın sağlayıcı limitini önlediği kanıtlanmış değildir `[DOĞRULANACAK]`.

## Sonuçlar
- **Artı:**
  - alınmış görev ve yedek sağlayıcı pay denetimini atlayamaz;
  - eşzamanlı çağrılar aynı kalan payı paylaşamaz; aşım tek çağrının tahmin hatasıyla sınırlıdır;
  - deney kullanımı başlamadan ayrılır, görünür ve bir kez sayılır.
- **Eksi:**
  - Sığma kuralı, bekleme sırasında payın sonunda en çok bir rezervasyonluk boşluk bırakır (üst sınır tahmini; kenardaki gerçek boşluk ölçülmedi). Claude araştırmada rezervasyon medyanı 165 bin (%8), p90 251 bin, en çok 322 bin (%16).
  - Bekleme aile geneldir: kalan paya sığabilecek küçük bir çağrı da, bekleme kalkana kadar bekler.
  - Bekleme gerekçesi sürdükçe geçerlidir. Rezervasyon düşük kapanırsa, çağrı başarısız olursa ya da pay artırılırsa kendiliğinden kalkar (test edildi).
  - Canlı 17.11 kayıtlarının naif yeniden oynatımında 19 Claude çağrısının 16'sı, alındıkları anda bekletilirdi; sistem payın kenarında sürekli çalışıyor (kayan kullanım 1,83–2,0 M).
  - Bu sayı etkiyi abartır: bekletilen çağrı pencere boşalınca yapılır, iş kaybolmaz, yalnız ertelenir.
  - Gateway ve pulse aynı kuralı iki yerde uygular.
- **Değişmeyen:** pay değerleri, Guardian kuralları, CHF tavanı, veri sınıfı denetimi.

## MBS-004 eki (17.11.2026, ölçüldü)

### Aileler arası yedek sağlayıcı açığı (düzeltildi)
- **Önceki durum:** rezervasyon yalnız birincil sağlayıcının ailesinde denetleniyordu. Birincil ulaşılamayınca başka aileye düşülen yedek (ör. Codex → Claude) yalnız "pay tamamen dolu mu" denetiminden geçiyordu, yedeğin kendi rezervasyonunun sığıp sığmadığına bakılmıyordu.
- **Şimdi:** `ModelGateway._fallback_fits` yedeği, ailesinde kalan pay yedeğin kendi geçmişinden hesaplanan rezervasyona yetmiyorsa atlar.
- **Test:** `test_cross_family_fallback_is_skipped_when_its_share_cannot_fit_its_reservation`. Düzeltme kapatılınca test kalıyor (mutasyon denetimi).
- **Atlanan yedeğin sonucu:** yeni denetim yüzünden yedek atlanır ve başka seçenek kalmazsa çağrı bekletilmez, FAILED olur (gönderilmedi, sayılmaz). Görev olağan yeniden deneme yoluna girer.
- **Kalan küçük sapma:** yedeğe düşülen çağrı uçuştayken birincilin ailesinde sayılır; sonuç yazılınca doğru aileye geçer. İşçi tek süreç ve sıralı çalıştığı için etkisi en çok bir çağrının uçuş süresiyle sınırlı.

### Çökme, zaman aşımı, iptal, yeniden deneme
`test_process_crash_after_dispatch_keeps_the_reservation_counted_until_it_ages_out` ve önceki testler şunları gösteriyor:

| Durum | Sonuç | Sayım |
|---|---|---|
| Gönderimden sonra çökme | Yeniden başlatmada UNKNOWN olur | Rezervasyonla bir kez sayılır |
| Kurtarmayı tekrar çalıştırmak | İşlem yapmaz | Değişmez |
| Zaman aşımı | UNKNOWN (aynı yol) | Rezervasyonla sayılır |
| FAILED ve CANCELLED | Gönderilmedi | Sayılmaz |
| UNKNOWN'dan sonra yeni deneme | Ayrıca sayılır | Muhafazakâr: fazla sayılabilir, eksik sayılmaz |

Her durumda kayıt 24 saat sonra pencereden düşer.

### Görev türüne göre rezervasyon doğruluğu
Canlının salt-okuma kopyasında, son 20 çağrının en büyüğü kuralıyla ölçüldü. Sağlayıcı anahtarı ile sağlayıcı + tür anahtarı karşılaştırıldı:

| Sağlayıcı / tür | n | Aşım oranı | En büyük aşım | Boş (medyan) |
|---|---|---|---|---|
| claude_code_research / ventures_arastirma | 340 | %7,9 | 127.125 | 115.622 |
| openai_codex_cli / ventures_arastirma | 342 | %6,4 | 48.661 | 32.745 |
| claude_code_cli / core_profil | 54 | %13,0 → %9,4 (türe göre) | 28.859 | 37.358 → 35.087 |
| typesafe_jev / ventures_arastirma | 8.314 | %5,3 | 10.532 | 45 |

- Araştırma sağlayıcılarının her biri tek bir türde çalışıyor; türe göre anahtar orada hiçbir şey değiştirmiyor. Yalnız `claude_code_cli`'da küçük bir kazanç var.
- **Karar:** anahtar değiştirilmedi. Geçmiş en büyük aşım geleceğin üst sınırı değildir.

### Belirteç, maliyet ve hesap limiti ayrı muhasebelerdir
- **Belirteç payı:** bu ADR.
- **Para:** bütçe rezervasyonu (`budget.reserve` / `settle`); tahmin aşılırsa `model.cost_overrun` denetim kaydı düşer.
- **Hesap limiti:** sağlayıcının kendi "limit doldu" yanıtı (`model_pause`).
- **Sağlayıcı kesin üst sınırı:** başsız Claude Code ve Codex CLI aboneliklerinde çağrı başına kesin giriş belirteci üst sınırı yok `[DOĞRULANACAK]`. Bu yüzden sınır tahmine dayanır.

## MBS-005 eki (17.11.2026, ölçüldü)
- **Uçuştaki rezervasyonlar + yedeğe düşüş birlikte:** yedek ailesinin payı hesaplanırken uçuştaki (DISPATCHED) rezervasyonlar ve deney rezervasyonları aynı pencerede, her biri bir kez sayılır. Test sıralıdır (aynı anda açık kayıtları tohumlar); gerçek eşzamanlılığı sınamaz.
- **Atomiklik (koddan):** pay denetimi (`_quota_hold`), yedek seçimi (`_fallback_fits`) ve DISPATCHED + rezervasyon yazımı tek bir `BEGIN IMMEDIATE` işleminde (`kernel/gateways/model.py`, `execute` içinde `with tx`). SQLite yazma kilidi ikinci gönderimi birincinin commit'ine kadar bekletir; ikincisi birincinin rezervasyonunu görür. Çok süreçli yük testi yapılmadı `[DOĞRULANACAK]`. Test: iki uçuştaki 300 + deney 200 + yedeğin 600'lük rezervasyonu; pay 1300'de gönderilmez, 1400'de gönderilir. `_fallback_fits` devre dışı bırakılınca test kırılıyor (mutasyon denetimi).
- **127 bin tavan değildir:** geçmişteki en büyük aşım (`claude_code_research`, 127.125) bir ölçümdür, sınır değil. Karar her çağrıda o anki pencere, sağlayıcının kendi hesap limiti beklemesi (`model_pause:*`) ve uçuştaki rezervasyonlardan verilir. Aşım riski ADR-137'nin gerçek kullanım ölçümüyle izlenir.
- **Geri dönüş testi kalıcı oldu:** `tests/test_geri_donus_0043.py` geri dönüş betiğini yeni kodun yazdığı v43 veritabanında çalıştırır (dışa aktarım sayıları, üzerine yazmama, şema 42, diğer kayıtlar yerinde), sonra taban commit'in kodunu `git archive` ile geçici dizine açıp aynı veritabanını hatasız açtırır. Önceki hâli yalnız prova ağacındaydı ve mutlak yollara bağlıydı.
- Bütçe ve kota değerleri değişmedi.

## Kabul testleri (`tests/test_pay_denetimi.py`, 17 test + `tests/test_geri_donus_0043.py`; son birleşik provada (v10) ilgili 133 test, şartname ve lint geçti — v8'de 131, v3'te 128; MBS-003A.4'teki 153 daha geniş bir setti)
- Pay doluyken çağrı gönderilmez. Görev `PAUSED → READY` olur. Pay açılınca aynı çağrıyla tamamlanır; tek kayıt.
- Planında model adımı görünmeyen görevi pulse alır, Gateway yine göndermez.
- Birinci çağrı sağlayıcıdayken ikinci çağrı aynı boşluğu kullanamaz. Rezervasyon başka bağlantıdan görünür.
- Rezervasyon sağlayıcı geçmişinin en büyüğüdür. 24 saatten uzun bekletilip gönderilen çağrı gönderim anından sayılır.
- `FAILED` rezervasyonu bırakır, `UNKNOWN` tutar. Eski rezervasyon pencereden çıkar.
- Kullanıcı komutu dolu paydan geçer, gerçek limit beklemesinden geçmez.
- Abonelik dışı sağlayıcı (karar modeli) Claude payına takılmaz.
- Deney içe aktarma bir kez sayılır, ikinci kez ve aynı karmayla reddedilir, negatif değer reddedilir, pencereden çıkar.
- İki deney aynı anda ayırma ister: ikincisi reddedilir. Kapanış aynı satırı günceller; aynı çağrılar başka kimlikle reddedilir; başlangıç öncesi (kopyalanmış) çağrılar sayılmaz; kapanmayan ayırma süresi + 24 saat sonra düşer.
- Ritim `TASK-YAP-` önekiyle görev üretemez.
- Ön denetim salt-okuma çalışır: dosya baytı değişmez; göç öncesi defterde de çalışır; tavan aşılınca çıkış kodu 3.
- İşçi bekletilen çağrıda deneme #2'yi açmaz, görevi düşürmez.
- Aynı bekleme döneminde yeniden tutulan çağrı denetim kaydına bir kez yazılır.
- AUTHORIZED bekleyen çağrı `tick()` ile süre aşımına düşmez.
- **Ayrı süreçli uçtan uca test (mentisd + işçi):**
  - birinci model adımı yapılır, sonra pay dolar;
  - ikinci adım (birincinin çıktısını taşır) Gateway'de tutulur;
  - pay açılınca aynı çağrı ve aynı girdi kimliğiyle tamamlanır;
  - deneme #2 açılmaz;
  - üç tekrar kararlı.

## Açık kalan
- Rezervasyon parametresi (son 20, en büyük) geri teste dayalı bir seçimdir, ileriye dönük doğrulanmadı `[DOĞRULANACAK]`. Haftalık gözlemle yeniden ayarlanmalıdır.
- Kaynak raporunda (Mission Control) "canlı" ve "deney" kullanımının ayrı gösterilmesi uygulanmadı.
- Deneylerin `deney_pay.py`'yi gerçekten çağırması, deney çalıştırıcısının sorumluluğundadır. Ayrı evde çalışan kod bunu atlarsa engellenemez; kayıt dışı kalır. Bu yüzden deney raporuna içe aktarma kimliği zorunlu yazılmalıdır.
