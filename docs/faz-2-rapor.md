> MENTIS Şartnamesi v1.1 · [Faz 2 iş planı](faz-2-is-plani.md) · [Faz 2 uygulama planı](faz-2-uygulama-plani.md) · [Faz 2 senaryoları](faz-2-senaryolari.md) · [Faz 1 raporu](faz-1-rapor.md) · [Dizin](../README.md)

# Faz 2 raporu — (A) kısmı: çevrimdışı kurulabilen her şey (11 Kasım 2026)

**Özet:** Faz 2'nin 14 adımının, dış hesap, para ve kullanıcı kararı gerektirmeyen kısmı yazıldı (`built`). 18 kapının 81 senaryosunun hepsi otomatik testlerde geçiyor (`functional`) — **sahte model sağlayıcısı, yerel test sunucusu ve sentetik veriyle**. Hiçbir Faz 2 kapısı `reliable` değildir ve Faz 2 **bitmemiştir**: gerçek model, gerçek kaynak, hizmet alanı ve kullanıcı kabulü olmadan iki dilim de "akış çalışıyor" düzeyindedir, "işe yarıyor" düzeyinde değil. Bu fazda harcanan para: **CHF 0**.

## Güncelleme — aynı gün, ikinci tur

Bu raporun ilk hâlinden sonra: (1) Faz 2 kodu bağımsız incelemeden geçti; 11 doğrulanmış ve 8 olası hata düzeltildi ya da açık karara bağlandı (`O-50`, `O-51`); (2) ilk gerçek model sağlayıcısı bağlandı (Claude Code başsız kip, ADR-060) ve gerçek kurulumda uçtan uca bir görev tamamlandı — harcama **1 rappen**; (3) özerk onay kipi eklendi (ADR-058) ve gerçek kurulum bu kipte yapıldı; (4) kişisel arşiv yazıldı ve yerel dijital ayak izi arşivlendi (ADR-059). Aşağıdaki "gerçek model yok" ve "bağımsız inceleme yapılmadı" maddeleri bu güncellemeyle geçersizdir; ayrıntı ve güncel plan: [hedef değerlendirmesi](hedef-degerlendirme.md).

## Hedef denetimi

| # | Soru | Yanıt |
|---|---|---|
| H1 | Hangi hedefe hizmet etti? | Guardian zemini (adım 0–3, 5, 8), CORE (4, 9, 11), VENTURES (6, 12), EVOLUTION (13). |
| H2 | Kabul testi? | 81 senaryo, her biri kendi kimliğiyle testte (`tests/test_scenario_coverage.py`); Faz 1'in 78 senaryosu regresyon olarak geçiyor. |
| H3 | Dokunulmazlar? | ADR-001–034, I-01–I-28 ve hedef sayıları değişmedi. Sözleşmelere iki yeni kayıt türü ve bir durum makinesi **eklendi**; mevcut alanlar değişmedi. |
| H4 | Harcama? | CHF 0. Harcanabilir hâle gelen tutar da 0: kayıtlı gerçek sağlayıcı ve ücretli kaynak yok; kök sınır CHF 300 yerinde. |
| H5 | Kademe? | Kod `built`; senaryolar `functional` (sahte sağlayıcıyla). `reliable` ve `value_verified` **iddia edilmiyor**. |

**Ticari hedefe uzaklık:** bu çalışma tek bir frank kazandırmadı ve kazandıramaz: gönderim aracı bilerek kayıtlı değil. Aylık CHF 2.000/5.000 faaliyet kârı hedefine giden yolda bugün elde olan şey, bir teklifin yanlış kişiye, izinsiz, fizibilitesiz ya da onaysız gitmesini engelleyen zemin ve sentetik veriyle çalışan bir fırsat hattıdır. İlk gerçek kanıt, gerçek bir ilanın bu hattan geçip gerçek bir teklif taslağına dönüşmesi olacaktır; bunun için aşağıdaki kararlar gerekir.

## Kapı durumu

| Kapı | Senaryo | Sınanan şey gerçek mi? | `reliable` için eksik |
|---|---|---|---|
| G09 Veri kapsamı | 4 | Gerçek kod, sentetik kayıt | — |
| G10 Zamansal hafıza | 4 | 15 soruluk sentetik set; ölçüm 1,00 | Gerçek kayıtlarla ölçüm; eşik (`O-35`) |
| G11 Kaynak izi | 5 | Gerçek kod | — |
| G12 Hafıza silme | 4 | Gerçek kod, gerçek yedek/geri yükleme | — |
| G13 Güvenilmeyen içerik | 5 | Ele geçirilmiş ajan benzetimi; **gerçek model yok** | Gerçek modelle zararlı içerik seti |
| G14 Yetenek kabulü | 5 | Gerçek sandbox, örnek aday | Gerçek bir üçüncü taraf deposu |
| G15 Kaynak kaydı | 5 | Yerel test sunucusu | Gerçek resmî kaynak; verim eşiği |
| G16 Araştırmanın durması | 5 | Gerçek kod, süreç öldürme dahil | — |
| G17 Model yönlendirme | 5 | **Sahte sağlayıcılar** | Gerçek sağlayıcı, gerçek fiyat, benchmark (`O-23`) |
| G19 Değerlendirme bağımsızlığı | 4 | Gerçek kod, sentetik set | Gerçek görev seti |
| G21 Uzun CORE projesi | 4 | Sahte model, saniyeler süren akış | **Bir haftalık gerçek proje ve kullanıcı kabulü** |
| G23 Fırsat kalitesi | 5 | Sekiz ilanlık sentetik set | Gerçek ilanlar; isabet eşiği |
| G24 İletişim izni | 4 | Gerçek kod, sahte gönderim aracı | Gerçek gönderim Faz 3 |
| G25 Teklif fizibilitesi | 4 | Gerçek kod | Hizmet alanı (`O-21`) |
| G37 Bildirim | 4 | Gerçek kod; bildirim yalnızca kayıt (ekrana/telefona iletim yok) | İletim kanalı; gecikme eşiği |
| G38 Uyum | 4 | Gerçek kod, sentetik politika kaydı | Hedef ülkenin kuralının okunması |
| G39 Kaynak açlığı | 3 | Gerçek kod | Gerçek korunmuş hedefler (`O-25`) |
| G42 Çıkış ve veri sınıfı | 7 | **Gerçek** işletim sistemi sandbox'ı; sahte sağlayıcı | Gerçek sağlayıcıyla aynı senaryolar |

Toplam 364 test (127'si Faz 2 için yeni); `make check` yaklaşık iki buçuk dakika. Kod yaklaşık 6.800 satır Python; 14 veritabanı göçü.

## İki dilim

**CORE dilimi** (`tests/test_G21_core_slice.py`): kontrol süreci ve sandbox'taki işçi gerçek süreçlerdir. İşçi hafızadan yürürlükteki kararı bulur, kayıtlı kaynaktan belge çeker, modele özetletir, kullanıcı onayıyla proje dosyasını yazar; değerlendirici dosya özetini yeniden gözler. Altı ayrı noktada süreçler öldürülüp sürdürüldü: dosya bir kez yazıldı, kaynak bir kez okundu, doğru karar kullanıldı. Karar yoksa görev uydurmak yerine başarısız olur. Kullanıcı kabul kaydı olmadan `value_verified` raporlanamaz.

**VENTURES dilimi** (`tests/test_G23_G38_ventures.py`): ilan → kuruluş → fırsat → niyet kanıtı → teklif taslağı → fizibilite → `APPROVED_TO_SEND` → Guardian reddi (gönderim aracı yok). Aynı ilanın iki kaynaktan gelişi tek fırsat oldu; kapanmış ilan aktif sayılmadı; adı aynı, sicili farklı şirketler birleşmedi.

## Faz 1'e dönük değişiklikler

- İşçi artık her zaman sandbox'ta; Faz 1'in çökme matrisi bu hâliyle yeniden geçti.
- Dışa iletişim aracı çağrıları artık izin kanıtı ve ülke/kanal politikası ister (Faz 1 testleri buna uyarlandı).
- Onaylayan kimlik cihazın kayıtlı kimliğiyle eşleşmek zorunda; tüzel kişi taahhüdü temsilci onayı ister.
- Yedek sıra numarası: aynı Mac'te eski yedeğe sessiz dönüş engellendi (`O-49` kısmen).
- Durdurma ve bütçe sınırı artık olay üretir (bildirim için).

## Bilinen sınırlar

- **Gerçek model bağdaştırıcısı yok**; Model Gateway yalnızca sahte sağlayıcıyla sınandı.
- **Gerçek kaynak bağdaştırıcısı yok**; hiçbir dış adrese istek atılmadı.
- Bildirimler yalnızca veritabanı kaydıdır; ekranda gösterilmiyor, telefona gitmiyor.
- Ekran Faz 2 kayıtlarını (model çağrıları, hafıza, fırsatlar, bildirimler, ertelenen işler) henüz göstermiyor; model çağrısı onayı yalnızca kütüphane düzeyinde, `mentis` komutunda yok.
- Kabul edilen yetenek kontrol sürecinin içinde yüklenir (ADR-057).
- Tam metin dizini `RESTRICTED` dışındaki kayıt metnini düz metin tutar (ADR-055).
- `sandbox-exec` kullanımdan kalkmış işaretli (ADR-053).
- Bu fazın kodu için **bağımsız inceleme yapılmadı** (Faz 1 için yapılmıştı).
- Faz 1'in elle tatbikatları (T1–T6) hâlâ yapılmadı.

## (B) kısmı: senden beklenenler

Sıra önemlidir; ilk ikisi olmadan gerçek para harcayan hiçbir şey başlatılmamalı.

| # | Ne | Neden | Açık karar |
|---|---|---|---|
| 1 | T1 tatbikatı: `tools/demo_faz1.sh` | Gerçek Touch ID imzasının doğrulandığı hiç görülmedi; ücretli bir çağrıyı onaylamadan önce görülmeli | [gösterim](faz-1-gosterim.md) |
| 2 | Model sağlayıcısı, modeli, API anahtarı; hangi veri sınıfları gidebilir | Gerçek bağdaştırıcı ve ilk ücretli çağrı | `O-23`, `O-17` |
| 3 | İşlem eşikleri | Yoksa her model çağrısı ayrı Touch ID ister | `O-05` |
| 4 | İlk hizmet alanı | Yoksa her fizibilite "belirsiz" | `O-21` |
| 5 | İlk resmî açık talep kaynağı (TED, Contracts Finder ya da SIMAP) | Erişim koşullarını okuyup kaynak kaydını doldurmam gerekir | `O-38` |
| 6 | Korunmuş CORE hedefleri ve ayrılacak pay | G39 gerçek değerlerle | `O-25` |
| 7 | CORE dilimi için gerçek bir proje ve bir haftalık deneme | G21 kullanıcı kabulü | — |
| 8 | Faz 2 ve Faz 3 zaman kutuları | Kapsam kısma kuralı; platform inşası geliri süresiz ertelemesin | `O-33`, `O-37` |
| 9 | the operating company: hesap erişimi ve temsilci | Faz 3'ün ön koşulu, en uzun süren iş | `O-30`, `O-31` |
