> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-054: İçerik deposu, Model Gateway ve Fetch Gateway

**Durum:** KARAR (Faz 2) — uygulama planı adım 1–3, 6

## Karar
- **İçerik deposu:** her içerik öğesi şifreli durur ve veri sınıfı, kapsam (alan + proje), köken (`USER`, `FETCH`, `MODEL`, `TOOL`, `DERIVED`) ve güven işareti taşır. Kapsamsız öğe yazılamaz; dış içerik ve model çıktısı "güvenilir" işaretlenemez. Kapsam görev kaydından okunur.
- **Model Gateway:** sağlayıcı kaydı (`model_provider` sözleşmesi) ve veri çıkış matrisi kabul edilmiş içerik olarak tutulur; ikisinin değişikliği R4'tür. İstek içerik öğelerine başvuruyla kurulur. Güvenilmeyen içerik yalnızca sınırlayıcılı veri bloğunda gider; talimat bölümüne karışmaz. Yapılı içerikte kişisel/gizli alan adları ve her metinde bilinen sır kalıpları çıkarılır. Karar sırası: durdurma → izin listesi → kapsam → veri sınıfı × matris → izin → risk (ücretli çağrı para hareketidir) → onay → bütçe → `DISPATCHED` → çağrı. Yedek sağlayıcıya yalnızca aynı sınıfa izinli ve bir iznin kapsamındaysa geçilir. Yanıtı kaybolan çağrının maliyeti gerçekleşmiş sayılır ve aynı kayıt yeniden gönderilmez. Durum makinesi `contracts/state_machines.yaml` → `model_call`.
- **Fetch Gateway:** yalnızca GET; arayüzde yöntem, başlık, çerez ve gövde alanı yoktur. Yalnızca kullanılabilir durumdaki kaynağın (`source` sözleşmesi) izinli alan ve yol öneklerine gider; kapsam dışı yönlendirme izlenmez; boyut, süre ve dakikalık istek sınırı vardır. Sorgu metni dışarı çıkan veridir ve görevin bulaşma sınıfına göre denetlenir. Yanıt güvenilmeyen içerik olarak saklanır.
- **Kaynak kaydı:** kullanım koşulu, kişisel veri dayanağı, hız sınırı, maliyet, güvenilirlik ya da son doğrulama alanı eksik kaynak kullanılamaz. Karantina ve iptal onay istemez; yeniden açmak R4'tür.

## Değerlendirilen alternatifler
- Model çağrısını Action Gateway üzerinden bir araç olarak geçirmek: `external_recipient` kuralı her çağrıyı R3 yapar; model sağlayıcısı alıcı değil, veri işleyendir.

## Bilinen sınırlar
- **Gerçek model bağdaştırıcısı yok.** Faz 2'nin (A) kısmı sahte sağlayıcıyla sınandı; gerçek sağlayıcı, fiyat ve anahtar `O-23`, `O-17`.
- Alan çıkarma kural tabanlıdır (alan adı ve bilinen sır kalıpları); serbest metindeki kişisel veriyi tanımaz.
- Belirteç tahmini bilerek cömerttir; rezervasyon gerçek maliyetten büyük olabilir.
- İşlem eşikleri tanımsızken (`O-05`) her ücretli çağrı ayrı onay ister.

## Kapanma kanıtı
`tests/test_G17_model.py`, `tests/test_G15_G42_fetch.py`, `tests/test_G13_untrusted.py`.
