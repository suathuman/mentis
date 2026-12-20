> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-135: Sınavdan beceriye, çok dosyalı teslimat, zor sınavlar, ticari kör karşılaştırma, geç lease yenilemesi

**Durum:** KARAR — 14 Kasım 2026.

## Karar
1. **Geç lease yenilemesi (Pulse):** sahibi ve fencing token'ı değişmemiş, hâlâ RUNNING olan görevde süresi geçmiş lease'in yenilenmesi kabul edilir.
   - Görev başkasına geçtiyse ya da kurtarmaya alındıysa reddedilir (docs/06 §6.4).
   - Deterministik test eski kodda düşüyor, yenide geçiyor.
   - Bu, G21 aralıklı hatasına yol açabilen gerçek bir yarıştır. Geçmiş düşüşlerin bu olduğu, hata çıktısı saklanmadığı için doğrudan gösterilemedi.
2. **Beceri kaydı:** gizli sabit testlerin tamamını geçen sınav bileşenleri (A, B, C, D) Capability Factory'de BECERI olarak kayıtlı (`mentis ventures sinav beceri`). Her kartta girdi, çıktı, koşullar, gereken izinler, bağımlılıklar, test sonucu, kanıta bağlı sürüm, geri alma, doğrulanmış sınırlar ve doğrulanmamış alanlar bulunur.
3. **Çok dosyalı teslimat:** kod blokları "# dosya: <göreli yol>" başlıklıysa paket olur. Yalnız göreli yol ve izinli uzantılar kabul edilir; '..', gizli dosya ve test dosyasının üzerine yazmak yasak; en çok 16 dosya. Bir dosya bile güvensizse paketin tamamı reddedilir. Sandbox ve testler değişmedi.
4. **Zor sınavlar:**
   - E (n8n içe aktarılabilir iş akışı JSON'u: webhook, IF, HTTP Request yeniden deneme ve hata çıktısı, kimlik bilgisi başvurusu).
   - F (çok dosyalı uygulama: şablon dosyasından arayüz, JSON API, SQLite, taklit CRM, arka plan işi, XSS kaçışı).
5. **Ticari kör karşılaştırma** (`mentis ventures ticari`): aynı problem kartı için yöntemli ve yöntemsiz plan (Codex).
   - Kör hakem: başka aile (Jev), A/B etiketi rastgele ve tohum kayıtlı; ölçütler önceden sabit (`ops/sinav/ticari_olcut.md`, özet kayıtlı).
   - Kodla denetim: fiyatın kanıt türü, olumsuzlamayı ayıran garanti denetimi, izinler, uydurma yöntem kimliği.
   - Yöntemin uygulanıp uygulanmadığı ayrıca sorulur.

## Sonuçlar (14.11)
| Sınav | yöntemli | yöntemsiz | not |
|---|---|---|---|
| E n8n | 2. denemede | 1. denemede | yöntemli kol kimlik bilgisi başvurusunda "id"yi unuttu |
| F çok dosyalı | 2. denemede (204 sn) | 2. denemede (203 sn) | ikisi de yeniden deneme beklemesinde k'yı 1'den başlattı. Neden şartnamemdeki belirsizlikti; şartname netleştirildi, testler değişmedi |

Ticari karşılaştırma (tek örnek):
- Yöntemli kol somutlukta 2,43'e 2,23, edinme gerçekçiliğinde 2,07'ye 1,96 önde; kısıt uyumu, kanıt dürüstlüğü ve risk farkındalığı eşit.
- Yöntem uygulama olasılığı 0,88; uydurma kimlik 0.
- Yöntemsiz kol yönerge alanı istediği için kendi "YNT-01…04" kimliklerini uydurdu; denetim yakaladı.
- Planlar neredeyse aynı (aynı niş, aynı fiyat aralığı, aynı kanal). **Fark küçük ve tek örnekte; anlamlı sayılmaz.** Hakem beğenisi talep değildir.

**Testler:** `tests/test_lease_gec_yenileme.py`, `tests/test_sinav_gecerlilik.py`, `tests/test_delivery.py`, `tests/test_ticari_ab.py`.
