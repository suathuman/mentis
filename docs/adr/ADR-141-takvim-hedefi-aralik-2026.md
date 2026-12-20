# ADR-141 — Takvim tabanlı ticari hedef: Aralık 2026 – Şubat 2027, her ay en az CHF 2.000 faaliyet kârı

**Durum:** KARAR. Kullanıcı MBS-006 §2'de (18.11.2026) yazılı olarak onayladı; MBS-007 §2 (18.11.2026) ekonomik misyonu ekledi (aşağıda). ADR-028'i değiştirmez, ona ek bir hedeftir. Kullanıcı adına imza üretilmedi; onayın kaynağı kullanıcının yazılı brief metnidir.
**İlgili:** ADR-028 (90. gün CHF 2.000, 180. gün CHF 5.000 aylık faaliyet kârı; dokunulmaz), `docs/15-finance.md` §15.1 (faaliyet kârı tanımı), `docs/25-acik-kararlar.md` O-02 (ticari Gün 0) ve O-37 (Gün 0 gecikme sınırı), CLAUDE.md "Dokunulmazlar" 3.

## Bağlam
- ADR-028'in iki hedefi **Gün 0**'a göre sayılır. Gün 0 (O-02) hâlâ açık. Öneri, Guardian onaylı ilk gerçek teklifin gönderildiği an. 17.11.2026 itibarıyla gönderilmiş gerçek teklif yok, yani 90. gün saati henüz başlamadı.
- Kullanıcı MBS-004'te takvime bağlı, daha iddialı bir hedef verdi:
  - 30.11.2026'ya kadar gerçek ticari çalışma kapasitesi;
  - Aralık 2026, Ocak 2027 ve Şubat 2027'nin her birinde en az CHF 2.000 net faaliyet kârı (toplam CHF 6.000);
  - 180. gün hedefi (CHF 5.000/ay) korunur.
- Kural: hedef sayıları ancak karar kaydıyla ve kullanıcı onayıyla değişir. Bu ADR de bu yüzden metni değiştirmiyor; öneriyi ayrı kaydediyor.

## Karar (önerilen)
1. **Yeni ek hedef (T-1):** başlangıç 01.12.2026; her takvim ayında en az CHF 2.000 faaliyet kârı **ve** ilk 90 günde (üç dönem) toplam en az CHF 6.000.
   - İkisi ayrı ölçülür: bir ayın fazlası diğer ayın eksiğini aylık eşikte kapatmaz; toplam eşik ayrıca raporlanır.
   - Bunlar hedeftir, gelir garantisi değildir.
   - Ölçüm dönemleri: 01.12.2026–31.12.2026, 01.01.2027–31.01.2027 ve 01.02.2027–28.02.2027.
   - Saat dilimi: Europe/Zurich; para birimi: CHF.
   - Tanım `docs/15` §15.1'deki faaliyet kârıdır: tanınan faaliyet geliri − satılan hizmetin/ürünün maliyeti − uygun faaliyet giderleri.
   - CHF 2.000 bir alt eşiktir, üst sınır değildir.
2. **Kapasite kilometre taşı (T-0), 30.11.2026:** BUILT/FUNCTIONAL olarak ölçülür, kârla karıştırılmaz. Dört koşulun hepsi gerekir:
   - canlı sistemin bekleyen dört değişiklikle (kota ölçümü, ticari öncelik, pay denetimi, otonomi döngüsü) çalışması;
   - en az bir otonom ticari doğrulama döngüsünün tarihli bir kararla bitmesi;
   - teklif ve teslimat için gereken izinlerin karar paketinde hazır olması;
   - fatura ve tahsilat yolunun tanımlanması.
3. **ADR-028 değişmez.** 90. ve 180. gün hedefleri Gün 0'a göre sayılmaya devam eder. T-1, Gün 0'dan bağımsız takvim hedefidir. İkisi aynı raporda ayrı satırlarda gösterilir.
4. **Ayrı tutulacak sayılar** (her biri ayrı satır; biri diğerinin yerine geçmez):

   | Sayı | Ne zaman sayılır | Kanıt |
   |---|---|---|
   | Tahsilat | Para hesaba geçtiğinde | Banka kaydı |
   | Ciro | Tanınan gelir | Fatura ve muhasebe politikası |
   | Maliyet | Gerçekleşmiş gider | Gider belgesi |
   | Doğrudan maliyet | Satılan işe doğrudan bağlı gider (sağlayıcı ücreti, teslimat aracı) | Gider belgesi |
   | Abonelik payları | Ortak araç ve model aboneliklerinin işe dağıtılan payı (dağıtım yöntemi `docs/15` §15.1'de açık) | Abonelik faturası + dağıtım anahtarı |
   | Faaliyet kârı | Ciro − doğrudan maliyet − abonelik payları − diğer faaliyet gideri | Ay sonu kapanışı |
   | Vergiler | Ayrı satır; faaliyet kârı vergi öncesidir (`docs/15` §15.1) | Vergi kaydı / uzman görüşü |
   | Nakit akışı | Hesabın dönem içindeki net hareketi | Banka hareketi |
   | Tahmin | Kanıt düzeyiyle birlikte | Kesin sayıların içinde gösterilmez |

5. **Yetki doğurmaz.** Hedef harcama, iletişim, yayın ya da taahhüt yetkisi vermez.
   - Aylık toplam harcama sınırı (CHF 300, her şey dahil) değişmez.
   - Dış her işlem Guardian ve kullanıcı onayından geçer.
6. **Ay sonu gözden geçirmesi.** Her ölçüm döneminin bitişinden sonraki ilk 3 iş günü içinde hedef ile gerçekleşen karşılaştırılır.
   - Eksiklik şu başlıklardan biriyle teşhis edilir: talep, dönüşüm, fiyat, teslimat, nakit, maliyet.
   - Hedef sessizce düşürülmez; değişiklik yine bir ADR ister (`docs/24` §24.5 ile aynı ilke).

## Kullanıcının karar vermesi gerekenler
- **K1.** T-1'in kabulü: MBS-006 §2 ile verildi (18.11.2026).
- **K2.** Kapandı (MBS-006 §2, kullanıcının sözü: "Yeni takvimin 180. günü: aylık CHF 5.000 hedefi. Yeni takvim ile önceki gerçek ticari döngüye bağlı hedef takvimini birbirinden ayır."). Yeni takvimde 01.12.2026 = 1. gün, 180. gün = 29.05.2027: o ayın faaliyet kârı ≥ CHF 5.000 hedefi (T-2). ADR-028'in Gün 0'a bağlı 90./180. gün hedefleri ayrı satırda aynen sürer; biri diğerinin yerine geçmez.
- **K3.** Tüzel kişi — kayıtlardan değerlendirme (salt-okuma, 17.11.2026; yeni şirket, vergi ya da muhasebe kararı alınmadı):
  - Sözleşme ve fatura tarafı zaten karar altında: **the operating company** (ADR-033, O-03 kapalı). T-1 kârı varsayılan olarak bu tüzel kişi adına sayılır.
  - Açık kalanlar değişmedi: O-30 (şirket statüsü, banka/ödeme hesabı erişimi, yetki devrinin imza ve sicil doğrulaması) ve O-31 (UK şirketinin İsviçre'den işletilmesinin vergi/muhasebe sonucu, uzman görüşü). Bunlar kapanmadan bağlayıcı işlemler R4 kalır (ADR-043).
  - Canlı `ledger_entries` (846 satır, salt-okuma) yalnız model kullanım giderini (rappen, görev yoluna bağlı) tutuyor; tüzel kişi alanı, fatura ya da tahsilat kaydı yok. Gelir tarafının muhasebesi henüz kurulmadı.
  - Kullanıcının kararı: ADR-033'ün T-1 için de geçerli olduğunu teyit etmek; O-30 için resmî kayıt ve hesap erişim kanıtını sağlamak.

## Değerlendirilen alternatifler
- **ADR-028'i doğrudan değiştirmek:** reddedildi. Dokunulmaz bir karar ve kullanıcı imzası yok.
- **Takvim yerine Gün 0'a göre ilk 90 gün:** reddedildi. Gün 0 başlamadığı için hedef ölçülemez kalır; kullanıcı açıkça takvim ayları verdi.

## Sonuçlar
- Mission Control'de hedef satırı iki ayrı göstergeye ayrılır: ADR-028 ve T-1. Bu henüz uygulanmadı.
- Fırsat sıralaması T-1'e göre ilk satışa uzaklığı (müşteri sayısı, fiyat, satış döngüsü, teslimat kapasitesi) ağırlıklandırabilir. Bunun için de ayrı karar ve ölçüm gerekir.

## Kapanma kanıtı
- Kullanıcı imzası.
- Her ölçüm dönemi için ay sonu kapanış kaydı (tahsilat, ciro, maliyet, faaliyet kârı, nakit akışı, ayrı satırlar).

## MBS-007 eki (18.11.2026): ekonomik misyon — taban, tavan değil
Kullanıcı kararı (MBS-007 §2), dört ayrı alan olarak kaydedilir; biri diğerinin yerine geçmez:

| Alan | İçerik | Niteliği |
|---|---|---|
| **Misyon (optimizasyon amacı)** | Güvenlik, kaynak, hukuk, kalite ve risk sınırları içinde mümkün olan en yüksek **sürdürülebilir, risk ayarlı** ekonomik değer; para kazanma kapasitesinin kendisinin büyütülmesi | Amaç; sayı değil |
| **Asgari hedefler (taban)** | Yeni takvim: T-1 Aralık 2026, Ocak 2027, Şubat 2027 her ay ≥ CHF 2.000 faaliyet kârı ve 90 günde ≥ CHF 6.000; T-2 yeni takvimin 180. günü (29.05.2027) aylık ≥ CHF 5.000. Önceki takvim (ayrı satır): ADR-028 90. gün CHF 2.000, 180. gün CHF 5.000/ay, Gün 0'a göre | Hedef; garanti değil |
| **Uzun vadeli vizyon** | Aylık CHF 10.000, 20.000, 30.000 ve kanıt elverdiğinde daha yüksek faaliyet kârı | Yön; tarih ve garanti atanmaz |
| **Tahmin** | Girişim ve fırsat başına beklenen değer; kanıt düzeyiyle birlikte | Tahmin; gerçekleşen sayıların içinde gösterilmez |
| **Gerçekleşen** | Tahsilat, ciro, doğrudan maliyet, abonelik payları, faaliyet kârı, vergi sonrası net kâr, kullanılabilir nakit (§4 tablosu; vergi sonrası net kâr ayrı satır) | Ölçüm; yalnız kanıtla |

Davranış kuralları:
1. **CHF 2.000 tavan değildir.** Fırsat değerlendirmesi, sıralama ve grafikler bu sayıyı üst sınır olarak kullanmaz. Daha yüksek potansiyelli gerçekçi bir fırsatın kapsamı bu hedef yüzünden küçültülmez.
2. **Taban karşılandığında** keşif durmaz: mevcut işin kârı optimize edilir, daha yüksek potansiyelli girişimler araştırılır, kanıtlanmış işler ölçeklenir, yeni gelir kaynakları açılır. Kanıtlanmış bir işin kalitesi ve kârı yeni girişimler için riske atılmaz.
3. **Taban karşılanmadığında** yapay gelir, kontrolsüz harcama, yanıltıcı vaat, aşırı risk ya da kalitesiz ürün yoluna gidilmez. Açık, ay sonu gözden geçirmesinde (§6) gerçek nedeniyle teşhis edilir ve daha güçlü strateji kararı yazılır.
4. **Yeniden yatırım:** başarılı girişimin kullanılabilir kârının bir bölümü yeni fırsatlara ancak vergi, iade, borç, faaliyet gideri ve yeterli nakit rezervi düşüldükten sonra ve Guardian sınırları içinde yönlendirilir. Bu ek yeni harcama yetkisi doğurmaz; aylık CHF 300 sınırı (CLAUDE.md Dokunulmazlar 3) değişmez. Yeniden yatırım oranı ve nakit rezervi ayrı bir karardır `[DOĞRULANACAK]`.
5. **Portföy:** CASHFLOW ve SCALE hatları birbirini beklemez; kaynak tahsisi beklenen uzun vadeli net kâr, talep kanıtı, ilk tahsilata süre, teslimat kapasitesi, başlangıç sermayesi, başarısızlıktaki kayıp, alternatiflerin değeri, tekrarlanabilirlik, rekabet avantajı, ölçeklenebilirlik ve korunan CORE hedeflerine göre yapılır (ADR-087 tahsis çerçevesi içinde).
6. **Kanıt düzeyleri ayrıdır:** pazar büyüklüğü < yayımlanmış fiyat < ödeme niyeti < gerçekleşmiş satın alma < kendi tahsilatımız. Model çıkarımı tek başına "yüksek potansiyel" ya da "yüksek başarı olasılığı" etiketi veremez (uygulama: `domains/ventures/scoring.py` `EVIDENCE_LADDER`, MBS-007 v14).
