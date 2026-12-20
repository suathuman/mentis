> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-058: Özerk onay kipi — kimlik doğrulama istenmez, izin kapsamındaki işler kendiliğinden yürür

**Durum:** KARAR — kullanıcı talimatı, 11 Kasım 2026: "Touch ID'ye gerek yok, sistemin sınırsız erişimi olacak."

## Bağlam
ADR-038 ve I-28, R3+ onayı "kimliği doğrulanmış kullanıcıya" bağlar; Faz 1 bunu her imzada Touch ID isteyen bir Secure Enclave anahtarıyla uyguladı (ADR-049). Kullanıcı, sistemin kendi başına yürümesini ve kimlik doğrulama istememesini açıkça istedi. I-28 dokunulmazlar arasındadır; onu değiştirebilecek tek kişi kullanıcıdır ve bu kayıt o değişikliğin kaydıdır.

## Karar
Kurulumun iki onay kipi vardır (`contracts/risk_rules.yaml` → `approval_profiles`); kip seçimi kontrol düzlemi değişikliğidir.

- **STRICT** (depo varsayılanı): Faz 1'deki davranış. G43 senaryoları bu kiple koşar.
- **AUTONOMOUS** (kullanıcının seçtiği kip):
  - Hiçbir sınıfta kimlik doğrulama (Touch ID/parola) istenmez. Onaylar ve kontrol düzlemi değişiklikleri, kimlik doğrulaması istemeyen bir Secure Enclave anahtarıyla imzalanır (`mentis init --autonomous`). Anahtar yine cihazdan çıkmaz ve imza yine işlemin tam parametre özetine bağlıdır.
  - İzin kapsamındaki R0–R3 eylemler işlem onayı beklemeden yürür; ücretli çağrılar kök bütçe sınırı içinde onaysız yürür.
  - I-28 bu kipte şöyle uygulanır: "kimliği doğrulanmış kullanıcı" = MENTIS'in çalıştığı macOS oturumunun sahibi.

## Bilerek DEĞİŞTİRİLMEYENLER
"Sınırsız erişim" talimatına rağmen aşağıdakiler iki kipte de geçerlidir. Her biri ya üçüncü bir kişiyi korur ya da kullanıcının kendi koyduğu bir sayıdır; kaldırılmaları ayrı ve açık bir karar ister.

| Koruma | Neden duruyor |
|---|---|
| R4 her zaman açık onay ister (kimlik doğrulamasız, tek komut) | İzin sistemi değişikliği, `RESTRICTED` verinin dışarı çıkması, ilk kez yazılan alıcı gibi geri dönüşü zor işler; kendiliğinden yürürse ele geçirilmiş bir ajan kendi yetkisini genişletebilir |
| Tüzel kişi adına bağlayıcı işlem yetkili temsilcinin onayını ister (I-25, ADR-033/043) | the operating company'nin kayıtlı direktörü kullanıcı değildir; şirketi bağlamak başka bir kişinin hukuki sorumluluğudur |
| İletişim izni kanıtı ve ülke/kanal politikası (I-22) | İzinsiz ticari ileti alıcıya zarar verir ve İsviçre/UK kurallarını ihlal eder (§15.5) |
| Veri çıkış matrisi (I-24): `RESTRICTED` veri hiçbir model sağlayıcısına gitmez | Kişisel arşivin tamamı `RESTRICTED` sınıfındadır; değiştirmek `O-17` kararıdır |
| Aylık toplam harcama CHF 300 (ADR-032, I-26) | Kullanıcının kendi koyduğu sınır |
| İzin kapsamı: özerk kip yetki icat etmez (I-02, I-03) | Kip, verilmiş iznin içinde hızlandırır; izni olmayan araç yine reddedilir |
| İşçi sandbox'ı ve bulaşma sınıfı | Ajanın okuduğunu dışarı çıkarabildiği tek yol geçitlerdir |

## Sonuçlar ve riskler
- Mac'in oturumuna erişen herkes (ve o oturumda çalışan her süreç) MENTIS adına onay verebilir. Katı kipte bunu donanım engelliyordu; artık engellemiyor. Oturum kilidi ve FileVault tek kimlik korumasıdır.
- Zararlı içerikle yönlendirilen bir ajan, izin kapsamındaki R0–R3 işleri onay beklemeden yaptırabilir. Koruma artık **verilen izinlerin darlığındadır**: geniş izin + özerk kip = geniş otomatik etki. İzinler dar ve süreli verilmelidir.
- Gerçek bir Secure Enclave imzası (kimlik doğrulamasız anahtarla) 11.11.2026'da bu Mac'te üretildi ve Guardian'ın kullandığı kütüphaneyle doğrulandı; ADR-049'daki "gerçek imza hiç doğrulanmadı" açığı bu anahtar türü için kapandı. Touch ID'li anahtarın imzası hâlâ denenmedi.
- Geri dönüş: `mentis profile set STRICT`.

## Kapanma kanıtı
`tests/test_ADR058_autonomous.py`; katı kip için `tests/test_G43_approval.py`.
