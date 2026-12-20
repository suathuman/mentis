# ADR-149 — Çalışma anında araç kataloğu ve MENTIS'in kendi araç seçimi

**Durum:** ÖNERİ (v21, adim/v21-arac). Canlıya geçiş ve kapsam kullanıcıda.

## Bağlam
Kullanıcının kabul testi: MENTIS kendi ritmiyle gerçek bir ihtiyaç bulur, **aracı kendisi seçer**, kullanır, sonucu doğrular, hafızaya yazar ve
bundan yeni bir karar ya da uygulama işi üretir. 19.11.2026 canlı izleme (salt-okuma): `actions` 0 satır, hiçbir araç hiç kullanılmamış. Kırılmalar:

- **B1** Ritmin ticari görevi yalnız `run_actor` etkisi istiyordu; imzalı ücretsiz kaynağın `fetch` adımı Fetch Gateway'de `no_effect` ile düşerdi.
- **B2** Yönlendirici yalnız iddianın kaynak bağlantısına bakıyordu; `api.read_query` (OSV/TED/USAspending), Crossref ve Frankfurter bir İHTİYAÇTAN seçilemiyordu.
- **B3** İhtiyaç sayacı yalnız `model_okuma` yolunu sayıyordu; Apify hazırken yol `apify` döndüğü için ihtiyaç hiç doğmuyordu.
- **B4** Yetenek keşfi adayları yalnız kaydediyordu; karar ya da iş doğmuyordu.
- **B5** Araç sonuçları kaynaklı hafızaya (`memory_records`) yazılmıyordu.

## Karar
Claude Code seçim **mekanizmasını** yazar; seçimi çalışma anında **MENTIS** yapar. Kodda "iddia türü → uç nokta" tablosu YOKTUR.

1. **Katalog** (`domains/core/tool_choice.py: catalog(conn, now_ms)`) kayıtlardan türetilir:
   - kayıtlı araç manifesti (yalnız `READ`, en çok `PUBLIC`, bağdaştırıcısı olan) × etkin, süresi geçerli izin (sağlayıcı, eylem, tek tek sayılmış hedefler; joker hedef sayılmaz);
   - onaylı ve Fetch Gateway kuralına göre kullanılabilir kaynaklar × geçerli `fetch` izni.

   Katalog bir süzgeçtir, yetki değildir. İzin kimliği ve hesap modele gitmez.
2. **Seçim** yeni bir iş adımıdır (`arac_secimi`): planlama modeli (Codex, VENTURES PUBLIC izni) kataloğu VERİ olarak görür ve her iddia için katı
   JSON döndürür: `{claim_id, arac | "yok", params, gerekce}`. "yok" geçerli cevaptır: çağrı yapılmaz.
3. **Kod denetimi** (`tool_choice.validate`): araç katalogda olmalı; parametre bağdaştırıcı şemasına (`public_api.check`, adaptör `validate`) ve kaynak
   sınırına (Fetch Gateway'in kendi adres kuralı) uymalı; serbest metin yaprakları YALNIZ iddianın kamuya açık alanlarından, hizmet tanımından ve aracın
   katalogdaki belgesinden gelen sözcüklerle kurulmalı; iç kayıt işareti, kişisel veri ve kimlik bilgisi kalıbı reddedilir; veri çıkış denetimi
   (`guardian_egress`) uygulanır. Teklif edilen adaylar, seçim, gerekçe ve başlatan (`rhythm:...`) `tool.selection` denetim kaydına yazılır.
4. **Yürütme** sonraki adımdadır (`arac_kullanimi`, bir sonraki ritim dönemi): seçim taze katalogla yeniden denetlenir (izin arada bitebilir);
   `api.read_query`/`apify.run_actor` Action Gateway'den, kaynak Fetch Gateway'den geçer. Görev yalnız planın kullandığı etkiyi ister (`plan_effects`).
   Guardian, risk kuralları, ilk kez kullanılan hedef, onay profili ve izin kayıtları DEĞİŞMEDİ.
5. **Doğrulama → hafıza → sonraki iş:** model yalnız araç çıktısından birebir alıntı seçer; kod alıntıyı çıktıda arar. Doğrulanan iddia
   `Memory.remember` ile `SOURCE_CLAIM`, kaynak = alıntının geçtiği araç çıktısı öğesi, sınıf PUBLIC olarak yazılır. Ritim aktörüyle bir sonraki
   karar yazılır; kanıt hükmü ilerlediyse (ör. DEVAM) sıradaki A kalemi açılır.
6. **İhtiyaç (B3):** yönlendirici bağlantısız iddiaya `arac_yok` der; sayfa aracı hiçbir sayfa açamadıysa yol `ulasilamadi` işaretlenir.
   `tool_needs` iddia başına bir kez sayar. Katalog boş değilse ritim bu ihtiyaçtan tek bir `arac_secimi` kalemi açar.
7. **B4:** değerlendirmeden geçen MCP Registry adayı karar + B sınıfı geliştirici kalemi (bağdaştırıcı TASLAĞI) olur. Kurulum, manifest, izin yok.
   Kalemin odak kökeni olmadığından otonom mühendislik ritmi onu kendiliğinden seçmez.

## Bağımsız gözden geçirme sonrası (20.11.2026)
- **Alıntı iddiaya bağlıdır:** bir iddianın alıntısı yalnız O iddia için seçilen aracın çıktısında aranır (plan anahtarı `arac-<iddia>`), ve alıntı
  iddianın öznesini (iddia metnindeki özel ad / kaynak alan adı) anmalıdır. Özne türetilemezse iddia doğrulanmış sayılmaz.
- **Araç çıktısı yoksa doğrulama yok:** geçit reddi ya da okuma hatası "geçici" sayılır; iddia bir gün sonra yeniden seçilebilir.
- **Parametre denetimi sıkılaştı:** her harf/rakam belirteci (ad ve değer; uzunluk sınırı yok) sözlükte olmalı; 5+ basamaklı sayı iddianın kamu metninde
  birebir geçmeli ya da geçerli YYYYMMDD olmalı; Fetch sorgu parametre adı kaynağın belgelenmiş listesinde olmalı (`FETCH_DOCS`, [DOĞRULANACAK]).
  İddia metni sözlüğe girmeden önce veri çıkış denetiminden geçer.
- **Takılı kalem yok:** engelli seçim kalemi bir gün sonra kapanır ve iddiaları yeniden seçilebilir; yalnız gerçek hüküm (yok, ret, denendi) kalıcı kapsar.
- **Yeniden deneme ödemez:** başarısız denemede başarıyla biten okuma eylemi ve içe alınmış öğesi varsa eylem tekrarlanmaz; model önceki öğeyi kullanır.
- Başarılı eylemin içe alınmış öğesi yoksa `tool.result_unlinked` denetim kaydı yazılır; hafıza kaydı kaynak gösteremeyeceği için yazılmaz.

## Kullanıcı onayı gereken kapsam
- Ritmin ürettiği ticari görev artık planında `api.read_query` varsa `read_query` etkisini ister. Bu, yalnız imzalı `PERM-VENTURES-API-OKUMA`
  kapsamında (4 uç nokta, PUBLIC, CHF 0) yürür. Canlıya geçiş kullanıcı kararıdır.
- Kontrol sürecinin `action.result_item` yöntemi `api.read_query` sonucunu da (yalnız `<home>/api/veri`) güvenilmeyen öğe olarak içe alır.

## Sınır
`built` + `functional` (sahte saat, sahte model, sahte ağ ile uçtan uca test). `reliable` ve `value_verified` değil. Canlıda açık A kalemi olmadığı
ve iki ticari girişim durdurulmuş olduğu için zincir ancak yeni bir uygun odak kaydından sonra başlayabilir.

## Ek (20.11.2026, üç bağımsız inceleme sonrası)
- Alıntı yalnız o iddia için seçilen aracın BU koşudaki çıktısında aranır ve iddianın öznesini anmalıdır. Özne: iddiadaki ayırt edici adlar, ardışık büyük harfli adların bitişik biçimi ("Competitor X" → competitorx) ve kaynak alan adının kayıtlı etiketi (co.uk gibi ikinci düzey ekler atlanır). Para birimi, ülke ve genel sözcükler özne olamaz.
- İstisna: seçilen araç iddianın kendi kaynak alan adındaki sayfayı açtıysa (rakibin kendi fiyat sayfası) sayfanın öznesi iddianın öznesidir; marka adı alıntıda geçmeyebilir.
- Parametre veri çıkışı: her belirteç sözlükte; sayılar iddiada birebir geçmeli (değilse ≤2 basamak, toplam ≤4); görünmez biçim karakterleri (Unicode Cf) reddedilir; adres parçası (#) reddedilir.
- Bilinen sınır: sözlükteki sözcüklerin sırası ya da iddiadaki sayılar arasından seçim, belirteç kuralıyla kapanmayan dar bir örtük kanal bırakır (deneme başına en çok 4 serbest rakam, iddia başına 3 deneme). Parametre değerleri yalnız kamu iddiası ve aracın belgesinden kurulur.
