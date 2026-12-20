> MENTIS Şartnamesi v1.1 · Bölüm 24 · [Dizin](../README.md) · [Çalışma protokolü](../CLAUDE.md)

# 24. Aşamalı uygulama yol haritası — Claude Code için

## 24.1. Planlama ile gerçek uygulamayı ayır

Bu set **tüm hedef mimariyi** tanımlar; tüm özelliklerin aynı anda yapılmasını emretmez. İnşa sırası kararı (ADR-031): **CORE ve VENTURES, ikisi de çok ince birer uçtan uca dilimle birlikte** çalışır hâle gelir; EVOLUTION ilk günden ölçüm altyapısı olarak eşlik eder. 3D Universe, bulut worker'lar, geniş connector seti, büyük arşiv ve gelişmiş simülatör olmadan da ilk güvenli doğrulama başlar.

Kapı sütunu `docs/23-test-kapilari.md` tablosundan **otomatik üretilir**; bir kapının ilk kez geçilmesi gereken faz orada tek kaynaktır.

| Faz | İçerik | İlk kez geçilecek kapılar |
|---|---|---|
| 0. Kararlar ve envanter | Faz 0 karar listesi (§24.6); gider envanteri; the operating company hesap/yetki doğrulaması; ADR-035–044 onayı; M4 Air profil ölçümü | — (karar ve ölçüm fazı) |
| 1. Yürüyen iskelet (Mac-tek) | Sözleşme şemaları; mini Guardian (PDP + Action Gateway + risk türetme); mini Pulse; bütçe kök sınırı; audit; kimlik doğrulama ve onay imzası; anahtarlar ve yedek; komut satırı stop; görev/onay/durum gösteren basit 2D ekran | G01, G02, G03, G04, G06, G07, G31, G34, G35, G36, G41, G43, G44 |
| 2. İki ince dilim + ölçüm | **CORE dilimi** ve **VENTURES dilimi** paralel (§24.2); asgari Memory (karar günlüğü + tam metin); asgari Source Registry ve tek resmî kaynak; Model ve Fetch Gateway; EVOLUTION temel ölçüm koşumu | G09, G10, G11, G12, G13, G14, G15, G16, G17, G19, G21, G23, G24, G25, G37, G38, G39, G42 |
| 3. İlk gerçek ticari döngü | Guardian onaylı gerçek teklif gönderimi; ücretli pilot; teslimat ve kabul; the operating company üzerinden fatura, tahsilat ve mutabakat; ilk champion/challenger deneyi | G18, G20, G22, G26, G27, G28, G29, G40, G45 |
| 4. Bulut sürekliliği | Kontrol düğümü (§19.7 Aşama B); bulut worker'lar; görev devri; Companion; olay öğrenme döngüsü | G05, G08 |
| 5. Ticari ve beceri ölçeği | Ürünleştirilmiş teklifler; müşteri başarısı; kaynak keşfinin genişlemesi; yeniden kullanılabilir beceriler; girişim portföyü | G30 |
| 6. İleri Cognition/Evolution | Model benchmark'ları; simülatör kalibrasyonu; sürümlü beceriler; canary otomasyonu | Yeni kapı yok; önceki kapılar yeniden koşulur |
| 7. Mission Control Universe ve ses | Gerçek veriye bağlı 3D graf; güçlü 2D çalışma alanları; "Hey MENTIS" | G32, G33 |
| 8. Genişleme ve dayanıklılık | Çoklu iş modeli/pazar; sağlayıcı yedekliliği; ileri bulut ölçeği | Tüm kapılar yeniden koşulur |

Bir kapı ilk fazında geçildikten sonra regresyon setine girer ve sonraki her fazda yeniden koşulur. Fazlar düz bir çizgi değildir; ama **bir fazın kapıları geçilmeden o fazın özelliği "çalışıyor" diye raporlanmaz**.

## 24.2. İlk ince dilimler (Faz 2)

"İnce" şu demektir: tek senaryo, tek kaynak, tek araç, elle seçilmiş veri; ama gerçek Guardian, gerçek Pulse ve gerçek kanıt kaydı.

**CORE dilimi:** Kullanıcı hedefi → geçmiş kararı bul → araştır → güvenli yerel proje dosyası değişikliği → bağımsız test → checkpoint/restart → doğru sonuç ve kullanıcı kabulü.

**VENTURES dilimi:** Tek resmî/izinli açık talep kaynağı → şirket tekilleştirme ve niyet kanıtı → teknik yapılabilirlik kontrolü → teklif taslağı → Guardian dış iletişim kapısında **durur** (gerçek gönderim Faz 3). Satış gerçekleşmezse deney ve öğrenme sonucu yine açıkça kaydedilir; sahte kazanç yok.

**EVOLUTION ölçümü:** Aynı araştırma görevini iki farklı yöntemle çalıştır → ayrı tutulan test seti → kalite/maliyet farkı kaydı. Canary ve rollback Faz 3'te.

## 24.3. Claude Code çalışma protokolü

Kısa ve bağlayıcı sürümü kök dizindeki `CLAUDE.md`'dir. Özeti:

1. `CLAUDE.md`'yi oku; görevin dokunduğu modülün dosyasını `docs/`'tan aç. Setin tamamını her oturumda okuma.
2. Dokunulmazlar: `docs/02` ADR tablosundaki karar cümleleri, `docs/26` değişmezleri, §1.3 ticari hedef sayıları.
3. Sözleşme değişikliği önce `contracts/`'ta yapılır; `tools/check_spec.py` geçmeden kod yazılmaz.
4. ADR kaydı olmadan temel mimari değişiklik yapma; [ADAY] alanlarında benchmark karşılaştırması hazırla.
5. Önce küçük uçtan uca akış; yalnızca özellik başlığı tamamlamaya çalışma.
6. Her ajan/worker için izinli klasör, dış alan adı, araç, token ve bütçe sınırı uygula.
7. Git worktree/branch, commit ve test çıktısı; özel arşivi veya API anahtarını prompt'a/log'a alma.
8. İlerleme raporunda `built / functional / reliable / value_verified` ayrımı yap; yapılmayanı açık yaz.
9. Testten geçmeyen depo kodunu çekirdeğe alma.
10. Güvenlik, para, dış iletişim ve üretim değişikliğinde önce Guardian ve gerçek kullanıcı kapsamını kontrol et.
11. Evre sonu kısa rapor: CORE katkısı, VENTURES potansiyeli ve gerçek finansı, Evolution doğrulaması, maliyet (ADR-032 sınırına göre), güvenlik, başarısız deneyler.
12. Bu setle çelişen yeni bilgiyi sessizce düzeltme; `docs/25`'e açık karar veya ADR önerisi olarak yaz.
13. Hatalı değişiklik veya yanlış değerlendirmede: bağımsız test, sürümlü geri dönüş ve gerçek olay kaydı (§20.3).

## 24.4. İlk mühendislik artefaktları (Faz 1)

Adım adım liste ve "bitti" tanımı: [Faz 1 iş planı](faz-1-is-plani.md); kapı senaryoları: [Faz 1 senaryoları](faz-1-senaryolari.md). Sonraki fazlar: [Faz 2](faz-2-is-plani.md), [Faz 3](faz-3-is-plani.md). Claude Code'a verilecek ilk mesaj: [`BASLANGIC.md`](../BASLANGIC.md).

- `contracts/schemas/` altındaki başlangıç şemaları, `contracts/examples/` (geçerli) ve `contracts/fixtures/invalid/` (reddedilmesi gereken) kod tarafında doğrulanır; şemalar ihtiyaç oldukça derinleştirilir.
- Guardian: asgari yetki testleri, risk türetme kural tablosu, mock Action Gateway.
- Pulse: kalıcı kuyruk, checkpoint/restart ve çift eylem test düzeneği.
- Bütçe kök sınırı ve atomik rezervasyon.
- Onay imzası ve kurtarma anahtarı tatbikatı.
- Görev, onay ve durum gösteren basit 2D ekran; `mentis stop` komutu.

Faz 2 artefaktları: `Source`, `Capability`, `Opportunity` ve `FinanceEvent` şemaları; Source Registry ve ilk resmî açık talep adaptörü (izin ve resmî uç nokta doğrulandıktan sonra); Memory kaynak/zaman/çelişki fixture'ları; CORE örnek proje worktree'si; VENTURES `opportunity → feasibility → draft proposal` hattı; sentetik fatura ve webhook mutabakat testleri (gerçek sağlayıcı erişimi onaylanmadıkça sandbox); Evolution temel/aday benchmark koşucusu.

## 24.5. Zaman kutusu ve kapsam kısma sırası [TASARIM]

v1.0'da efor ve takvim yoktu; platform inşası ticari saati süresiz erteleyebilirdi. Kural:

- Her faz başlamadan önce bir **zaman kutusu** alır (`O-33`; değeri kullanıcı belirler, uydurulmaz).
- Geliştirme başlangıç tarihi kaydedilir. Gün 0 (`O-02`) bu tarihten sonra `O-37`'de belirlenen süre içinde gerçekleşmezse **zorunlu gözden geçirme** yapılır: kapsam kısılır veya hedef takvimi kullanıcıyla yeniden bağlanır. Hedef sessizce düşürülmez.
- Zaman kutusu aşılırsa şu sırayla kapsam kısılır (güvenlik kapıları asla kısılmaz):
  1. Görsel cila ve 3D ile ilgili her şey.
  2. İkinci ve sonraki kaynak/connector'lar.
  3. Semantik/vektör arama (tam metin kalır).
  4. Çoklu model yönlendirme (tek izinli model kalır).
  5. Proaktif öneriler.
  6. EVOLUTION'da otomasyon (elle karşılaştırma kalır).
- **Kısılamayanlar:** Guardian yetkilendirme, risk türetme, idempotency, bütçe kök sınırı, onay imzası, acil durdurma, yedek/geri yükleme.

## 24.6. Faz 0 karar listesi

Faz 1 kodu yazılmadan önce kapanması gerekenler:

| # | Karar | Kim | Bağlantı |
|---|---|---|---|
| 1 | ADR-035–044 tasarım önerilerinin onayı veya düzeltilmesi | Kullanıcı | `O-32` |
| 2 | Mevcut aboneliklerin tutarı ve CHF 300 içindeki payı | Kullanıcı | `O-29` |
| 3 | the operating company: şirket statüsü, banka/ödeme hesabı erişimi, yetki devri | Kullanıcı + yetkili temsilci | `O-30` |
| 4 | Faz zaman kutuları ve Gün 0 gecikme sınırı | Kullanıcı | `O-33`, `O-37` |
| 5 | Harcama, alıcı sayısı ve transfer eşikleri | Kullanıcı | `O-05` |
| 6 | Korunmuş CORE hedefleri | Kullanıcı | `O-25` |
| 7 | Model sağlayıcılarına gidebilecek veri sınıfları | Kullanıcı | `O-17` |
| 8 | M4 Air RAM/disk/termal profil ölçümü | Ölçüm | `O-15` |
| 9 | Durable workflow seçimi: hafif Pulse mı, hazır motor mu | Benchmark | `O-09` |
| 10 | Hedef metriğinin dönemi ve Gün 0 olayı | Kullanıcı | `O-01`, `O-02` |

Kapanmayan madde, bağlı olduğu özelliği kilitler; güvenli dahili prototipler sürdürülebilir.
