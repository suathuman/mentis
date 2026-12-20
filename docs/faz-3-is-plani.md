> MENTIS Şartnamesi v1.1 · [Yol haritası](24-yol-haritasi.md) · [Faz 2 iş planı](faz-2-is-plani.md) · [Dizin](../README.md)

# Faz 3 iş planı — İlk gerçek ticari döngü

**Amaç:** İlk gerçek paranın kanıtlı biçimde izlenmesi: gerçek teklif → ücretli pilot → teslimat → fatura → tahsilat → mutabakat. 90 günlük ticari saat (`O-02`) bu fazda başlar.

**Ön koşullar — hepsi kapanmadan gerçek dış gönderim yapılmaz:**

- Faz 1 ve Faz 2 kapıları geçmiş.
- `O-30`: the operating company'nin statüsü, banka ve ödeme hesabı erişimi ve yazılı yetki devri doğrulanmış.
- `O-31`: Şirketin İsviçre'den işletilmesinin vergi/muhasebe sonuçları için uzman görüşü alınmış.
- `O-05`: Harcama, transfer ve alıcı sayısı eşikleri tanımlanmış.
- `O-21`: İlk hedef ülke/pazar ve dil seçilmiş; o ülkenin ticari iletişim kuralı resmî kaynaktan okunmuş (durum: [`kaynak-dogrulama.md`](kaynak-dogrulama.md)).
- `O-04`: Kullanılacak e-posta/CRM/ödeme hesapları ve gerçek dış gönderim kapsamı yetkilendirilmiş.

**Bu faz bir gelir vaadi değildir.** Satış gerçekleşmezse deney ve öğrenme sonucu kaydedilir; bu da geçerli bir faz çıktısıdır.

## Adımlar

| # | Adım | Teslim edilen | Kapı |
|---|---|---|---|
| 1 | Tüzel kişi yetkisi | `entity_officer_identity`; yetki devri kaydı; bağlayıcı işlemlerin R4 akışı | G45 |
| 2 | Gerçek dış gönderim | E-posta sağlayıcısı için Tool Manifest; sağlayıcı sandbox'ında idempotency ve mutabakat (Faz 1 idempotency kapısı gerçek sağlayıcıyla yeniden koşulur); ilk onaylı gerçek teklif | — |
| 3 | Pilot kapsamı | Kapsam, kabul ölçütü, fiyat ve iade koşulu yazılı; müşteri onayı kayıtlı | — |
| 4 | Teslimat ve kabul | Sürümlü teslimat; otomatik test; müşteri kabul kaydı | G26 |
| 5 | Fatura ve tahsilat | Fatura kaydı; ödeme olayının alınması; mükerrer webhook ve iade senaryoları; defter mutabakatı | G27 |
| 6 | Kâr hesabı | Yalnızca mutabakatı yapılmış kayıtlardan; tahmin ile gerçek ayrı; sistem maliyeti dahil | G28 |
| 7 | Deney kaydı ve zarar sınırı | Her ticari deney için önceden yazılı bütçe ve durma koşulu | G29 |
| 8 | Model kesintisi tatbikatı | Sağlayıcı kesintisi, hız sınırı ve zaman aşımında checkpoint; yalnızca izinli fallback | G18 |
| 9 | İlk canary ve geri alma | Bir becerinin yeni sürümü sınırlı trafikte; regresyonda geri alma | G20 |
| 10 | Proaktiflik ölçümü | Öneri sayısı, faydalı bulunma oranı, bildirim yükü; eşik kaydı | G22 |
| 11 | Olaydan öğrenme | Olay kaydı şablonu; her ciddi olaya bağlı regresyon testi | G40 |
| 12 | Gün 0 kaydı | İlk gerçek teklifin gönderim anı Gün 0 olarak kaydedilir; 90 ve 180. gün tarihleri hesaplanır | — |

Faz 3'ün kapı kümesi `docs/23-test-kapilari.md` tablosunda "İlk faz = 3" olanlardır; `tools/check_spec.py` denetler.

## Raporlama

Faz 3'ten itibaren her dönem raporu şunları ayrı gösterir (§15.3): pipeline değeri, imzalı sözleşme, kesilen fatura, tahsil edilen tutar, iade, mutabakatı yapılmış kâr, sistem maliyeti. Bunlardan yalnızca sonuncuya dayanarak "kâr" denir.

## "Bitti" tanımı

- Faz 3 kapılarının senaryo setleri kayıtlı ve geçiyor; önceki fazların kapıları regresyon olarak geçiyor.
- En az bir gerçek teklif Guardian onayıyla ve yetkili temsilci kuralına uygun gönderilmiş.
- Tahsilat olduysa: defterde mutabakatı yapılmış. Olmadıysa: neden olmadığı kanıtla kaydedilmiş ve bir sonraki deney tanımlanmış.
- `value_verified` yalnızca mutabakatı yapılmış tahsilat için iddia edilir.
