# MBS-007 — Tek onay paketi (18.11.2026)

**Durum:** öneri; hiçbir maddesi uygulanmadı. Her madde ayrı onaylanabilir ("O-1 evet, O-3 hayır" yeterli). Onay gelmeyen madde kapalı kalır.

## O-1. v14 dağıtımı (ticari döngü + kanıt türleri + ADR-141 eki)
- Kod ve belge farkı 0bc6603'e göre (dal `adim/ticari-dongu`):
  1. **Daralan araştırma:** "kanıt yetersiz" sonucu sonrası aynı soru tekrar gitmez. Kod, düşen ölçüte göre sabit bir daraltma ekler (kaynaklı fiyat ya da ödeme kanıtı); en çok 3 tur; sonra karar kullanıcı paketine (C) gider. Kesik girişim adı yarım kelimeyle web'e gitmez.
  2. **Kanıt türleri ayrı (§5):** her fırsat bir kanıt türü (`kamu_alim_cagrisi`, `serbest_is_talebi`, `is_ilani`, `belirsiz_ilan`) ve merdivende bir düzey taşır (pazar büyüklüğü < yayımlanmış fiyat < ödeme niyeti < gerçekleşmiş satın alma < kendi tahsilatımız). Hiçbir ilan "gerçekleşmiş satın alma" sayılmaz. Dağılım öz değerlendirmenin kanıt satırına girer.
  3. ADR-141 KARAR + MBS-007 ekonomik misyon eki; ADR-139/140/142 dizinde KARAR (MBS-006 onayı).
- Geçiş: MBS-006'daki aynı kapılar (tam test `/Users` altında, yedek + doğrulama + tatbikat, ağaç eşitliği, 30 dk gözlem, otomatik geri dönüş). Commit kancası atlanmaz.
- Şema değişmez (43). Puanlayıcı sürümü 3 → 4: mevcut 90 fırsat bir sonraki olağan puanlama koşusunda yeniden puanlanır (canlı veritabanına elle yazım yok; eski puan kayıtları silinmez, yeni sürüm eklenir).
- Canlı kopyada ölçülen bugünkü dağılım (79 aktif aday): iş ilanı 56, serbest iş talebi 14, resmî alım çağrısı 7, belirsiz 2. Ödeme niyeti düzeyinde 15 aday; gerçekleşmiş satın alma ve kendi tahsilatımız düzeyinde 0. Keşif büyük ölçüde iş ilanı topluyor.

## O-2. CORE için dar Codex izni (`PERM-CORE-MODEL-CODEX-YAMA`) — §9
| Alan | Öneri |
|---|---|
| Görev türü | Yalnız `patch_propose` (ADR-142 yama önerisi); başka CORE işi yok |
| Hedef | `GOAL-CORE` |
| Veri sınıfı | En çok INTERNAL: deponun anlık kopyasından seçilen ≤ 8 dosya (`patchwork.MAX_FILES = 8`) ve sınıf düşürme denetiminden geçmiş sorun metni. Özel arşiv, kişisel veri, sır, `.env`, anahtar yok (anlık kopya bunları zaten dışlar) |
| Kod erişimi | Model dosya okumaz; dosyaları Gateway istemle verir. Codex dış macOS kafesinde, boş geçici klasörde, araçsız çalışır (ADR-117) |
| Sınırlar | Günde 40 çağrı, eşzamanlılık 1, toplam maliyet CHF 1 (abonelik; ek ücret yok), otomatik risk tavanı R2 |
| Süre | 30 gün (18.12.2026'ya kadar), geri alınabilir, yeniden denetim zorunlu |
| Neden gerekli | CORE'un tek yazan model izni Claude; Claude payı dolunca yama hattı ve CORE işleri durur (18.11'de pilot 3,5 saat bekledi). Mevcut Codex izni yalnız VENTURES/PUBLIC araştırma içindir ve ilk pilot bu yüzden Guardian'da reddedildi (doğru davranış) |
| Vermediği | Web araştırması, canlıya yama uygulama, dosya yazma, yeni sağlayıcı, pay/bütçe artışı |

İmza: `mentis permission grant <dosya>` (kullanıcı). Dosya bu onaydan sonra hazırlanır.

## O-3. İlk ticari pilot için izin çerçevesi — §11
**Ön koşullar (izin değil, kanıt).** Bu maddeler `docs/25-acik-kararlar.md` O-30/O-31'den alındı; the operating company'nin güncel resmî kayıtları bu oturumda yeniden incelenmedi: bunlar kapanmadan aşağıdaki hiçbir madde yürümez (ADR-043: bağlayıcı işlem R4).
- O-30: the operating company'nin güncel şirket statüsü (Companies House kaydı), fatura kesebilecek banka/ödeme hesabına erişim kanıtı, yetki devrinin imzalı hâli `[DOĞRULANACAK]`.
- O-31: UK şirketinin İsviçre'den işletilmesinin vergi/KDV sonucu (uzman görüşü) `[DOĞRULANACAK]`.
- Fatura ve tahsilat yolu: hangi araçla fatura kesileceği ve tahsilatın nasıl kaydedileceği (bugün `ledger_entries` yalnız model giderini tutuyor).

**Önerilen sınırlar (kullanıcı doldurur ya da değiştirir):**
| Konu | Öneri |
|---|---|
| Girişim | Ticari döngünün DEVAM kararı verdiği ilk girişim (bugün aday: VEN-GLADSHEIM-SMM ya da VEN-SUREKLI-TEST); başka girişim için ayrı onay |
| Ülke | İsviçre (Deutschschweiz) ve/veya UK — seçim kullanıcının |
| Kanal | Yalnız tek kanal: ya kamuya açık iletişim adresine kişiselleştirilmiş e-posta, ya da bir pazar yerinde profil/teklif. Toplu gönderim, satın alınmış liste, sosyal medya otomasyonu yok |
| Hacim | En çok 20 ilk temas / hafta; her mesaj gönderilmeden önce Guardian onay ekranında görünür (ilk 10 mesaj tek tek kullanıcı onayıyla) |
| Fiyat yetkisi | Yalnız girişim kartında yazılı fiyat aralığı içinde teklif; aralık dışı, indirim ya da özel şart kullanıcıya |
| Taahhüt | Teslim süresi ≤ 30 gün, tek proje/aylık iptal edilebilir; garanti, cezai şart, münhasırlık yok; sözleşme imzası kullanıcıda (direktör) |
| Bütçe | Pilot başına en çok CHF 50 doğrudan gider; aylık CHF 300 toplam sınırı aynen |
| Veri koruma | Yalnız işletmelerin kamuya açık iş iletişim bilgisi. Soğuk B2B e-postanın İsviçre ve UK hukukundaki dayanağı bu pakette DOĞRULANMADI `[DOĞRULANACAK: birincil kaynak ya da uzman görüşü; doğrulanmazsa kanal yalnız pazar yeri teklifi olur]`; ilk mesajda vazgeçme yolu; yanıt vermeyen 2. mesajdan sonra listeden çıkar; kişi verisi SSD/Git'e girmez |
| Durdurma | 20 temasta 0 nitelikli yanıt; herhangi bir şikâyet; bir hukuki soru; bütçenin %80'i; kullanıcının `stop` komutu → kanal otomatik kapanır |
| Süre | 30 gün; sonra yeniden onay |

## O-4. Bekleyen kullanıcı işlemleri (izin değil)
- Dört otonomi ritminin imzası: `bash ~/Mentis/mbs007-pay/ritim-imzala.sh`.
- Ruki VM diski (%95 dolu, Ruki PostgreSQL 05.11'den beri açılmıyor): büyütme ya da imaj temizliği — ayrı risk kaydı; bu paket dokunmaz.
- MENTIS'in ilk yama önerisinin (`TASK-YAMA-53C408ACDC`) ana koda alınıp alınmayacağı: ayrı karar (canlıya otomatik yama yetkisi yok).
