# ADR-152 — Talep hattı: yayımlanmış, bütçesi görünen taleplere iç fırsat kartı (MBS-015)

**Durum:** ÖNERİ (v22, adim/v22-talep). Hattı açmak kullanıcı kararıdır (`ops/talep-hatti-kaydet.sh`).

## Bağlam
Kullanıcı talimatı: MENTIS kendi ritminde, yayımlanmış ve bütçesi görünen taleplere iç cevap hazırlasın. Dış etki yok: hiçbir şey gönderilmez, yayımlanmaz, satın alınmaz. Ürün/MVP ve yeni girişim fikri yok. Korunan projeler (GLADSHEIM, HUMAN AGENCY) ve VEN-SUREKLI-TEST dokunulmaz.

## Karar
1. **Anahtar:** `VEN-TALEP-HATTI` (origin USER, aşama `IC_HAT`) kaydını yalnız kullanıcı yazar (`mentis ventures talep-hatti-kaydet`). Kayıt yoksa hat görev üretmez. `IC_HAT` ticari doğrulama zincirinin DIŞINDADIR: `autonomy.STOP_STAGES` içinde (araştırma turu, durdurma önerisi, defter kilidi yok), model önerisi onu yazamaz, kritik-eksik kapısı ve toplam tahmin onu görmez.
2. **Besleme:** mevcut SRC-UK-CF, SRC-REMOTIVE, SRC-HN sinyalleri. Uygunluk yalnız kodda: süresi geçmemiş (kapanış tarihi gelecekte; yoksa son 30 günde görülmüş), korunan proje metni değil, kartlanmamış.
3. **Kanıt:** bütçe yalnız kaynağın YAPISAL alanından (OCDS `tender.value` + para birimi; Remotive `salary` alanı) "kaynak beyanı bütçe — ödeme kanıtı değil" etiketiyle, mevcut `ayrilmis_butce` düzeyi (ADR-128). `evidence.evaluate` eşikleri ve fiyat/ödeme kuralı DEĞİŞMEDİ.
4. **Döngü** (mevcut `gen_ogrenme_gunluk` / `run_ogrenme_isle`, saatlik tik; yeni ritim yok): seçim (en çok 10, gerekçeli) → kart (kayıt başına) → [CHF değilse ADR-149 ile model döviz aracı seçer; kod CHF = tutar × kur hesaplar] → TEKLIF_HAZIRLA ise iç taslak (günde ≤3, `gönderilmez; iç taslak`) → haftalık en iyi 5 (panel + dosya).
5. **Kod ↔ model:** alıcı, bütçe, para birimi, son tarih, kaynak bağlantısı KODLA doldurulur. Modelin yazdığı olgusal alanlar (istenen iş, katılım şartları) bildirim metninden birebir alıntıyla gelir; alıntı metinde yoksa alan "kaynakta yok" olur. Kart "taslak; teslim edilebilirlik doğrulanmadı (I-27)" der.
6. **Sınırlar:** günlük model çağrısı tavanı 16 (seçim 1 + kart ≤10 + döviz seçimi ≤2 + taslak ≤3), haftalık sunum +1. Günde en çok bir dönüşüm/para birimi, ≤2 para birimi.
7. **Kalıcılık:** `talep_kartlari` (göç 0044; geri dönüş `docs/notlar/MBS-015-geri-donus-0044.sql`). Kullanıcı kararı: `mentis talep karar <kart> KABUL|RET --not "..."`.
8. **İşaretler:** enjeksiyon benzeri metin kartta işaretlenir (engelleme yok); Pulse'ın "çökme döngüsü" ile FAILED yaptığı görev panelde uyarı olarak görünür.

## Sınır
`built` + `functional` (sahte saat/model/ağ). `reliable` ve `value_verified` değil: kart doğrulanmış teklif ya da gelir değildir.
