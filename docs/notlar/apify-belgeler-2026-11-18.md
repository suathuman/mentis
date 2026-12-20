# Apify — resmî belgelerden doğrulananlar (18.11.2026)

Kaynaklar:
- docs.apify.com/api/openapi.json (v2-2026-11-13);
- apify.com/pricing;
- docs.apify.com/platform/actors/running/runs-and-builds.md;
- docs.apify.com/platform/actors/development/permissions;
- kimlik doğrulama gerektirmeyen `GET /v2/store`.

Belgelerle doğrulanamayanlar `[DOĞRULANACAK]` olarak işaretli.

## Hesap (canlı okuma, 18.11.2026)
- **Plan ve sınır:** STARTER plan, `maxMonthlyUsageUsd` = 29. Dönem 12.11–11.12.2026.
- **Kullanım:** bu dönem 1,36 USD; bu entegrasyondan önce yapılan kullanım (kaynağı bilinmiyor).
- **Veri saklama:** 31 gün.

## Ücretlendirme
- **İki model var:**
  - Olay başı (PPE): olay fiyatı çoğu Actor'da platform kullanımını kapsar, bazılarında kapsamaz.
  - Kullanım başı: compute unit, veri aktarımı, depolama ve konut/SERP vekili ayrı ödenir.
  - Kiralama kaldırılıyor.
- **Starter fiyatları:**
  - Compute unit 0,2 USD.
  - Ayda 19 USD kullanım kapsanır; fazlası kullanıcının koyduğu sınıra kadar ödenir (Starter'da en çok 100 USD).
- **Çalıştırma bittikten sonra** veri kümesine okuma ve yazma da platform kullanımıdır.

## Harcamayı ne bağlar
| Parametre | Ne bağlar |
|---|---|
| `timeout`, `memory` | Süre ve bellek, dolayısıyla compute unit |
| `maxTotalChargeUsd` | Yalnız PPE'de güvenilir; kullanım başı Actor'da platform maliyetini bağlayıp bağlamadığı belgede çelişkili `[DOĞRULANACAK]` |
| `maxItems` | Yalnız eski "sonuç başı" Actor'larda; garanti değil |
| Hesap sınırı | Aşılınca hizmet askıya alınır; çalışan işin o anda ne olduğu belgesiz `[DOĞRULANACAK]` |

- Run-sync 300 saniyede 408 döner; çalıştırma büyük olasılıkla sürer. Bu yüzden eşzamansız başlatma ve yoklama kullanılır; süre dolunca çalıştırma açıkça durdurulur.

## Maliyet ölçümü
- `usageTotalUsd` gerçek maliyettir, ama muhasebe gecikmeli olabilir.
- 18.11 pilotunda çalıştırma biter bitmez 0,000225 USD okundu. Birkaç dakika sonra 0,002125 USD oldu (başlatma ve sayfa okuma olayları).
- Bu yüzden defter gerçek değer gelene kadar en kötü tutarı ayrılmış sayar; `uzlastir` komutu sonradan yeniden okur.

## Yetki
- **Actor izin düzeyi:** sınırlı izinli Actor yalnız kendi depolarına ve girdide verilenlere erişir. Tam izinli Actor hesabın bütün verisine erişir.
- **Uygulanan önlemler:** `forcePermissionLevel=LIMITED_PERMISSIONS` gönderilir; `actorPermissionLevel` tam izinliyse çalıştırma reddedilir.
- **Kapsamlı anahtar:** Konsoldan oluşturulabilir. İzin Actor ya da kaynak düzeyinde ve okuma/yazma olarak ayrı verilir; süre konabilir.
- **Tam yetkili anahtarın riski:** hesap sınırını API ile 100 USD'ye kadar yükseltebilir. İstemci bu yüzden sınırı 29 USD'den yüksek görürse hiçbir çalıştırmayı başlatmaz.
- **Zamanlanmış çalıştırma:** kapsamsız anahtarla çalışır; kullanılmaz.

## Fiyat örnekleri (Bronze, Store kaydı)
| Actor | Model | Fiyat |
|---|---|---|
| apify/rag-web-browser | PPE | sayfa 0,0019 USD; arama 0,0029 USD; başlatma GB başına 0,000225 USD |
| apify/google-search-scraper | PPE | sonuç sayfası 0,0025 USD |
| apify/website-content-crawler | kullanım başı | 1.000 sayfada yaklaşık 0,2–5 USD (Store tahmini) |
