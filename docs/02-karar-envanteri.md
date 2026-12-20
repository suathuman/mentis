> MENTIS Şartnamesi v1.1 · Bölüm 2 · [Dizin](../README.md) · [Çalışma protokolü](../CLAUDE.md)

# 2. Önceden kesinleşen karar envanteri ve kapsam dışı konular

| Kod | Karar [KARAR] | Mimari etkisi |
|---|---|---|
| ADR-001 | MENTIS adı ve kullanıcıya ait dijital zihin vizyonu | Tüm alanların ortak kimliği |
| ADR-002 | CORE / VENTURES / EVOLUTION, ortak çekirdek | Üç değer alanı, tek yetki ve görev standardı |
| ADR-003 | Kendi modüler çekirdek, seçilmiş bileşenler (C) | GitHub depolarını körlemesine içeri alma yok |
| ADR-004 | Mac yerel + yetkili bulut hibriti | Gizlilik ve çevrimdışı görev sınırı |
| ADR-005 | Risk tabanlı özerklik ve kapsamlı ön izin | Action Gateway, onay ve kısıtlar |
| ADR-006 | Görev/ajan/proje/global stop, ek araç stop | Merkezi durdurma ve revocation |
| ADR-007 | Dinamik ajanlar ve değer odaklı paralellik | Orchestrator + Task Authority |
| ADR-008 | Kanıt temelli çoklu ajan uzlaşması | Bağımsız değerlendirme; oy çoğunluğu yok |
| ADR-009 | Uyarlanabilir model/araç yönlendirme | Görev sınıfı, maliyet, kalite, hassasiyet |
| ADR-010 | Dayanıklı görev durumu ve güvenli cloud handoff | Pulse, checkpoint, lease, idempotency |
| ADR-011 | Yerel hassas dijital arşiv, kontrollü senkronizasyon | Hafıza/veri sınıfı/erişim |
| ADR-012 | Katmanlı şifreli yedek, geri yükleme testi, silme döngüsü | RPO/RTO, versioning, tombstone |
| ADR-013 | Adaptif izleme, kritik olaylara ayrıntılı trace, redaksiyon | Observability ve güvenli loglar |
| ADR-014 | Kritik uyarı anında, rutin ilerleme özet | Notification policy |
| ADR-015 | Esnek dinamik öncelik, korunmuş kullanıcı hedefleri | Çok kaynaklı portföy planlayıcı |
| ADR-016 | Kaynaklı adaptif araştırma ve research-to-execution | Discovery/Evidence/Experiment |
| ADR-017 | Capability Factory: risk bazlı kabul ve çapraz proje uyarlama | Beceri deposu, test, sürüm, lisans |
| ADR-018 | Build-first, ancak ekonomik olarak uygunsa buy/reuse | Tool Intelligence ve değerlendirme |
| ADR-019 | Kullanılabilir görev ayrımı: bağımsız paralel, bağlı işler seri | Orchestrator DAG ve izolasyon |
| ADR-020 | Sinematik karanlık, işlevsel 3D Universe + 2D alternatif | Mission Control |
| ADR-021 | Universal Workspace: CORE, VENTURES, hedefler, finans, araştırma, sistem | Ortak arama, bağlam ve kontroller |
| ADR-022 | Evrensel doğal dil arama/komut merkezi | Tam metin + semantik + graf + araştırma |
| ADR-023 | Mac'te 'Hey MENTIS' uyandırma, sessiz/çoğunlukla görsel | Yerel wake word, mic izni, mute, Guardian |
| ADR-024 | Dört ufuk: geçmiş, şimdi, yakın gelecek, uzun vade | Cognition ve proaktif planlama |
| ADR-025 | EVOLUTION: kalite/doğruluk/maliyet/hız/güvenlik/sonuç; canary + rollback | Champion-challenger değerlendirme |
| ADR-026 | VENTURES güçlü ve geniş ticari faaliyet; ciddi kâr ve sürdürülebilir büyüme | Cashflow + Strategic Venture + Commercial Evolution |
| ADR-027 | Başlangıç CHF 0–300, dağıtılabilir kârın ~%50'sini değerlendirme | Bütçe, rezerv, stop-loss; sınırın kapsamı ADR-032 ile netleşti |
| ADR-028 | 90 gün CHF 2.000, 180 gün CHF 5.000 **aylık faaliyet kârı** | Finance ana hedef, gerçek muhasebe kanıtı |
| ADR-029 | MENTIS minimum hedeflerle yetinmez, pazar/gelir keşfini genişletir | Sınırsız fikir değil, sınırlandırılmış doğrulama |
| ADR-030 | Nihai kapsamlı MD, planlama tamamlanınca hazırlanır | Bu belgenin amaçlanan rolü |
| ADR-031 | İnşa sırası: CORE ve VENTURES ince dikey dilimlerle **birlikte** (10.11.2026) | Yol haritası Faz 2; §24 |
| ADR-032 | Aylık CHF 0–300 **her şey dahil** toplam harcama üst sınırı (10.11.2026) | Bütçe kök sınırı; §1.3, §5.7, I-26 |
| ADR-033 | İlk sözleşme ve fatura tarafı **the operating company** (10.11.2026) | §5.14, §14.1, §15.5, I-25 |
| ADR-034 | Şartname **bölünmüş belge seti** olarak tutulur (10.11.2026) | `CLAUDE.md` + `docs/` + `contracts/` |

ADR-001–030 için ayrıntılı ADR dosyası (bağlam, alternatifler, sonuçlar) yazılmamıştır; gerekçeleri 18 Ekim–3 Kasım 2026 görüşmelerindedir ve bu sette yeniden üretilmemiştir. ADR-031 ve sonrası `docs/adr/` altında tam biçimde durur.

## 2.1. v1.1 tasarım önerileri — kullanıcı onayı bekliyor [TASARIM]

Aşağıdakiler karar **değildir**. v1.0'daki mimari boşlukları kapatmak için önerilmiştir; onaylanana veya düzeltilene kadar başlangıç tasarımı sayılır (`O-32`).

| Kod | Öneri | Kapattığı boşluk | Bölüm |
|---|---|---|---|
| ADR-035 | Kontrol düzlemi aşamalı: önce Mac-tek, sonra tek bulut kontrol düğümü; görev başına `authority_location` | Guardian/Pulse kaydının yeri belirsizdi | §19.7 |
| ADR-036 | Riski yalnızca Guardian türetir; her araç Tool Manifest ile kayıtlı | Ajan kendi riskini beyan edebiliyordu | §5.10 |
| ADR-037 | Tüm çıkış üç geçitten: Action, Model, Fetch; veri sınıfı × hedef matrisi | Model ve web çıkışı Guardian dışındaydı | §3, §5.11 |
| ADR-038 | Onaylar yerel yeniden kimlik doğrulama ve cihaz imzasıyla bağlanır | Onayı verenin kullanıcı olduğu kanıtlanmıyordu | §5.12 |
| ADR-039 | Kök anahtar + sarılı veri anahtarları + çevrimdışı kurtarma anahtarı | Mac kaybında kurtarma tanımsızdı | §5.13 |
| ADR-040 | Companion: Mac dışı onay ve durdurma; R4 uzaktan onaylanamaz | Mac kapalıyken onay kanalı yoktu | §17.8 |
| ADR-041 | Modüler monolit; `kernel/` (ortak çekirdek) ve `domains/` ayrımı | §21.1'deki karar ADR'siz ve `core/` adı CORE ile karışıyordu | §21 |
| ADR-042 | Bütçe rezervasyonu Guardian'da, gerçekleşen gider Finance Ledger'da; Finance ortak çekirdekte | Bütçe defterinin sahibi yoktu | §3.3, §5.7 |
| ADR-043 | Tüzel kişi adına bağlayıcı işlem R4 ve yetkili temsilci onayı ister | ADR-033'ün yetki sonucu | §5.14 |
| ADR-044 | Kabul kapıları dört türe ayrılır; eşikler ölçümden önce kaydedilir | Kapılar ölçülemezdi | §23.5 |
| ADR-045 | Faz 1 tek dil: Python 3.14, uv, pytest, ruff | Faz 1 yığın seçimi | [uygulama planı](faz-1-uygulama-plani.md) |
| ADR-046 | Faz 1: SQLite (WAL, synchronous=FULL); `mentisd` + ayrı işçi süreci | Faz 1 yığın seçimi | [uygulama planı](faz-1-uygulama-plani.md) |
| ADR-047 | CI yerel: `make check` (check_spec + ruff + pytest) ve pre-commit kancası | Faz 1 yığın seçimi | [uygulama planı](faz-1-uygulama-plani.md) |
| ADR-048 | Kontrol düzlemi değişikliği = imzalı R4 onayı; ilk cihaz ilk kullanımda güven | Faz 1 uygulaması | [uygulama planı](faz-1-uygulama-plani.md) |
| ADR-049 | Onay imzası: Secure Enclave P-256 anahtarı, her imzada kullanıcı varlığı; Swift yardımcısı `mentis-auth` | Faz 1 uygulaması | [uygulama planı](faz-1-uygulama-plani.md) |
| ADR-050 | Kök anahtar anahtar zincirinde; veri anahtarları çift sarılı; yedek AES-256-GCM; silme günlüğü veritabanından bağımsız | Faz 1 uygulaması | [uygulama planı](faz-1-uygulama-plani.md) |
| ADR-051 | Faz 1 ekranı: 127.0.0.1'de sade HTML; durum tarayıcıda saklanmaz | Faz 1 uygulaması | [uygulama planı](faz-1-uygulama-plani.md) |
| ADR-052 | Sözleşme v2: `O-39`–`O-45` kapanışları (şema dizinleri, manifest/izin alanları, `approval_policy`, mantıksal anahtar) | Faz 1 uygulaması | [uygulama planı](faz-1-uygulama-plani.md) |
| ADR-053 | İşçi `sandbox-exec` ile: ağ kapalı, ev dizini kapalı; görev bulaşma sınıfı (`O-48`) | Faz 2 uygulaması | [Faz 2 uygulama planı](faz-2-uygulama-plani.md) |
| ADR-054 | İçerik deposu (sınıf, kapsam, köken, güven işareti); Model ve Fetch Gateway; model sağlayıcı ve kaynak sözleşmeleri | Faz 2 uygulaması | [Faz 2 uygulama planı](faz-2-uygulama-plani.md) |
| ADR-055 | Memory: kapsam ve kaynak zorunlu; iddia türü kısıtları; geçerlilik aralığı; FTS5; silme zinciri | Faz 2 uygulaması | [Faz 2 uygulama planı](faz-2-uygulama-plani.md) |
| ADR-056 | Dışa iletişimde izin kanıtı + ülke/kanal politikası zorunlu; tüzel kişi taahhüdünde temsilci onayı; fırsat hattı | Faz 2 uygulaması | [Faz 2 uygulama planı](faz-2-uygulama-plani.md) |
| ADR-057 | Aday yetenek: izole değerlendirme, lisans kaydı, özet sabitleme, kullanıcı onayı; korunan test seti ve ölçüt özeti | Faz 2 uygulaması | [Faz 2 uygulama planı](faz-2-uygulama-plani.md) |
| ADR-058 | Özerk onay kipi: kimlik doğrulama yok; izin kapsamındaki R0–R3 kendiliğinden; R4, temsilci onayı, iletişim izni, veri matrisi ve CHF 300 sınırı aynen | Kullanıcı talimatı 11.11.2026 | §5.12, I-28 |
| ADR-059 | Kişisel arşiv: yerel dosya bağlayıcısı; AES-256-GCM, özetle tekilleştirme; sır dosyaları hariç; sınıf `RESTRICTED` | 11.11.2026 | [değerlendirme](hedef-degerlendirme.md) |
| ADR-067 | İlk EVOLUTION ölçümü (teslimat seti, üç model); teslimatta model basamağı: önce ucuz, geçmezse güçlü | 11.11.2026 | [ADR-067](adr/ADR-067-ilk-evolution-olcumu-model-basamagi.md) |
| ADR-068 | Her görev kayıtlı, etkin ve aynı alandaki bir kullanıcı hedefine bağlıdır; hedef yalnızca imzalı kontrol değişikliğiyle yazılır | 11.11.2026 | [ADR-068](adr/ADR-068-hedef-kaydi-zorunlulugu.md) |
| ADR-069 | Hesap açma yetkisi: kullanıcının kendi adına; başkasının kimliğiyle açılmaz; CHF 300, sağlayıcı koşulları, I-22 ve I-25 sürer | 11.11.2026 | ADR-069 (private) |
| ADR-070 | Pazarlama yetkinliği: tek kaynaklı, kanıt düzeyli bilgi tabanı; görevlere kanıt olarak verilir; teklif denetimi; yanıltıcı teknik yok | 11.11.2026 | [ADR-070](adr/ADR-070-pazarlama-yetkinligi.md) |
| ADR-071 | Birey olarak MENTIS: sürekli çalışan çekirdek, kazanç görünürlüğü, merkezde çekirdekli 3B, masaüstü uygulaması, sesli uyandırma, yazılım ve otomasyon üretimi; sıra ve sınırlar | 11.11.2026 | [ADR-071](adr/ADR-071-birey-olarak-mentis.md) |
| ADR-072 | the operating company yetki devri belgesi: kanıt kaydı; olağan işler için dayanak, banka/KYC/sicil için yetmez; doğrulama düzeyi beyan | 11.11.2026 | ADR-072 (private) |
| ADR-073 | Gelişme ve kazanç yönergeleri: 5 kat aspirasyon (resmî basamaklar değişmedi), çok sağlayıcılı model yönlendirme, alan bilgi tabanları, trend izleme, ekip yapısı; değişmeyen sınırlar | 11.11.2026 | [ADR-073](adr/ADR-073-gelisme-ve-kazanc-yonergeleri.md) |
| ADR-074 | Ritimler ve sürekli çalışan çekirdek: sistem zamanı gelen işi kendisi başlatır; ritmi kullanıcı kaydeder, hedefe bağlıdır, tavanlıdır, bir dönem bir kez koşar | 11.11.2026 | [ADR-074](adr/ADR-074-ritimler-surekli-cekirdek.md) |
| ADR-075 | Girişim portföyü: tahmin yalnızca yazılı varsayımlardan hesaplanır, gerçekleşenle karışmaz; öneriyi sistem üretir, kabulü kullanıcı verir; 3B'de Kazanç ve Gelişim istasyonları | 11.11.2026 | [ADR-075](adr/ADR-075-girisim-portfoyu-ve-istasyonlar.md) |
| ADR-076 | Öz değerlendirme: sistem misyonuna ve kendi durumuna bakıp gelişim önerir; sınır gevşeten öneri kaydedilmez; öneri iş başlatmaz; haftalık kendi kendine döngü | 11.11.2026 | [ADR-076](adr/ADR-076-oz-degerlendirme.md) |
| ADR-077 | Girişim kalite çıtası: ödeyen müşteri, parayla çözülen sorun ve teslim edilebilirlik kanıtı olmadan girişim "fikir"dir; kesinlik iddiası yazılmaz; derin pazar araştırması için web okuma yetkisi açık karar | 12.11.2026 | [ADR-077](adr/ADR-077-girisim-kalite-citasi.md) |
| ADR-078 | Web araştırması: mevcut Claude hesabının arama ve okuma araçlarıyla ayrı sağlayıcı; yalnızca PUBLIC veri; kaynak zorunlu; çıktı güvenilmeyen | 12.11.2026 | [ADR-078](adr/ADR-078-web-arastirma-saglayicisi.md) |
| ADR-079 | Önce öğrenme: temel haftası, 20 soruluk müfredat, günlük öğrenme ritmi; sistem öz değerlendirmede eksik gördüğü konuyu kendi müfredatına ekler (kişisel veri yok, haftalık sınır) | 12.11.2026 | [ADR-079](adr/ADR-079-once-ogrenme-temel-haftasi.md) |
| ADR-080 | Öğrenme döngüsü: araştır, damıt, kullan, ölç; ilke talimat değil kanıttır; damıtma model çağırmaz; hesap açmadan açık web ve topluluk kaynakları; ölçüm açık | 12.11.2026 | [ADR-080](adr/ADR-080-ogrenme-dongusu.md) |
| ADR-081 | Öğrenme ölçümü: aynı soru ilkeli ve ilkesiz araştırılır; puanı kod hesaplar; karar kuralı koşudan önce yazılı; "gösterilemedi" bir sonuçtur | 12.11.2026 | [ADR-081](adr/ADR-081-ogrenme-olcumu.md) |
| ADR-082 | Doğruluk denetimi: iddialar kodla seçilir, ayrı bir çağrı bağlantıyı açıp hüküm verir; az örneklemde oran verilmez | 12.11.2026 | [ADR-082](adr/ADR-082-dogruluk-denetimi.md) |
| ADR-083 | Sistem kendi girişimleri için genel pazar sorusu üretir; özel ad ya da kişisel bilgi taşıyan soru web'e gidemez (sözcük süzgeci; kesin koruma değildir) | 12.11.2026 | [ADR-083](adr/ADR-083-girisim-sorulari-ozel-ad-suzgeci.md) |
| ADR-084 | Süresiz izinler ve geniş öğrenme sınırları (kullanıcı kararı); izin sınırları model çağrılarında da sayılır (hata düzeltmesi); tutar sınırı 30 günlük pencere; CHF 300 tavanı değişmez | 12.11.2026 | [ADR-084](adr/ADR-084-suresiz-izinler-ve-genis-ogrenme.md) |
| ADR-085 | Sürekli döngü: aralıklı ritim; öğrenme her saat, öz değerlendirme 6 saatte bir; müfredat bitince sistem kendi sorularıyla sürer; gerçek tavanlar CHF 300 ve abonelik sınırı | 12.11.2026 | [ADR-085](adr/ADR-085-surekli-dongu.md) |
| ADR-087 | Yetkinlik haritası: sistem öğrenme boşluklarını kendisi görür; girişim önerisi öğrenilmiş bütün ilkelerle dokuz başlıkta sınanır; video izlenmez | 12.11.2026 | [ADR-087](adr/ADR-087-yetkinlik-haritasi-ve-butunlesik-sinama.md) |
| ADR-088 | Erişim ve öz değişim: herkese açık platform sayfaları araştırılır; engel aşılmaz; kod değişikliği için yalıtılmış alan, korunan çekirdek, kabul kapısı ve geri alma planı | 12.11.2026 | [ADR-088](adr/ADR-088-erisim-ve-oz-degisim.md) |
| ADR-089 | MENTIS aracını kendisi kurar (gizli kabul testi + akıl hocasının bağımsız sınaması); model seçimi kalite öncelikli bir politikadır ve sistemin değiştirebileceği veridir | 12.11.2026 | [ADR-089](adr/ADR-089-mentis-kurar-ve-model-politikasi.md) |
| ADR-090 | Akıl hocası kanalı (soru–yanıt, yanıt kanıta girer); girişim gözden geçirmesinde kurucu ve eleştirmen rolleri; ruflo deposu değerlendirildi ve kurulmadı (bildirilen güvenlik açığı; I-15) | 12.11.2026 | [ADR-090](adr/ADR-090-akil-hocasi-roller-ve-ruflo.md) |
| ADR-091 | Günlük/haftalık ritimde başarısız dönem en çok bir kez, bir saat sonra, yalnız başarısız görevler için yeniden denenir; öğrenme koşusunda yerlerin yarısı yetkinlik haritasının en zayıf alanlarına verilir | 12.11.2026 | [ADR-091](adr/ADR-091-yeniden-deneme-ve-bosluk-once.md) |
| ADR-092 | Sistem ilkelerin etkisini kendi öğrenme ritminde, önceden kayıtlı 30 soruluk setle ve doğruluk ölçütüyle ölçer (en az 12 çift, ±5 puan ve %90 güven aralığı); öğrenme üreteci iznin kalan günlük çağrısından fazla görev üretmez | 12.11.2026 | [ADR-092](adr/ADR-092-surekli-olcum-ve-kota.md) |
| ADR-093 | Kullanıcının verdiği bir kaynağın tamamı (ör. bir kanalın bütün video altyazıları) üç düzeyde çalışılır: not ve ilke, ara sentez, büyük sentez raporu; altyazı güvenilmez veridir, tek kaynağın anlattığı iddia sayılır | 12.11.2026 | [ADR-093](adr/ADR-093-calisma-hatti.md) |
| ADR-094 | Çok çağrılı işlerde sistem iş başlamadan seçenekleri ve tahmini maliyeti hesaplar, kaliteyi koruyan en ucuz yolu seçer ve gerçekleşen harcamayı gösterir; düşünme işi en güçlü modelde kalır | 12.11.2026 | [ADR-094](adr/ADR-094-maliyet-hesabi.md) |
| ADR-095 | TypeSafe Jev, Model Gateway'e yalnız PUBLIC veri alan ayrı bir karar sağlayıcısı olarak eklenir; eleme ve puanlama yapar, karar ve eylem kodda kalır; anahtar anahtar zincirindedir | 12.11.2026 | [ADR-095](adr/ADR-095-karar-modeli-jev.md) |
| ADR-096 | Çalışma notlarındaki yöntemler ayrı kayıt olur; ilke ve yöntemler işe göre seçilip her girişim gözden geçirmesine ve emre verilir; çıktıda kimliğiyle anılan bilgi kullanım izi olarak kaydedilir | 12.11.2026 | [ADR-096](adr/ADR-096-kullanim-mekanizmasi.md) |
| ADR-097 | (Öneri) Her girişim fikri beş soruyla ve farklı kaynaklardan sınanır; kaynakları kod çeker ve sayar, karar modeli kayıtları etiketler, sonuç talep kartında toplanır; izin gerektiren platformlar izinsiz kullanılmaz | 12.11.2026 | [ADR-097](adr/ADR-097-pazar-radari.md) |
| ADR-098 | Hesap kullanım limiti hatası gönderilmemiş sayılır ve maliyet yazılmaz; limit açılana kadar Claude'a giden işler bekler; düşen iş en çok üç kez denenir; çalışma hattı koşu başına 12 görevle sınırlıdır | 12.11.2026 | [ADR-098](adr/ADR-098-hesap-limiti-ve-yeniden-deneme.md) |
| ADR-099 | Her öğrenilmiş ilke ve yöntem dört kullanıcı kısıtı için karar modeline sorulur; çelişme olasılığı 0,70 ve üstü olan bilgi işe KULLANMA notuyla verilir | 12.11.2026 | [ADR-099](adr/ADR-099-cakisma-uyarisi.md) |
| ADR-100 | Çok ucuz modellerde bir rappen altındaki çağrı maliyeti sağlayıcı başına biriktirilir ve 1 rappen dolunca yazılır; öbür modellerde her çağrı yukarı yuvarlanır | 12.11.2026 | [ADR-100](adr/ADR-100-kurus-alti-maliyet.md) |
| ADR-101 | Her büyük çalışma raporundan sonra sistem kendi doğrulama sorularını ve gelişim önerilerini yazar; raporların karar kuralları girişim gözden geçirmesine ve öz değerlendirmeye kanıt olarak verilir | 12.11.2026 | [ADR-101](adr/ADR-101-rapor-sonrasi.md) |
| ADR-102 | Çekirdek, yedek hedefi erişilebilirken ve uçuşta iş yokken kontrol veritabanının şifreli yedeğini altı saatte bir kendisi alır ve doğrular | 12.11.2026 | [ADR-102](adr/ADR-102-kendiliginden-yedek.md) |
| ADR-103 | Fırsat elemesinde karar modeline fırsatın kendi metni verilir; sağlayıcıyı adıyla isteyen iş yedek sağlayıcıya düşmez; hesap limiti yüzünden düşen deneme hak sayılmaz | 13.11.2026 | [ADR-103](adr/ADR-103-eleme-metni-ve-yedek-saglayici.md) |
| ADR-104 | Sistem günde bir kez Apify Store araç listesini resmî API ile çeker, pazar kaydına çevirir ve sorgu başına özetini girişim gözden geçirmesine kanıt olarak verir; veri yalnız iç kullanımdadır | 13.11.2026 | [ADR-104](adr/ADR-104-pazar-radari-ilk-kaynak.md) |
| ADR-105 | Her video erişim düzeyi ve karar modeli puanıyla ayrı kaydedilir; en değerli pay önce not edilir, kalan sicilde bekler; kaynak sicili sayılarını tablolardan hesaplar | 13.11.2026 | [ADR-105](adr/ADR-105-kaynak-sicili-ve-on-eleme.md) |
| ADR-106 | Bağlı (sonuç işleyen) ritim, öncülünün işlenmemiş ve işleri bitmiş en eski koşusunu işler; dilimi aşan işlerin çıktısı işlenmeden kalmaz | 13.11.2026 | [ADR-106](adr/ADR-106-sonuc-isleme-yakalama.md) |
| ADR-107 | Boş disk alanı 3 GB altına inince çekirdek yeni iş başlatmaz; eski göç anlık kopyaları yedek hedefine kopyalanıp doğrulanır ve yerinde bağlantı kalır; sistem dosya silmez | 13.11.2026 | [ADR-107](adr/ADR-107-disk-korumasi.md) |
| ADR-108 | Fikir kaydı tür, niyet ve aşama taşır; hiçbir niyet görev ya da yetki doğurmaz, onayı yalnız kullanıcı verir; panelden ekleme komut satırıyla aynı yoldan ve korumalı bir yazma ucuyla yapılır | 13.11.2026 | [ADR-108](adr/ADR-108-fikir-yasam-dongusu.md) |
| ADR-109 | Her öz değerlendirmede sistem evre, en değerli işler, bırakılacak iş, gerekçe ve ölçütle bir odak kaydı yazar ve önceki odağının hesabını verir; önemli kararların dayanağı, varsayımları, sonucu ve dersi kayıtlıdır | 13.11.2026 | [ADR-109](adr/ADR-109-odak-ve-karar-kaydi.md) |
| ADR-110 | Girişim gözden geçirmesinde analist rolü her girişim için 18 ölçütlü, kanıt düzeyli bir fırsat kartı doldurur; kritik üç ölçütü kanıtsız girişim fikir aşamasının üstünde duramaz | 13.11.2026 | [ADR-110](adr/ADR-110-firsat-karti.md) |
| ADR-111 | İzinlerin günlük çağrı sınırı yapılan çağrıları sayar; gönderilemeyen ve sağlayıcının işlemediği kesin olan çağrı sayılmaz, sonucu belirsiz çağrı sayılır | 13.11.2026 | [ADR-111](adr/ADR-111-gunluk-sinirin-sayimi.md) |
| ADR-112 | Yöntem kaydı videonun yayın tarihini taşır; 12 aydan eski yöntem işe güncelliğini doğrulamadan uygulama notuyla verilir | 13.11.2026 | [ADR-112](adr/ADR-112-guncellik.md) |
| ADR-113 | Sistem işleriyle en ilgili yöntemleri amaç, adım, iç ortamda sınama planı, ölçüt, kısıt durumu ve güncellikle beceri taslağına çevirir; sınama kaydı olmayan taslak beceri sayılmaz | 13.11.2026 | [ADR-113](adr/ADR-113-beceri-merdiveni.md) |
| ADR-114 | Sistem her iş türü için sağlayıcı ve model başına gerçek başarıyı, maliyeti ve süreyi çağrı kayıtlarından hesaplar; model seçimi bu tabloya dayandırılacaktır | 13.11.2026 | [ADR-114](adr/ADR-114-model-basari-tablosu.md) |
| ADR-115 | Aynı kuralı söyleyen ilkeler karar modeliyle eşleştirilir; tekrar işlere ayrıca verilmez ve bağımsız kanıt sayılmaz; aynı kanalın videoları tek kaynak grubudur | 13.11.2026 | [ADR-115](adr/ADR-115-tekrar-tespiti.md) |
| ADR-116 | MENTIS kullanıcının Claude aboneliğinden kayan 24 saatte en çok belirli sayıda giriş belirteci kullanır (varsayılan 1 milyon, kullanıcı belirler); pay doluyken Claude işi alınmaz ve üretilmez | 13.11.2026 | [ADR-116](adr/ADR-116-claude-payi.md) |
| ADR-117 | Kullanıcının ChatGPT aboneliğiyle Codex CLI araçsız ve yalnız PUBLIC/INTERNAL veriyle ikinci yazan model olur; iş türüne göre kullanılabilir ilk sağlayıcı seçilir, limit ve pay aileye göre uygulanır, hiçbir iş kaybolmaz | 13.11.2026 | [ADR-117](adr/ADR-117-codex.md) |
| ADR-118 | Beceri taslağı örnek vakaya uygulanır ve başka bir model ailesi ölçüte göre değerlendirir; geçen taslak beceri olur ama gerçek sonuçla ölçülmediği yazılı kalır | 13.11.2026 | [ADR-118](adr/ADR-118-beceri-sinamasi.md) |
| ADR-119 | Odak evresi sabit üretim profillerinden birini seçer ve yalnız kısar; kullanıcının doğrudan komutu MENTIS'in günlük payına takılmaz | 14.11.2026 | [ADR-119](adr/ADR-119-odak-kuyruk.md) |
| ADR-120 | Harcama nakit, abonelik payı ve işlenmemiş olarak ayrı gösterilir; defter ve tavan hesabı değişmez | 14.11.2026 | [ADR-120](adr/ADR-120-harcama-siniflari.md) |
| ADR-121 | Mükerrer girişim silinmez, kanonik kayda bağlanır; durdurma sınıflı nedenle yazılır, 'kanıt yok' olumsuz kanıttan ayrıdır | 14.11.2026 | [ADR-121](adr/ADR-121-girisim-tekil-ret.md) |
| ADR-122 | Codex kafesi süreç başlatmayı yasaklar; servis başlangıcında kanarya sızıntıda Codex'i kapatır | 14.11.2026 | [ADR-122](adr/ADR-122-codex-kafes-sertlestirme.md) |
| ADR-123 | Yedekler geçici klasörde açılıp bütünlük ve sayılarla düzenli sınanır; gerçek kurulum değişmez | 14.11.2026 | [ADR-123](adr/ADR-123-geri-yukleme-tatbikati.md) |
| ADR-124 | Keşif profilden bağımsız problem kartlarıyla başlar; profile eşlenmeyen aday atılmaz, yetenek açığı sayılır; I-27 aynen geçerlidir | 14.11.2026 | [ADR-124](adr/ADR-124-problem-once-kesif.md) |
| ADR-125 | Güçlü kanıtlı problem kartları için iç hazırlık paketi Codex'te yazılır, yalnız SSD'ye kaydedilir; hiçbir şey gönderilmez | 14.11.2026 | [ADR-125](adr/ADR-125-ic-hazirlik-paketi.md) |
| ADR-126 | ÖNERİ: CHF 300'e yalnız gerçek nakit ve onaylı bağlayıcı taahhüt sayılır; abonelik payı ve işlenmemiş çağrı ayrı izlenir — kullanıcı onayı bekliyor | 14.11.2026 | [ADR-126](adr/ADR-126-butce-tanimi-oneri.md) |
| ADR-127 | Avantaj envanteri izinli kayıtlardan kodla çıkarılır; doğrulanmış / geliştirilebilir / varsayım; keşfi daraltmaz | 14.11.2026 | [ADR-127](adr/ADR-127-avantaj-envanteri.md) |
| ADR-128 | Kanıt düzeyleri ayrı (ödeme > sözleşme > bütçe > duyuru > ilan); toplu talep kodla kategori başına alıcıyla ölçülür; yedi günlük kalite ölçümü | 14.11.2026 | [ADR-128](adr/ADR-128-toplu-talep.md) |
| ADR-129 | Toplu talepte tekilleştirme, çerçeve tavanı ve aykırı değer toplamdan çıkar, kesilen günler tamamlanır; erişilebilirlik ölçütleri ve dört keşif açısı | 14.11.2026 | [ADR-129](adr/ADR-129-talep-veri-kalitesi.md) |
| ADR-130 | Talep ≠ kâr: kartta neden biz, ilk adım ≤ CHF 20, kademeli yol; toplam sermaye fırsatı elemez; beceri yalnız tam ölçek ve özgün eşikle geçer | 14.11.2026 | [ADR-130](adr/ADR-130-erisilebilirlik-ve-iki-asamali-sinama.md) |
| ADR-131 | İki gelir motoru CASHFLOW/SCALE mevcut iki sepete eşlendi; kartta motor ve 14 soru alanı; ilk satışa yakınlık ile uzun vade potansiyeli ayrı ölçülür; beceri seçimi yetenek zincirine göre | 14.11.2026 | [ADR-131](adr/ADR-131-iki-gelir-motoru.md) |
| ADR-132 | Küresel keşif: coğrafi önyargı ölçülür (bölge kapsamı 1/13); kartta ülke başına ayrı kanıt, benzerlik kanıt değil; Apple ve World Bank koşul nedeniyle kullanılmaz, Eurostat/US Census taslak | 14.11.2026 | [ADR-132](adr/ADR-132-kuresel-kesif.md) |
| ADR-133 | Özel sektör kanıt türleri ayrı (satıcı fiyatı ödeme değildir); 'araştırılmadı' ≠ 'talep yok'; net sıfır soru takası; Eurostat/World Bank/US Census lisansları veri seti düzeyinde | 14.11.2026 | [ADR-133](adr/ADR-133-ozel-sektor-kanit-turleri.md) |
| ADR-134 | Üretim sınavları mevcut teslimat hattıyla: sabit, gizli, referansla geçilebilirliği doğrulanmış testler; yöntemli/yöntemsiz iki kol | 14.11.2026 | [ADR-134](adr/ADR-134-uretim-sinavlari.md) |
| ADR-135 | Geç lease yenilemesi (token değişmemişse); sınav bileşenleri tam üst veriyle beceri; güvenli çok dosyalı teslimat; n8n ve çok dosyalı sınav; ticari kör karşılaştırma | 14.11.2026 | [ADR-135](adr/ADR-135-beceri-ve-karsilastirma.md) |
| ADR-136 | Test edilmiş bileşenler tek ürüne birleştirildi (entegrasyon testli prototip); ticari doğrulama soruları öncelikli; lease yenilemesi koşullu ve eşzamanlılıkta güvenli | 14.11.2026 | [ADR-136](adr/ADR-136-birlestirme-ve-dogrulama-onceligi.md) |
| ADR-137 | Kota ölçümü: Claude/Codex çağrılarının yeni girdi, önbellek yazma/okuma, çıktı ve ikincil model dökümü denetim kaydına; pay ve maliyet hesabı değişmedi | 14.11.2026 | [ADR-137](adr/ADR-137-kota-olcumu.md) |
| ADR-138 | Sistemin ticari doğrulama soruları genel öğrenme ve ölçümden önce; durdurulmuş girişime dayanan soru en sonda; yalnız sıralama | 15.11.2026 | [ADR-138](adr/ADR-138-ticari-dogrulama-sirasi.md) |
| ADR-139 | KARAR (MBS-006 §2, 18.11.2026): Model belirteç payı Gateway'de de denetlenir; uçuştaki çağrı rezervasyonla sayılır ve kalan pay rezervasyona yetmiyorsa çağrı gönderilmez, görev düşmeden bekler; yalıtılmış deney kullanımı onaylı içe aktarmayla merkezî deftere girer; pay değerleri değişmez | 17.11.2026 | [ADR-139](adr/ADR-139-gateway-pay-denetimi-ve-deney-muhasebesi.md) |
| ADR-140 | KARAR (MBS-006 §2, 18.11.2026): Kendi kaydından kodla tespit edilen eksiklik karar kaydına ve olağan yoldan göreve dönüşür; model önerisini kod doğrular, yalnız geri alınabilir işaret uygulanır; sonuç, ders ve sonraki karar kodla yazılır | 17.11.2026 | [ADR-140](adr/ADR-140-otonomi-dongusu.md) |
| ADR-141 | Takvim tabanlı asgari hedef: Aralık 2026–Şubat 2027 her ay ≥ CHF 2.000 faaliyet kârı ve 90 günde ≥ CHF 6.000; ekonomik misyon en yüksek sürdürülebilir risk ayarlı değer (CHF 2.000 taban, tavan değil); ADR-028 değişmez; yetki doğurmaz | 18.11.2026 | [ADR-141](adr/ADR-141-takvim-hedefi-aralik-2026.md) |
| ADR-142 | KARAR (MBS-006 §2, 18.11.2026): MENTIS kendi deposu için yama önerir (anlık kopya, gizli kabul, sandbox); uygulamaz, kabul kullanıcı onayıyla | MBS-005 §4 | §16 |
| ADR-143 | ÖNERİ: ticari kanıt türlü iddialarla değerlendirilir; model türü yalnız düşürebilir; ödeme kanıtı bağımsız doğrulama ister; eski hatalı hüküm aynı raporla yetkili karar yoluyla düzeltilir; MENTIS bilinmeyen için kendi sorusunu yazar, kod doğrular | 18.11.2026 | [ADR-143](adr/ADR-143-ticari-kanit-turleri.md) |
| ADR-144 | ÖNERİ: Apify, Action Gateway'de PUBLIC salt-okuma aracıdır; çalıştırma öncesi en kötü maliyet ayrılır, hesap+defter ≤ 25 USD; sınırlı izinli Actor; anahtar yalnız Anahtar Zinciri'nde | 18.11.2026 | [ADR-144](adr/ADR-144-apify-veri-toplama.md) |
| ADR-145 | KABUL: model önerisi durdurulmuş girişimi açamaz (yalnız `ventures devam`, actor user); korunan kullanıcı projeleri (GLADSHEIM) MENTIS girişimi olamaz; kaynak koruması MENTIS yükünü azaltır, başka süreç kapatmaz | 19.11.2026 | [ADR-145](adr/ADR-145-girisim-koruma-ve-kaynak.md) |
| ADR-146 | ÖNERİ: girişim başına kalıcı ticari defter (kırpılmaz; kilidi yalnız kullanıcı açar); muhasebede pay / liste fiyatı / gerçek gider ve ana / ikincil model ayrı, ölçülmeyen None; aynı soru ≤14 gün içinde yanıtlandıysa model çağrılmaz | 19.11.2026 | [ADR-146](adr/ADR-146-ticari-defter-muhasebe-yonlendirici.md) |
| ADR-147 | ÖNERİ: otonom mühendislik ritmi yalnız MENTIS kökenli B kalemini seçer; gizli kabul testleri yama yokken ayrı rolde yazılır; yama uygulanmaz; ürün hattı iç yapıttır; O-3 talep paketi CHF 0 / 21 gün, yayın kullanıcıda | 19.11.2026 | [ADR-147](adr/ADR-147-otonom-muhendislik-ve-urun-hatti.md) |
| ADR-148 | ÖNERİ: gövdeli salt-okuma kamu API sorgusu Action Gateway aracıdır (Fetch yalnız GET kalır); yetenek keşfi yalnız yönlendiricinin araç bulamadığı iddialardan doğar, registry yalnız okunur, hiçbir paket kurulmaz | 19.11.2026 | [ADR-148](adr/ADR-148-kamu-api-ve-yetenek-kesfi.md) |
| ADR-149 | ÖNERİ: araç kataloğu çalışma anında kayıtlardan türetilir (kodda iddia→araç tablosu yok); seçimi planlama modeli katı JSON ile yapar ("yok" geçerli), kod katalog/şema/kamu-veri denetimi yapar, yürütme sonraki adımda geçitten; doğrulanan sonuç SOURCE_CLAIM olarak hafızaya, ritim aktörüyle yeni karara | 19.11.2026 | [ADR-149](adr/ADR-149-calisma-aninda-arac-secimi.md) |
| ADR-151 | ÖNERİ: ilke yükleme deneyi (MBS-013 §4): öğrenme görevleri görev kimliğinin özetiyle `kontrol`/`ilgili` kollarına atanır; `ilgili` kolda soru sorgu olarak verilir ve ZAYIF ilke oransal ilgi eşiğinin altındaysa yüklenmez; doğruluk denetimi kolu görmez; ≥20/kol, %90 aralık kuralıyla benimse/geri al/sürdür; otomatik değişiklik yok | 20.11.2026 | [ADR-151](adr/ADR-151-ilke-yukleme-deneyi.md) |
| ADR-152 | ÖNERİ: talep hattı (MBS-015): VEN-TALEP-HATTI iç hat kaydını yalnız kullanıcı yazar (aşama IC_HAT, ticari zincir dışı); MENTIS yayımlanmış ve bütçesi görünen taleplere kendi ritminde İÇ fırsat kartı yazar; yapısal alanları kod doldurur, olgusal model alanları birebir alıntıyla, bütçe "kaynak beyanı — ödeme kanıtı değil"; hiçbir şey gönderilmez | 20.11.2026 | [ADR-152](adr/ADR-152-talep-hatti.md) |
| ADR-153 | KARAR: günlük çalışma disk eşikleri ölçüme göre (21.11.2026: kalıcı ~0,06 GiB/gün, tepe ~1,9 GiB): BASKI 10, KRITIK 6, bekçi 2,5 GiB; <1,5 GiB salt okuma, >3 GiB dönüş; yedek ön koşulu; geçiş eşiği 15 değişmez | 21.11.2026 | [ADR-153](adr/ADR-153-gunluk-disk-esikleri-salt-okuma.md) |
| ADR-066 | Teslimat hattı: kabul testleri modele gösterilmez; yalıtılmış koşu; kanıt kaydı; değerlendirmede ayrı boyut | 11.11.2026 | [ADR-066](adr/ADR-066-teslimat-hatti-ve-kanit.md) |
| ADR-065 | Fırsat değerlendirmesi boyut boyut (tek skor yok, kanıtsız boyuta sayı yok); deney ölçütleri başlamadan sabitlenir | 11.11.2026 | [ADR-065](adr/ADR-065-firsat-degerlendirme-ve-deney-kaydi.md) |
| ADR-064 | İlk gerçek keşif kaynağı (Hacker News resmî API, serbest iş talepleri); dinamik okuma adımları; ilan = `HYPOTHESIS` | 11.11.2026 | [ADR-064](adr/ADR-064-ilk-gercek-kesif-kaynagi.md) |
| ADR-063 | Arşivden modele tek alıntı kapısı; `CONFIDENTIAL` yalnızca adı yazılı sağlayıcıya; kaynak göstermeyen profil maddesi yazılmaz | 11.11.2026 | [ADR-063](adr/ADR-063-arsivden-modele-alinti-kapisi.md) |
| ADR-062 | Arşivin yerel dizini (FTS5, şifreli diskte), sır taraması, kaynak kademesi (`LOCAL_ONLY` varsayılan) | 11.11.2026 | [ADR-062](adr/ADR-062-arsiv-yerel-dizin-ve-sir-taramasi.md) |
| ADR-061 | Hizmet alanını sistem bulur; gönderim kimliğini sistem kurar; arşiv modele iki kademeyle açılır; the operating company yetkilisi kaydı | 11.11.2026 | ADR-061 (private) |
| ADR-060 | İlk gerçek model: yerel Claude Code başsız kip (`claude -p`), araçsız; liste fiyatı bütçeye yazılır | 11.11.2026 | [değerlendirme](hedef-degerlendirme.md) |

**Kesinleşmemiş ama önerilmiş:** Tauri 2/React/TypeScript/Rust/Python; yerel SQLite + yetkili cloud PostgreSQL; Temporal/LangGraph/Graphiti/Mem0/Cedar/OPA; varsayılan R0–R4; 30 günlük rolling dönem; kesin Gün 0; müşteriye otomatik iletişim limitleri; bulut maliyeti ve yedekleme sağlayıcısı. Bunları **[ADAY] / [DOĞRULANACAK]** olarak tut.

**Bu sürümde kapsam dışı:** ayrı JARVIS konuşan persona, AR/VR/holografik platformun üretim sürümü, fiziksel dünyaya erişim için yetkisiz donanım, yasal/etik sınırların aşılması, “kesin gelir garantisi”, kendi kendine sınırsız bütçe/izin artırımı. Gelecekte MENTIS çekirdeğinden faydalanabilecek kapsamlı çoklu cihaz algılama ve desteklenen ortam/device kontrolü için uzatma noktaları bırakılır.
