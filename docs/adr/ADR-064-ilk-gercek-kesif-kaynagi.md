> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-064: İlk gerçek keşif kaynağı ve dinamik okuma adımları

**Durum:** KARAR — 11 Kasım 2026

## Bağlam
ADR-061 ile hizmet alanını sistemin kendisinin bulması kararlaştırıldı. Bunun için gerçek bir talep kaynağı gerekir. Kamu ihaleleri aylar sürer ve 90 günlük hedefle uyuşmaz; ilk kaynak kısa döngülü olmalıdır.

## Karar
1. **Kaynak.** Hacker News'in resmî API'si (`hacker-news.firebaseio.com/v0/`), yalnızca `whoishiring` hesabının aylık "Who is hiring?" başlığı ve yorumları. (İlk tasarım "Freelancer? Seeking freelancer?" başlığını varsayıyordu; ilk gerçek okuma o başlığın artık açılmadığını gösterdi ve varsayım düzeltildi.) Resmî belge (github.com/HackerNews/API, 11.11.2026'da okundu) kimlik gerektirmediğini ve "şu an hız sınırı olmadığını" yazar; depo MIT lisanslıdır. MENTIS yine de dakikada en çok 40 istekle ve istekler arasında bekleyerek okur.
2. **Dinamik okuma.** Üç yeni plan adımı: `fetch_each` (bir JSON öğesindeki kimlik listesini açıp her biri için okur), `pick_item` (başlığı aranan ifadeyi içeren öğeyi seçer), `ingest_signals` (öğeleri kayıtlı bir ayrıştırıcıyla fırsat adayına çevirir). Çekilen içerik işçiye verilmez: kontrol süreci içerikten yalnızca doğrulanmış tam sayıları ve bir öğe kimliğini döndürür. Her okuma Fetch Gateway'den, araştırma sınırıyla (`G16`) geçer.
3. **Ayrıştırma deterministiktir.** Model kullanılmaz. Yalnızca sözleşmeli, serbest, yarı zamanlı ya da danışmanlık geçen canlı ilanlar sinyal sayılır. Bunlar işe alım ilanıdır, hizmet satın alma talebi değildir; değeri, hangi becerilere ücretli talep olduğunu göstermesidir. İçerikteki metin hiçbir zaman talimat olarak işlenmez.
4. **Fırsatın durumu.** Bir ilan kanıtlanmış talep değildir: fırsat `HYPOTHESIS` olarak doğar; kanıtı, o kaynaktan çekilmiş gerçek içerik öğesidir. Uzaktan çalışma, bütçe anılması ve ilan zamanı ayrı bir tabloda (`signal_facts`) tutulur.
5. **İletişim yok.** Bu adım kimseye yazmaz. İlan sahibine ulaşmak ayrı bir eylemdir ve `I-22` (izin kanıtı + ülke/kanal kuralı) kapısından geçer.

## Ek kaynaklar (aynı gün)
- **Remotive açık API** (`remotive_contract`): günde en çok 4, dakikada en çok 2 çağrı; ilanlar yeniden yayımlanmaz.
- **UK Contracts Finder** (`ocds_tender`): resmî alım çağrıları, Open Government Licence v3.0; yalnızca BT/yazılım sınıf kodu (72, 48) ya da başlığında konu sözcüğü geçen ilanlar. İhalelerde uyum ve teslim edilebilirlik anahtar sözcükle puanlanmaz.
- **Elenen:** Freelancer.com API — koşulları verinin saklanmasını yasaklıyor.
- Ayrıştırıcı sıkılaştırıldığında eski sinyaller yeniden sınanır; artık sinyal sayılmayan fırsat `DISCARDED` olur, kayıt silinmez.

## Varsayımlar — [DOĞRULANACAK]
- Kişisel veri dayanağı kaynak kaydında `LEGITIMATE_INTEREST` olarak yazıldı: ilanlar, sahiplerince iş için ulaşılmak üzere herkese açık yayımlanmıştır. Bu bir hukuki görüş değildir; ticari iletişime geçilmeden önce doğrulanmalıdır.
- İçeriğin saklanması (`retention_allowed: true`) yalnızca iç değerlendirme içindir; yeniden yayımlanmaz (`redistribution_allowed: false`). Hacker News'in genel kullanım koşulları ayrıca okunmadı.

## Kapanma kanıtı
`tests/test_discovery_flow.py`; gerçek kurulumda ilk keşif koşusu: [değerlendirme](../hedef-degerlendirme.md).
