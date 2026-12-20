> MENTIS Şartnamesi v1.1 · Bölüm 26 · [Dizin](../README.md) · [Çalışma protokolü](../CLAUDE.md)

# 26. Uçtan uca çelişki kontrolü — mimarinin kırılmaması gereken değişmezleri

| INV | Değişmez koşul | İlgili alanlar | Test kapısı |
|---|---|---|---|
| I-01 | Kullanıcı hedefi ve korunmuş öncelik ajan tarafından sessizce değiştirilemez | Goal, CORE, Evolution | G39 |
| I-02 | İzin dışı gerçek dış işlem uygulanamaz | Guardian, Tool Layer, worker | G04, G05 |
| I-03 | Ajan/alt ajan yetkisini kendi kendine artıramaz | Guardian, Orchestrator | G04 |
| I-04 | Her görevin belirli anda tek kanonik yazma otoritesi vardır | Pulse, Runtime | G02, G08 |
| I-05 | Tek mantıksal eylem ağ hatasıyla yanlışlıkla iki dış yan etki doğurmaz | Gateway, Finance, Sales | G03, G27 |
| I-06 | Görev tamamlanması model beyanına değil kanıta dayanır | Task, Evidence, Evaluation | G01, G21, G26 |
| I-07 | Her önemli iddianın kaynak, zaman ve tür kaydı vardır | Memory, Discovery, Cognition | G10, G11, G23 |
| I-08 | Güvenilmeyen içerik yetkili talimata dönüşmez | Memory, Agent, Tool | G13, G14 |
| I-09 | CORE/müşteri verisi yetkisiz tenant/amaç için kullanılmaz | Memory, Guardian, VENTURES | G09, G42 |
| I-10 | Bütçe, eş zamanlı rezerve edilebilir ama kontrolsüz aşılamaz | Guardian, Portfolio, Tools | G06, G29 |
| I-11 | Olaylar tekrar gelse bile finansal etki iki kez sayılmaz | Event, Finance | G07, G27 |
| I-12 | Finansal tahmin gerçek kâr, fatura veya tahsilat gibi gösterilmez | VENTURES, Finance, UI | G28 |
| I-13 | VENTURES büyümesi protected CORE'u kaynak açısından aç bırakmaz | Portfolio, CORE | G30, G39 |
| I-14 | Evolution geri alınamaz kritik güvenlik değişikliğini kendi onaylamaz | Evolution, Guardian | G19, G20 |
| I-15 | Yeni üçüncü taraf depo/araç otomatik üretime alınmaz | Capability, GitHub | G14 |
| I-16 | Mac kapalıyken yerel-only iş bulutta yapılmış gibi gösterilmez | Runtime, Pulse, UI | G08, G31 |
| I-17 | Yedekten restore, silinmiş veriyi kontrolsüz canlandırmaz | Memory, Backup | G12, G35 |
| I-18 | Mission Control UI gerçek kanonik durumu gösterir veya belirsizliği işaretler | UI, Telemetry | G31 |
| I-19 | MENTIS 7/24 farkındalık iddiasıyla sürekli gerekçesiz kayıt/maliyet yaratmaz | Discovery, CORE, Privacy | G16, G22 |
| I-20 | Her önemli teknoloji kararı kanıt ve rollback ile açıklanabilir | ADR, Benchmark, Release | G01, G20, G36 |
| I-21 | Acil durdurma her zaman erişilebilirdir ve hiçbir işe yeni yetki vermez | Guardian, UI, CLI, Companion | G34, G43 |
| I-22 | İletişim izni ve geçerli ülke/kanal politikası doğrulanmadan dış iletişim gönderilmez | VENTURES Sales, Guardian | G24, G38 |
| I-23 | Risk sınıfını yalnızca Guardian türetir; ajan beyanı yetkilendirmede kullanılmaz | Guardian, Capability | G41 |
| I-24 | Veri, sınıfına izin verilmeyen sağlayıcıya veya hedefe çıkmaz (model çağrıları dahil) | Gateways, Model Router, Memory | G17, G18, G42 |
| I-25 | Tüzel kişi adına bağlayıcı işlem, yetkili temsilcinin kayıtlı onayı olmadan yapılmaz | Guardian, VENTURES, Finance | G45 |
| I-26 | Aylık toplam harcama kök üst sınırını (ADR-032) aşamaz | Budget Governor, Finance | G06 |
| I-27 | Teslim edilebilirliği doğrulanmamış iş kesin vaatle teklif edilmez | VENTURES, Capability Factory | G25 |
| I-28 | R3+ onay, kimliği doğrulanmış kullanıcıya ve işlemin tam parametre özetine bağlıdır | Guardian, UI, Voice | G33, G43 |

**I-28 uygulama notu (ADR-058, kullanıcı kararı 11.11.2026):** özerk onay kipinde "kimliği doğrulanmış kullanıcı" MENTIS'in çalıştığı macOS oturumunun sahibidir; ayrıca yeniden kimlik doğrulama istenmez. İşlemin tam parametre özetine bağlılık değişmez.

I-21–I-28 v1.1'de eklenmiştir. Kapı sütunu `docs/23-test-kapilari.md` tablosundan üretilir; her değişmezin en az bir kapısı vardır. v1.0'da 15 kapı hiçbir değişmeze bağlı değildi; kalan bağsız kapılar orada açıkça "kalite kapısı" olarak işaretlidir.

## 26.1. Varsayımsal bütünsel test: müşteri ve faaliyette kâr

1. VENTURES izinli açık proje talebini `Source` ve `Signal` olarak bulur.
2. `Opportunity` şirket eşleştirme/kanıt/niyet kaydı oluşur; Contact Enrichment yalnızca gerekli ve izinliyse devreye girer.
3. Cognition/Simulator talep, alternatif, fiyat ve teslimat maliyeti taslağı üretir; bunlar *tahmin* kalır.
4. Capability Factory işin yapılabilirliğini ve mevcut becerilerini test eder.
5. Orchestrator `Offer` ve `Sales` görevini bağımlılıklara ayırır; Pulse kalıcı işletir.
6. Guardian ülke, kişisel veri, kanal, iletişim/taahhüt, harcama ve müşteri hesabını kontrol eder.
7. Sales gerçek işlemi Action Gateway üzerinden uygular; sağlayıcı sonucuyla `proposal.sent` doğrulanır. Şirketi bağlayan adımlar yetkili temsilci onayını bekler (§5.14).
8. Müşteri kabul ederse sözleşme/teslimat yetkileri kontrol edilir; delivery test ve kabul süreci çalışır.
9. Finance Ledger fatura, ödeme, komisyon, gider, iade ve tahsilatı doğrular; faaliyet kârını muhasebe politikasına göre hesaplar.
10. Evolution gerçek talep/CAC/fiyat/teslimat/kâr tahminini sonuçlarla karşılaştırır; yöntemini kontrollü iyileştirir.
11. Memory yalnızca kaynaklı olay ve izinli öğrenimi saklar; müşteri özel verisi başkasına aktarılmaz.
12. Mission Control müşteri, karar, görev, maliyet, kâr ve riskleri gerçek kaynaklarıyla gösterir.
13. PORTFOLIO yeni benzer müşteri veya ürünleşme fırsatını değerlendirir; rezerv ve protected CORE'u korur.

**Bu senaryoda başarı:** “teklif hazırlandı” değil, kaliteli teslimat ve muhasebe kaynaklarında doğrulanmış faaliyet kârı; satış yoksa açık başarısız deney ve öğrenme.

## 26.2. Varsayımsal bütünsel test: kişisel hedef ve Evolution

1. Kullanıcı CORE projesi belirler, önceki kararlar bağlanır.
2. MENTIS araştırır, doğru geçmiş kaynakları getirir, plan ve bağımlılıkları çıkarır.
3. Pulse işleri uygun Mac/cloud ortamlarında kaydeder; gereken Guardian onayları alınır.
4. Proje sırasında Mac kapanır; local-only görev checkpoint ile bekler, bulut-uygun bağımsız iş yetkili kapsamda devam edebilir.
5. Mac açıldığında güncel otorite kontrol edilir; çift dosya değişikliği yoktur.
6. Evaluator testleri doğrular, kullanıcı kabulü gereken yerde ister.
7. Memory sonuç ve yanlış kararları kaynaklı saklar.
8. Evolution bir araştırma veya geliştirme yöntemini test eder; başarılıysa sınırlı uygular, başarısızsa geri alır.
9. VENTURES başka kaynaklarda paralel ilerleyebilir, ancak protected CORE kaynağını tüketemez.
