> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-068: Her görev kayıtlı, etkin ve aynı alandaki bir kullanıcı hedefine bağlıdır

**Durum:** KARAR — 11 Kasım 2026. Kullanıcı talimatı: "ideallere göre devam et; projenin amaçları hep sürsün." Uyum denetiminin (değerlendirme §4.12) S1 ve S2 bulgularının düzeltmesidir.

## Bağlam
Gerçek kurulumdaki 25 görevin tamamı, hedef kaydında bulunmayan iki etikete (`GOAL-CORE-DEMO`, `GOAL-VENTURES-KESIF`) bağlıydı. Kayıtlı tek hedefe (`GOAL-VENTURES-PROFIT`) bağlı görev yoktu. Görev oluşturma, hedefin varlığını denetlemiyordu. Sonuç: "bu iş hangi amaca hizmet ediyor" sorusunun kayıtlardan yanıtı yoktu; alan bazlı harcama ve tahsis de ölçülemiyordu.

## Karar
1. **Kural.** Görev, hedef kaydında bulunan, durumu `ACTIVE` olan ve alanı görevin alanıyla aynı olan bir hedefe bağlı değilse oluşturulmaz. Red, denetim kaydına yazılır.
2. **Hedef kaydı kullanıcınındır (I-01).** Hedef yalnızca imzalı kontrol düzlemi değişikliğiyle (`goal.register`) yazılır. Sürüm geriye gidemez; kayıtlı hedefin alanı değiştirilemez. Komut: `mentis goal add <dosya>`, `mentis goal list`.
3. **Üç alan, üç hedef.** Amaç cümleleri §1.2'deki [KARAR] metnidir; yeni bir amaç uydurulmadı.
   - `GOAL-CORE` — kişisel hedef, plan, proje ve izinli hesapların yönetimi.
   - `GOAL-VENTURES-PROFIT` — doğrulanmış faaliyet kârı (kurulumdan beri kayıtlı; CHF 2.000 / 5.000 hedefleri burada).
   - `GOAL-EVOLUTION` — ölçülmüş iyileşme.
4. **Taşıma.** Profil, strateji, teklif taslağı ve hızlı komut görevleri `GOAL-CORE`'a; keşif görevleri `GOAL-VENTURES-PROFIT`'e bağlanır. İzinler aynı sınır ve sürelerle, yalnızca hedef kapsamı değişerek yeni sürüme geçer; eski sürümler kendiliğinden iptal olur. Eski görev kayıtları değiştirilmez: `mentis goal list` onları "KAYITSIZ (eski kayıt)" olarak gösterir.

## Bilerek açık bırakılanlar
- **Korunmuşluk ve öncelik (`O-25`).** Üç hedefte de `PENDING_USER_CONFIRMATION`. Kullanıcı söylemeden hiçbir hedef "korunmuş" yapılmadı.
- **Teslimat ve EVOLUTION ölçüm şablonları** hâlâ eski etiketi taşıyor ve bu kuralla artık **çalışmaz**. Doğru yerleri VENTURES ve EVOLUTION'dır; taşınmaları o alanlarda model izni ister. İzin vermek ayrı bir adımdır.
- **Strateji ve teklif taslağı CORE'da kalır.** Kullanıcının profilini (CORE verisi) okurlar; VENTURES görevinin CORE verisini kullanması açık bir alanlar arası izin ister (I-09). O izin tasarlanmadı.
- **Alan bazlı bütçe ve tahsis (S2).** Hâlâ tek kök bütçe var. Hedefler kayıtlı olduğu için artık alan bazlı rapor üretilebilir; alt sınırlar kullanıcı kararıdır (`O-05`).
- Proje etiketi `PRJ-DEMO` duruyor; proje kaydı ayrı bir düzeltmedir.

## Geri dönüş
Kural tek noktadadır (`kernel/pulse`, görev oluşturma). Hedef kaydı sürümlüdür; bir hedef `PAUSED` yapılarak o alandaki yeni görevler durdurulabilir.

## Kapanma kanıtı
`tests/test_G02_pulse_unit.py` (kural ve hedef kaydı), `tests/test_yap.py` (şablonların ve izinlerin kayıtlı hedefi göstermesi); gerçek kurulumda hedef listesi ve taşınmış izinlerle bir emir: [değerlendirme](../hedef-degerlendirme.md).
