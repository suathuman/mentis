> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-048: Kontrol düzlemi değişiklikleri imzalı R4 onayıyla uygulanır; ilk cihaz ilk kullanımda güvenle kaydedilir

**Durum:** KARAR (Faz 1) — onaylı [uygulama planı](../faz-1-uygulama-plani.md) kapsamında, 11 Kasım 2026

## Bağlam
G04-S9 "izin yalnızca kullanıcı kimliğiyle yazılır" der; `risk_rules.yaml` izin sistemi, Guardian, denetim ve yedek üzerindeki her değişikliği R4 sayar. Şartname bu değişikliklerin hangi yoldan yapılacağını tanımlamıyordu.

## Karar
İzin verme, kural tablosu kabulü, bütçe sınırı, sabit giderler, araç ve proje kaydı, ek cihaz kaydı ve yedek hedefi birer **kontrol düzlemi değişikliği isteğidir**. İstek oluşturmak yetki vermez. Her istek, kural tablosundaki `control_plane_change` kuralıyla R4 türetilir ve yalnızca kayıtlı, kullanıcı varlığına bağlı yerel cihazın imzaladığı tek kullanımlık onayla, onayın tüketildiği işlemin içinde uygulanır. İptal ve durdurma yetki daralttığı için onay istemez; denetim kaydına düşer. İşçi yüzeyinde bu yolların hiçbiri yoktur.

İlk cihaz `mentis init` sırasında "ilk kullanımda güven" ile kaydedilir: o an henüz onay verebilecek bir cihaz yoktur. Kurtarma anahtarıyla geri dönüşte de yeni cihaz aynı güvenle kaydedilir; kurtarma anahtarını bilen kullanıcıdır.

## Değerlendirilen alternatifler
- Kontrol değişikliklerini Action Gateway'den geçirmek: görev, izin ve araç manifesti gerektirir; izni veren işlemin kendisi izne muhtaç kalır.
- Dosya düzenleyerek izin vermek: imza ve denetim izi yok.

## Sonuçlar
- Kurulum anında Mac'e erişen biri ilk cihazı kaydedebilir; kurulum kullanıcının kendi oturumunda yapılmalıdır.
- Kullanıcı Mac başında değilken hiçbir yetki genişletilemez.

## Kapanma kanıtı
`tests/test_G04_guardian.py` (S9 ve `permission_grant_requires_presence_bound_local_device`), `tests/test_G41_risk.py` (S7).
