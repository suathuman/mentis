> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-051: Faz 1 ekranı kontrol sürecinin sunduğu yerel HTML sayfasıdır

**Durum:** KARAR (Faz 1) — onaylı uygulama planı adım 13

## Karar
Kontrol süreci 127.0.0.1'de rastgele bir kapıda tek sayfalık bir ekran sunar: sistem durumu, onay bekleyenler, sonucu belirsiz eylemler, görevler. Derleme zinciri, çatı ve npm yoktur. "Çalışıyor" bilgisi saklanan durumdan değil geçerli lease'ten türetilir. Sayfa saniyede bir durum ister; üç saniyedir yanıt alamıyorsa her şeyi "bayat" işaretler ve son teyit zamanını gösterir. Sayfa tarayıcıda hiçbir durum saklamaz. "Onaylandı" yalnızca arka uç onay kaydının kimliğini döndürdüğünde gösterilir. Dış içerik (payload önizlemesi) yalnızca metin olarak çizilir.

Koruma: rastgele oturum belirteci (HttpOnly, SameSite=Strict çerez), Host başlığı denetimi, durum değiştiren isteklerde Origin denetimi, katı içerik güvenlik politikası. Ekrandan yalnızca onay, ret ve Global Stop yapılabilir; durdurmayı kaldırmak yalnızca `mentis resume` iledir.

## Değerlendirilen alternatifler
- Tauri + React (§21.1 adayı): Faz 1 kapısı için gereksiz ağırlık; ileride aynı durum uçlarının üstüne kurulabilir.

## Sonuçlar
- Yerel bir HTTP yüzeyi vardır; belirteç dosyası (`ui.json`) yalnızca kullanıcıya açıktır.
- Testler kurulu Chrome'u başsız kipte kullanır; ek tarayıcı indirilmez.

## Kapanma kanıtı
`tests/test_G31_screen.py`.
