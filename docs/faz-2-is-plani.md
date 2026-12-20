> MENTIS Şartnamesi v1.1 · [Yol haritası](24-yol-haritasi.md) · [Faz 1 iş planı](faz-1-is-plani.md) · [Dizin](../README.md)

# Faz 2 iş planı — İki ince dilim ve ölçüm

**Amaç:** MENTIS'in ilk kez işe yarar bir şey yapması. Faz sonunda iki akış baştan sona çalışır: CORE'da bir proje görevi, VENTURES'ta gerçek bir açık talepten teklif taslağına giden hat. İkisi de gerçek Guardian, gerçek Pulse ve gerçek kanıt kaydı üzerinden yürür.

**Ön koşul:** Faz 1 kapılarının tamamı geçmiş. `O-17` (model sağlayıcılarına gidebilecek veri sınıfları) kapanmış; kapanmadıysa yalnızca `PUBLIC` ve `INTERNAL` veri modele gider. `O-05` (işlem eşikleri) kapanmış; kapanmadıysa `risk_rules.yaml` eşikleri `null` kalır ve her ücretli model çağrısı para hareketi olarak onay ister (§5.10).

**Kapsam sınırı:** Gerçek dış gönderim yok. VENTURES dilimi Guardian dış iletişim kapısında **durur**; ilk gerçek teklif Faz 3'tedir. Tek model sağlayıcısı, tek resmî kaynak, tek senaryo.

**Maliyet:** Bu fazda ilk kez ücretli model çağrısı yapılır. Her çağrı Budget Governor'dan rezervasyon alır; aylık toplam ADR-032 sınırına göre izlenir ve raporlanır.

## Adımlar

| # | Adım | Teslim edilen | Kapı |
|---|---|---|---|
| 1 | Model Gateway | Sağlayıcı izin listesi; veri sınıfı denetimi (`egress_matrix.yaml`); maliyet rezervasyonu; çağrı kaydı; gereksiz alanların çıkarılması | G17, G42 |
| 2 | Fetch Gateway ve ağ kısıtı | Salt-okuma web erişimi; kimlik bilgisi taşımama; Work Plane'de doğrudan ağ kapalı (`O-36` yöntemi doğrulanmış) | G42 |
| 3 | Güvenilmeyen içerik işleme | Web/README/belge içeriği "veri" olarak işaretli; zararlı talimat fixture seti | G13 |
| 4 | Asgari Memory | Ham arşiv işaretçisi; karar günlüğü; tam metin arama; her kayıtta sınıf, kapsam, kaynak ve geçerlilik zamanı | G09, G10, G11 |
| 5 | Silme zinciri | Tombstone; arama dizini ve türetilmiş kayıtlardan silme; geri yüklemede geri gelmeme | G12 |
| 6 | Source Registry ve ilk kaynak | Kaynak kayıt alanları; tek resmî açık talep kaynağının adaptörü (erişim koşulları resmî dokümandan okunmuş) | G15 |
| 7 | Araştırma döngüsü | Bütçe, süre ve derinlik sınırı; durma kuralı; kaynaklı bulgu kaydı | G16 |
| 8 | Capability kabul hattı | Yeni depo/araç için izole değerlendirme; Tool Manifest; sürüm sabitleme; lisans kaydı | G14 |
| 9 | Kaynak tahsisi | Korunmuş hedefe ayrılmış kapasite; ertelenen işin görünür raporu | G39 |
| 10 | Asgari bildirim | Tek olay = tek bildirim; kritik/bilgi ayrımı | G37 |
| 11 | **CORE dilimi** | Hedef → geçmiş kararı bul → araştır → yerel proje dosyası değişikliği → bağımsız test → kesinti ve devam → kullanıcı kabulü | G21 |
| 12 | **VENTURES dilimi** | Kaynak sinyali → şirket tekilleştirme → niyet kanıtı (G23) → iletişim izni kaydı (G24) → ülke/kanal politikası denetimi (G38) → fizibilite (G25) → teklif taslağı → Guardian kapısında bekleme | G23, G24, G25, G38 |
| 13 | EVOLUTION temel ölçümü | Korunan test seti; aynı araştırma görevinin iki yöntemle koşulması; kalite/maliyet kaydı | G19 |
| 14 | Uçtan uca gösterim | İki dilimin de temiz ortamda baştan sona koşması; faz raporu | tümü yeniden |

Faz 2'nin kapı kümesi `docs/23-test-kapilari.md` tablosunda "İlk faz = 2" olanlardır; `tools/check_spec.py` denetler.

## Bu fazda verilecek kararlar

- İlk model sağlayıcısı ve modeli: en az iki adayın aynı görev setinde kalite/maliyet karşılaştırması (`O-23`).
- İlk resmî açık talep kaynağı: erişim koşulları doğrulanmış adaylardan (§9.5; doğrulama durumu [`kaynak-dogrulama.md`](kaynak-dogrulama.md)).
- İlk hizmet alanı: `O-21`. VENTURES dilimi bu karar olmadan anlamlı bir fizibilite denetimi yapamaz.
- `EŞİK` türündeki kapıların (G10, G15, G23, G37) ilk ölçümleri ve kayıtlı eşikleri (`O-35`).

## "Bitti" tanımı

- Faz 2 kapılarının senaryo setleri kayıtlı ve geçiyor; Faz 1 kapıları regresyon olarak hâlâ geçiyor.
- CORE dilimi için kullanıcı kabul kaydı var.
- VENTURES dilimi en az bir gerçek, kaynaklı fırsatı teklif taslağına kadar götürmüş; taslak gönderilmemiş.
- Faz boyunca harcanan tutar raporlanmış ve ADR-032 sınırının altında.
- Rapor `built / functional / reliable` ayrımıyla; `value_verified` yalnızca CORE dilimi için ve yalnızca kullanıcı kabulüne dayanarak.
