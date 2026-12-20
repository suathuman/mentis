> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-063: Arşivden modele alıntı kapısı ve kaynaklı profil

**Durum:** KARAR — 11 Kasım 2026 (`O-17`: kullanıcı kararı sisteme bıraktı, ADR-061)

## Bağlam
Sistemin kullanıcıyı tanıması için kendi belgelerinden parça okuyabilmesi gerekir. Arşiv `RESTRICTED`'dir ve çıkış matrisi `RESTRICTED` veriyi hiçbir sağlayıcıya göndermez; bu kural değişmez (`I-24`).

## Karar
1. **Tek çıkış kapısı.** Arşiv içeriği yalnızca `archive_index.release_excerpts` üzerinden bir göreve verilir. Kapı şunların hepsini ister: görev tanımında `archive_excerpt` etkisi; bu eylemi ve `CONFIDENTIAL` veriyi kapsayan geçerli bir izin; görevle arşiv kaynağının aynı alanda olması; parçanın `EXCERPTABLE` kademede, izinli alt klasörde ve sır taramasından (ikinci kez) temiz olması. Görev başına en çok 60 alıntı, 90.000 karakter.
2. **Sınıf.** Verilen alıntı demeti `CONFIDENTIAL` sınıflı, güvenilmeyen veri olarak içerik deposuna yazılır; görevin bulaşma sınıfı `CONFIDENTIAL`'a yükselir. Arşivin kendisi `RESTRICTED` kalır. Denetim kaydına parça kimlikleri düşer, metin düşmez.
3. **Sağlayıcı.** `CONFIDENTIAL` veri yalnızca adı sözleşmede yazılı sağlayıcıya gider (`named_providers_for_confidential`). Tek ad: `claude_code_cli` — kullanıcının kendi Claude hesabı; araçsız, oturum kaydı tutmayan başsız kip (ADR-060).
4. **Alt klasör listesi.** `EXCERPTABLE` bir kaynağın içinde yalnızca listelenen alt klasörler alıntıya açıktır (`excerpt_prefixes_json`). Ev dizini gibi karışık kaynaklarda indirilenler, uygulama klasörleri ve gizli klasörler liste dışında kalır.
5. **Kaynaklı profil.** Model çıktısı `- [alan] madde (K1, K3)` biçiminde istenir. Kanıt demetinde var olan bir alıntıyı göstermeyen, izinli alan dışındaki ya da biçime uymayan her satır atılır. Kabul edilen madde hafızaya `INFERENCE` olarak yazılır: model çıkarımıdır, doğrulanmış olgu değildir; alıntının maddeyi gerçekten desteklediği makinece denetlenmez.

## Bilinen sınırlar
- Sır taraması örüntü tabanlıdır; alıntıda taranamayan türde kişisel bilgi (ad, adres, telefon) bulunabilir. Bu veri kullanıcının kendi hesabındaki sağlayıcıya gider, başka yere gitmez.
- Alt klasör seçimi ada göre yapılır; listelenen klasörün içinde başkasının yazdığı belge varsa o da alıntıya açıktır.

## Kapanma kanıtı
`tests/test_archive_index.py`, `tests/test_profile_flow.py`; gerçek kurulumda ilk profil görevi: [değerlendirme](../hedef-degerlendirme.md).
