> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-104: Pazar radarının ilk kaynağı — Apify Store

**Durum:** KARAR (kod) — 13 Kasım 2026. Kaynak kaydı ve çekme izni kullanıcı imzasını bekler (`tools/radar_izni.sh`). ADR-097 planının 1. ve 2. adımlarının ilk parçası.

## Ne
Sistem günde bir kez Apify Store'un resmî, girişsiz API'sinden altı sorguyla araç listesi çeker (mağazanın geneli, müşteri adayı bulma, e-ticaret, sosyal medya, SEO, yapay zekâ ajanı; sorgu başına en çok 250 araç). Her araç bir **pazar kaydı** olur: ad, bağlantı, fiyat modeli, toplam ve 30 günlük kullanıcı, puan, yorum sayısı. Sorgu başına özet (araç sayısı, 30 günlük kullanıcı ortancası, ücretli oranı, en çok kullanılan beş araç) girişim gözden geçirmesine kanıt olarak gider.

## Neden bu kaynak önce
Beş sorunun en az yanıtı olanı "kaç kişi alıyor"du. Bu kaynak, otomasyon ve veri araçları pazarında kullanıcı sayısını ve fiyat modelini araç araç verir; MENTIS'in öğrendiği yöntemlerin çoğu (müşteri adayı bulma, veri toplama, otomasyon) bu türden araçlara dayanıyor.

## Koşullar (13.11.2026'da okundu)
- Uç nokta belgelidir; girişsiz yanıt verdiği 12.11.2026'da denendi. Belge hız sınırı yazmıyor.
- Genel Koşullar ve Kabul Edilebilir Kullanım Politikası listeyi resmî API ile okumayı yasaklamıyor; sunuculara aşırı yük yasak; hizmetin çoğaltılması ve dağıtılması yasak.
- **Bizim kuralımız:** dakikada en çok 2, günde en çok 12 istek; veri yalnız iç değerlendirmede kullanılır, yeniden yayımlanmaz; koşullar altı ayda bir yeniden okunur.

## Sınırlar
- Sayılar platformun beyanıdır; "kullanıcı" ücretsiz denemeyi içerir, gelir değildir. Kanıt satırı bunu söyler.
- Tek kaynaktır: bir fikri doğrulamaz; talep kartı için başka kaynaklarla birleşmesi gerekir (sırada: WordPress.org, TED, Hacker News araması).
- Kayıtların iş alanına göre etiketlenmesi (karar modeli) ve şikâyet çıkarımı henüz yok.

**Testler:** `tests/test_radar.py`.
