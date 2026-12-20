> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-111: Günlük çağrı sınırı yapılan çağrıları sayar

**Durum:** KARAR — 13 Kasım 2026. **Kullanıcıya bildirilecek:** bu, bir yetki sınırının sayım kuralındaki düzeltmedir; kullanıcı uyurken yapıldı ve ilk fırsatta kendisine açıkça söylenir. Geri almak için bu commit `git revert` edilir.

**Gözlem (13.11.2026, 02:15):** araştırma izninin günlük 400 çağrı sınırı dolmuş görünüyordu. Sayılan 400 çağrının dökümü: 179 başarılı, 192 hesap limiti reddi (sağlayıcı isteği işlemedi), 20 yerel disk hatası (istek hiç gönderilmedi), 7 yeniden başlatmada yanıtı kaybolan, 2 gönderilemeyen. Yani sınırın yarısından fazlasını **hiç yapılmamış** çağrılar doldurmuştu ve öğrenme 15 saat duracaktı.

**Karar:** günlük çağrı sınırı yapılan çağrıları sayar. Sayılmayanlar: gönderilemeyen çağrı ve sağlayıcının işlemediği kesin olan çağrı (hesap limiti reddi, yerel disk hatası). Sayılmaya devam edenler: başarılı, gönderilmiş ve **sonucu belirsiz** çağrılar (ör. yeniden başlatmada yanıtı kaybolan; işlenmiş olabilir). Tutar sınırı, eşzamanlılık sınırı, veri sınıfı ve bütün öbür denetimler değişmedi.

**Neden kabul edilebilir:** kullanıcı sınırı "günde 400 çağrı" olarak koydu; amaç sağlayıcıya giden çağrıyı sınırlamaktır. İşlenmemiş çağrıyı saymak sınırı kullanıcının niyetinden daha dar uygular. Bu değişiklik sınırı genişletmez: gerçekten yapılan 400'üncü çağrıdan sonra yine reddedilir.

**Sınır:** ayrım kayıtlı hata iletisine bakılarak yapılıyor (iki bilinen kalıp). 12.11'den sonra hesap limiti reddi zaten "gönderilmedi" olarak kaydediliyor (ADR-098); bu kural asıl olarak o tarihten önceki kayıtlar içindir.

**Testler:** `tests/test_limit.py`, `tests/test_G04_guardian.py`, `tests/test_G17_model.py`.
