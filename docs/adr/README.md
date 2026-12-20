# ADR dizini

ADR-001–030: v1.0 kararları; tek satırlık kayıtları `../02-karar-envanteri.md` tablosundadır, ayrıntılı dosyaları yazılmamıştır.

| ADR | Başlık | Durum |
|---|---|---|
| [ADR-031](ADR-031-insa-sirasi-ince-dilimler.md) | İnşa sırası: CORE ve VENTURES ince dilimlerle birlikte | KARAR |
| [ADR-032](ADR-032-toplam-harcama-ust-siniri.md) | Aylık CHF 0–300 her şey dahil toplam harcama üst sınırı | KARAR |
| ADR-033 (private) | İlk sözleşme ve fatura tarafı the operating company | KARAR |
| [ADR-034](ADR-034-bolunmus-belge-seti.md) | Şartname bölünmüş belge seti olarak tutulur | KARAR |
| [ADR-035](ADR-035-kontrol-duzlemi-topolojisi.md) | Kontrol düzlemi aşamalı: Mac-tek, sonra kontrol düğümü | ÖNERİ |
| [ADR-036](ADR-036-risk-turetme-tool-manifest.md) | Riski yalnızca Guardian türetir; Tool Manifest | ÖNERİ |
| [ADR-037](ADR-037-cikis-gecitleri.md) | Tüm çıkış üç geçitten: Action, Model, Fetch | ÖNERİ |
| [ADR-038](ADR-038-kullanici-kimligi-ve-onay-imzasi.md) | Onaylar yerel yeniden kimlik doğrulama ve cihaz imzasıyla bağlanır | ÖNERİ |
| [ADR-039](ADR-039-anahtar-hiyerarsisi-ve-kurtarma.md) | Kök anahtar, sarılı veri anahtarları, çevrimdışı kurtarma anahtarı | ÖNERİ |
| [ADR-040](ADR-040-companion-mac-disi-onay.md) | Companion: Mac dışı onay ve durdurma | ÖNERİ |
| [ADR-041](ADR-041-moduler-monolit-kernel-domains.md) | Modüler monolit; kernel/ ve domains/ ayrımı | ÖNERİ |
| [ADR-042](ADR-042-butce-ve-finance-sahipligi.md) | Bütçe rezervasyonu Guardian'da, gerçekleşen gider Finance Ledger'da | ÖNERİ |
| [ADR-043](ADR-043-tuzel-kisi-adina-islem.md) | Tüzel kişi adına bağlayıcı işlem R4'tür ve temsilci onayı ister | ÖNERİ |
| [ADR-044](ADR-044-kapi-turleri-ve-esik-kurali.md) | Kabul kapıları dört türe ayrılır; eşikler ölçümden önce kaydedilir | ÖNERİ |
| [ADR-045](ADR-045-faz1-dil-ve-araclar.md) | Faz 1 yalnızca Python ile yazılır | KARAR (Faz 1) |
| [ADR-046](ADR-046-faz1-sqlite-ve-surec-modeli.md) | Faz 1 kontrol veritabanı SQLite; kontrol süreci ve işçi ayrı süreçlerdir | KARAR (Faz 1) |
| [ADR-047](ADR-047-yerel-ci.md) | CI yereldir: `make check` ve commit kancası | KARAR (Faz 1) |
| [ADR-048](ADR-048-kontrol-duzlemi-degisiklikleri.md) | Kontrol düzlemi değişiklikleri imzalı R4 onayıyla uygulanır; ilk cihaz ilk kullanımda güvenle kaydedilir | KARAR (Faz 1) |
| [ADR-049](ADR-049-onay-imzasi-secure-enclave.md) | Onay imzası Secure Enclave anahtarıyla, küçük bir Swift yardımcısı üzerinden atılır | KARAR (Faz 1) |
| [ADR-050](ADR-050-anahtarlar-yedek-silme-gunlugu.md) | Faz 1 anahtar düzeni, şifreli yedek biçimi ve bağımsız silme günlüğü | KARAR (Faz 1) |
| [ADR-051](ADR-051-asgari-ekran-yerel-html.md) | Faz 1 ekranı kontrol sürecinin sunduğu yerel HTML sayfasıdır | KARAR (Faz 1) |
| [ADR-052](ADR-052-sozlesme-v2-kararlari.md) | Sözleşme sürüm 2 — izin–araç bağı, onay kuralı, idempotency alanları, şema sürümleme | KARAR (Faz 1) |
| [ADR-053](ADR-053-isci-sandbox-ve-bulasma-sinifi.md) | İşçi işletim sistemi sandbox'ında çalışır; veri sınıfı görevin okuduğundan türetilir | KARAR (Faz 2) |
| [ADR-054](ADR-054-icerik-deposu-model-ve-fetch-gecitleri.md) | İçerik deposu, Model Gateway ve Fetch Gateway | KARAR (Faz 2) |
| [ADR-055](ADR-055-asgari-memory.md) | Asgari Memory — kaynaklı, kapsamlı, zamanlı kayıt ve tam metin arama | KARAR (Faz 2) |
| [ADR-056](ADR-056-dis-iletisim-kapisi-ve-ventures-hatti.md) | Dış iletişim kapısı Guardian'dadır; VENTURES hattı gönderimden önce durur | KARAR (Faz 2) |
| [ADR-057](ADR-057-yetenek-kabulu-ve-degerlendirme.md) | Yetenek kabul hattı ve bağımsız değerlendirme düzeneği | KARAR (Faz 2) |
| [ADR-058](ADR-058-ozerk-onay-kipi.md) | Özerk onay kipi — kimlik doğrulama istenmez | KARAR (kullanıcı) |
| [ADR-059](ADR-059-kisisel-dijital-arsiv.md) | Kişisel dijital arşiv — yerel dosyalar şifreli, tekilleştirilmiş ve en katı sınıfta arşivlenir | KARAR |
| [ADR-060](ADR-060-ilk-gercek-model-claude-code.md) | İlk gerçek model sağlayıcısı Claude Code'un başsız kipidir | KARAR |
| [ADR-067](ADR-067-ilk-evolution-olcumu-model-basamagi.md) | İlk EVOLUTION ölçümü ve teslimatta model basamağı | KARAR |
| [ADR-068](ADR-068-hedef-kaydi-zorunlulugu.md) | Her görev kayıtlı bir kullanıcı hedefine bağlıdır | KARAR |
| ADR-069 (private) | Hesap açma yetkisi ve sınırları | KARAR |
| [ADR-070](ADR-070-pazarlama-yetkinligi.md) | Pazarlama yetkinliği: bilgi tabanı ve teklif denetimi | KARAR |
| [ADR-071](ADR-071-birey-olarak-mentis.md) | Birey olarak MENTIS: yedi yönerge ve sırası | KARAR |
| ADR-072 (private) | the operating company yetki devri belgesi: kanıt kaydı ve dayanma düzeyi | KAYIT |
| [ADR-073](ADR-073-gelisme-ve-kazanc-yonergeleri.md) | Gelişme ve kazanç yönergeleri | KARAR |
| [ADR-074](ADR-074-ritimler-surekli-cekirdek.md) | Ritimler ve sürekli çalışan çekirdek | KARAR |
| [ADR-075](ADR-075-girisim-portfoyu-ve-istasyonlar.md) | Girişim portföyü, tahmin ve istasyonlar | KARAR |
| [ADR-076](ADR-076-oz-degerlendirme.md) | Öz değerlendirme: sistem neyi geliştireceğini kendisi düşünür | KARAR |
| [ADR-077](ADR-077-girisim-kalite-citasi.md) | Girişim kalite çıtası ve derin pazar araştırması | KARAR + AÇIK |
| [ADR-078](ADR-078-web-arastirma-saglayicisi.md) | Web araştırma sağlayıcısı | KARAR |
| [ADR-079](ADR-079-once-ogrenme-temel-haftasi.md) | Önce öğrenme: müfredat ve günlük öğrenme ritmi | KARAR |
| [ADR-080](ADR-080-ogrenme-dongusu.md) | Öğrenme döngüsü: araştır, damıt, kullan, ölç | KARAR + AÇIK |
| [ADR-081](ADR-081-ogrenme-olcumu.md) | Öğrenme ölçümü | KARAR |
| [ADR-082](ADR-082-dogruluk-denetimi.md) | Doğruluk denetimi | KARAR |
| [ADR-083](ADR-083-girisim-sorulari-ozel-ad-suzgeci.md) | Girişim soruları ve özel ad süzgeci | KARAR |
| [ADR-084](ADR-084-suresiz-izinler-ve-genis-ogrenme.md) | Süresiz izinler, geniş öğrenme sınırları, sınırların sayılması | KARAR |
| [ADR-085](ADR-085-surekli-dongu.md) | Sürekli döngü | KARAR |
| [ADR-087](ADR-087-yetkinlik-haritasi-ve-butunlesik-sinama.md) | Yetkinlik haritası ve bütünleşik sınama | KARAR |
| [ADR-088](ADR-088-erisim-ve-oz-degisim.md) | Erişim ve kendi kendini değiştirme | KARAR + PLAN |
| [ADR-089](ADR-089-mentis-kurar-ve-model-politikasi.md) | MENTIS kurar; model politikası | KARAR |
| [ADR-090](ADR-090-akil-hocasi-roller-ve-ruflo.md) | Akıl hocası kanalı, roller, ruflo değerlendirmesi | KARAR |
| [ADR-091](ADR-091-yeniden-deneme-ve-bosluk-once.md) | Başarısız dönemin bir kez yeniden denenmesi; öğrenmede boşluk önce | KARAR |
| [ADR-092](ADR-092-surekli-olcum-ve-kota.md) | Sürekli ölçüm (önceden kayıtlı deney) ve kota farkındalığı | KARAR |
| [ADR-093](ADR-093-calisma-hatti.md) | Çalışma hattı: bir kaynağın tamamını öğrenmek (kanal altyazıları → not → sentez → rapor) | KARAR |
| [ADR-094](ADR-094-maliyet-hesabi.md) | Her işten önce maliyet hesabı: kaliteyi koruyan en ucuz yol | KARAR |
| [ADR-095](ADR-095-karar-modeli-jev.md) | Karar modeli sağlayıcısı (TypeSafe Jev): ucuz ve hızlı eleme katmanı | KARAR |
| [ADR-096](ADR-096-kullanim-mekanizmasi.md) | Kullanım mekanizması: yöntem kitaplığı, işe göre seçim, kullanım izi | KARAR |
| [ADR-097](ADR-097-pazar-radari.md) | Pazar radarı: platformların sürekli taranması ve beş soruluk talep kartı | ÖNERİ |
| [ADR-098](ADR-098-hesap-limiti-ve-yeniden-deneme.md) | Hesap kullanım limiti: bekle, düşürme, ücret yazma; üç deneme | KARAR |
| [ADR-099](ADR-099-cakisma-uyarisi.md) | Çakışma uyarısı: kısıtla çelişen öğrenilmiş bilgi KULLANMA notuyla gider | KARAR |
| [ADR-100](ADR-100-kurus-alti-maliyet.md) | Bir rappen altındaki model maliyeti birikerek yazılır | KARAR |
| [ADR-101](ADR-101-rapor-sonrasi.md) | Rapor sonrası adım: öğrenileni doğrula, derinleştir, sisteme uygula | KARAR |
| [ADR-102](ADR-102-kendiliginden-yedek.md) | Öğrenilenlerin kalıcılığı: kapsam denetimi ve kendiliğinden yedek | KARAR |
| [ADR-103](ADR-103-eleme-metni-ve-yedek-saglayici.md) | Elemede doğru metin; adıyla istenen sağlayıcıda yedek yok; limit düşüşü deneme sayılmaz | KARAR |
| [ADR-104](ADR-104-pazar-radari-ilk-kaynak.md) | Pazar radarının ilk kaynağı: Apify Store | KARAR |
| [ADR-105](ADR-105-kaynak-sicili-ve-on-eleme.md) | Kaynak sicili ve video ön elemesi | KARAR |
| [ADR-106](ADR-106-sonuc-isleme-yakalama.md) | Sonuç işleme geçmiş koşuları yakalar | KARAR |
| [ADR-107](ADR-107-disk-korumasi.md) | Disk koruması ve anlık kopyaların aktarılması | KARAR |
| [ADR-108](ADR-108-fikir-yasam-dongusu.md) | Fikir yaşam döngüsü ve panelden ekleme | KARAR |
| [ADR-109](ADR-109-odak-ve-karar-kaydi.md) | Odak döngüsü ve karar kaydı | KARAR |
| [ADR-110](ADR-110-firsat-karti.md) | Fırsat kartı: 18 ölçüt, kanıt düzeyi, erken eleme | KARAR |
| [ADR-111](ADR-111-gunluk-sinirin-sayimi.md) | Günlük çağrı sınırı yapılan çağrıları sayar | KARAR |
| [ADR-112](ADR-112-guncellik.md) | Yöntemlerin güncelliği | KARAR |
| [ADR-113](ADR-113-beceri-merdiveni.md) | Beceri merdiveni: yöntemden sınanmış beceriye | KARAR |
| [ADR-114](ADR-114-model-basari-tablosu.md) | Model seçiminin dayanağı: gerçek başarı tablosu | KARAR |
| [ADR-115](ADR-115-tekrar-tespiti.md) | Tekrar tespiti: aynı kuralı söyleyen ilkeler tek kayıt sayılır | KARAR |
| [ADR-116](ADR-116-claude-payi.md) | MENTIS'in Claude payı: görev alınırken uygulanan günlük tavan | KARAR |
| [ADR-117](ADR-117-codex.md) | İkinci yazan model: Codex CLI ve abonelikler arası yönlendirme | KARAR |
| [ADR-118](ADR-118-beceri-sinamasi.md) | Beceri sınaması: masa başı, bağımsız hakemle | KARAR |
| [ADR-119](ADR-119-odak-kuyruk.md) | Odak kuyruğu sürer: sabit profillerle, yalnız kısarak | KARAR |
| [ADR-120](ADR-120-harcama-siniflari.md) | Harcama sınıfları: nakit, abonelik payı, işlenmemiş | KARAR |
| [ADR-121](ADR-121-girisim-tekil-ret.md) | Kanonik girişim kaydı ve sınıflı ret nedeni | KARAR |
| [ADR-122](ADR-122-codex-kafes-sertlestirme.md) | Codex kafesinde süreç başlatma yasağı ve kanarya | KARAR |
| [ADR-123](ADR-123-geri-yukleme-tatbikati.md) | Geri yükleme tatbikatı | KARAR |
| [ADR-124](ADR-124-problem-once-kesif.md) | Problem önce keşif: profilden bağımsız | KARAR |
| [ADR-125](ADR-125-ic-hazirlik-paketi.md) | İç hazırlık paketi: gönderilmez | KARAR |
| [ADR-126](ADR-126-butce-tanimi-oneri.md) | ÖNERİ: CHF 300'e yalnız gerçek nakit ve onaylı bağlayıcı taahhüt sayıl | ÖNERİ |
| [ADR-127](ADR-127-avantaj-envanteri.md) | Avantaj envanteri izinli kayıtlardan kodla çıkarılır; doğrulanmış / ge | KARAR |
| [ADR-128](ADR-128-toplu-talep.md) | Toplu talep ve kanıt düzeyleri | KARAR |
| [ADR-129](ADR-129-talep-veri-kalitesi.md) | Toplu talep verisinin kalitesi | KARAR |
| [ADR-130](ADR-130-erisilebilirlik-ve-iki-asamali-sinama.md) | Erişilebilirlik ve iki aşamalı beceri sınaması | KARAR |
| [ADR-131](ADR-131-iki-gelir-motoru.md) | İki gelir motoru (CASHFLOW / SCALE) | KARAR |
| [ADR-132](ADR-132-kuresel-kesif.md) | Küresel keşif ve coğrafi önyargı | KARAR |
| [ADR-133](ADR-133-ozel-sektor-kanit-turleri.md) | Özel sektör kanıt türleri ve soru takası | KARAR |
| [ADR-134](ADR-134-uretim-sinavlari.md) | Üretim sınavları | KARAR |
| [ADR-135](ADR-135-beceri-ve-karsilastirma.md) | Beceri, çok dosyalı teslimat, ticari karşılaştırma | KARAR |
| [ADR-136](ADR-136-birlestirme-ve-dogrulama-onceligi.md) | Birleştirme ve doğrulama önceliği | KARAR |
| [ADR-137](ADR-137-kota-olcumu.md) | Kota ölçümü: model çağrılarının ham kullanım dökümü | KARAR |
| [ADR-138](ADR-138-ticari-dogrulama-sirasi.md) | Ticari doğrulama sırası | KARAR |
| [ADR-139](ADR-139-gateway-pay-denetimi-ve-deney-muhasebesi.md) | Gateway'de pay denetimi, rezervasyon ve deney muhasebesi | KARAR (MBS-006) |
| [ADR-140](ADR-140-otonomi-dongusu.md) | Otonomi döngüsü (eksiklik → karar → görev → doğrulanmış sonuç) | KARAR (MBS-006) |
| [ADR-141](ADR-141-takvim-hedefi-aralik-2026.md) | Takvim tabanlı asgari hedef (Aralık 2026–Şubat 2027 her ay ≥ CHF 2.000) ve ekonomik misyon: taban, tavan değil (ADR-028 değişmez) | KARAR (MBS-006/007) |
| [ADR-142](ADR-142-yama-onerisi-hatti.md) | Yama önerisi hattı: MENTIS kendi deposu için yama önerir, uygulamaz | KARAR (MBS-006) |
| [ADR-143](ADR-143-ticari-kanit-turleri.md) | Ticari kanıt türleri, bağımsız doğrulama, yetkili düzeltme, MENTIS'in kendi araştırma sorusu | ÖNERİ |
| [ADR-144](ADR-144-apify-veri-toplama.md) | Apify ile harcama korumalı, salt-okuma veri toplama (Action Gateway aracı; ortak 29 USD) | ÖNERİ |
| [ADR-148](ADR-148-kamu-api-ve-yetenek-kesfi.md) | Salt-okuma kamu API aracı (OSV, TED, USAspending), Frankfurter kaynağı, MCP Registry'den yetenek keşfi | ÖNERİ |
| [ADR-145](ADR-145-girisim-koruma-ve-kaynak.md) | Durdurulmuş girişim koruması, korunan kullanıcı projeleri, kullanıcıya ait yeniden açma; kaynak koruması | KABUL |
| [ADR-146](ADR-146-ticari-defter-muhasebe-yonlendirici.md) | Kalıcı ticari defter (40 kırpması sayaç sıfırlamaz), KRITIK sırası, tüketim muhasebesi ayrımı, araştırma/öğrenme yönlendiricisi | ÖNERİ |
| [ADR-147](ADR-147-otonom-muhendislik-ve-urun-hatti.md) | Otonom mühendislik ritmi (MENTIS kökenli kalem, bağımsız gizli kabul, uygulanmaz), ürün hattı iskeleti, O-3 talep deneyi hazırlığı | ÖNERİ |
| [ADR-149](ADR-149-calisma-aninda-arac-secimi.md) | Çalışma anında araç kataloğu (manifest × izin × kaynak) ve MENTIS'in kendi araç seçimi: model seçer, kod denetler, geçit yürütür; sonuç kaynaklı hafızaya ve yeni karara | ÖNERİ |
| [ADR-151](ADR-151-ilke-yukleme-deneyi.md) | İlke yükleme deneyi: öğrenme görevlerinde `kontrol` (bugünkü) ile `ilgili` (soru sorgu olarak + ZAYIF ilkeye oransal ilgi eşiği) kolları; önceden kayıtlı atama ve karar kuralı, kör puanlayıcı | ÖNERİ |
| [ADR-152](ADR-152-talep-hatti.md) | Talep hattı: VEN-TALEP-HATTI iç hat (ticari zincir dışı), yayımlanmış/bütçesi görünen taleplere iç fırsat kartı; yapısal alanları kod doldurur, alıntı denetimi, ADR-149 döviz seçimi, ≤10 kart/gün, iç taslak, haftalık en iyi 5 | ÖNERİ |
| [ADR-153](ADR-153-gunluk-disk-esikleri-salt-okuma.md) | Günlük çalışma disk eşikleri (6/10/2,5 GiB) ve salt okuma koruması (<1,5 / >3 GiB) | KARAR |
| [ADR-066](ADR-066-teslimat-hatti-ve-kanit.md) | Teslimat hattı — gizli kabul testleri, yalıtılmış koşu, kanıt kaydı | KARAR |
| [ADR-065](ADR-065-firsat-degerlendirme-ve-deney-kaydi.md) | Fırsat değerlendirmesi boyut boyut yapılır; deney ölçütleri başlamadan sabitlenir | KARAR |
| [ADR-064](ADR-064-ilk-gercek-kesif-kaynagi.md) | İlk gerçek keşif kaynağı ve dinamik okuma adımları | KARAR |
| [ADR-063](ADR-063-arsivden-modele-alinti-kapisi.md) | Arşivden modele alıntı kapısı ve kaynaklı profil | KARAR |
| [ADR-062](ADR-062-arsiv-yerel-dizin-ve-sir-taramasi.md) | Arşivin yerel dizini, sır taraması ve kaynak kademesi | KARAR |
| ADR-061 (private) | Hizmet alanını sistem bulur; gönderim kimliğini sistem kurar; arşivin modele açılması iki kademelidir | KARAR |

## Şablon

`Durum · Bağlam · Karar · Değerlendirilen alternatifler · Sonuçlar · Kapanma kanıtı`
