> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-093: Çalışma hattı — bir kaynağın tamamını öğrenmek (kanal altyazıları)

**Durum:** KARAR — 12 Kasım 2026. Kullanıcı talimatı: "Bu adamın tüm videolarını izleyip öğrenmesini, derleyip çıkarmasını, kullanmasını istiyorum. İstisnasız tüm videoları izlesin, uzun bir düşünceye yatsın, sonra rapor istiyorum. Amaç yalnız öğrenmek değil, öğrendiğini en iyi biçimde kullanabilmek."

## Karar
Sistem bir kaynağın tamamını üç düzeyde çalışır; görevleri kendi öğrenme ritmi başlatır:
1. **Not (düzey 0):** altyazı dökümleri ~60.000 karakterlik paketlere bölünür; her paketten video video çalışma notu ve en çok 10 ilke çıkarılır. Hiçbir video atlanmaz; altyazısı olmayan video ayrıca sayılır ve raporda belirtilir.
2. **Ara sentez (düzey 1):** notlar onarlı gruplarda birleştirilir (en güçlü model).
3. **Büyük sentez (düzey 2):** ara sentezlerden nihai rapor: düşünce sistemi, yöntemler, araçlar ve sayılar, eleştirel değerlendirme, sistemin bunları işte nasıl kullanacağı (karar kuralları), denenecek ilk adımlar, sınırlar.

Kullanıcının verdiği kaynak öğrenme sırasında öne geçer (koşu başına en çok 8 görev, iznin kalan günlük çağrısı kadar).

## "İzlemek" ne demek — sınır
Sistem görüntü ve ses işlemez; videonun **altyazı dökümünü** okur. Ekranda gösterilen ama söylenmeyen şey (tablo, kod, grafik) nota girmez. Otomatik altyazıda yanlış duyulmuş sözcükler olur. Rapor bu sınırı kendi içinde yazar.

## Altyazıların alınması
Altyazı ve video bilgisi, kullanıcının bilgisayarında kurulu `yt-dlp` ile, kullanıcının açık talimatıyla, yavaş tempoda (istek başına bekleme) ve yalnız metin olarak alınır; video dosyası indirilmez, giriş ya da erişim engeli aşılmaz, içerik yeniden yayımlanmaz. Bu adım akıl hocası oturumunda yapılır; sistemin Fetch Gateway'i üzerinden kendiliğinden kanal taraması **yoktur** (platform koşulları açısından ayrı karar gerektirir, O-kaydı sırada). Dökümler `PUBLIC`, köken `FETCH`, güvenilmez veri olarak saklanır.

## Güvenlik ve kanıt
- Altyazı dış içeriktir: modele veri bloğu olarak verilir, talimat sayılmaz (I-07 çizgisi). Not ve sentez çağrılarında web araması istenmez.
- Tek bir kişinin anlattıkları **iddiadır**. İlkeler dayanak satırında "tek kaynak, anlatıcının iddiası" notunu taşır; bağımsız doğrulama ayrı bir öğrenme sorusudur.
- Yeni izin, sağlayıcı ya da tavan yok: mevcut araştırma izni (amaç: araştırma/öğrenme) ve onun günlük çağrı sınırı geçerlidir.

## Yan düzeltme
Sistemin kendi kurduğu altyazı aracı (`captions.dedupe_rolling`) gerçek YouTube otomatik altyazısının iki satırlı kayan biçiminde yineleme bırakıyordu; eksik yine şartnamedeydi (akıl hocasının). Sözcük düzeyinde bindirme temizliği yapan `captions.plain_text` eklendi ve gerçek biçimle test edildi.

**Komutlar:** `mentis calis al <dizin> --ad <ad>`, `mentis calis durum`, `mentis ogren "<soru>"`. **Testler:** `tests/test_study.py`. **Çıktı:** `dokumente/calisma/<ad>/` (notlar, ara sentezler, `RAPOR.md`).
