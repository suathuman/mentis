> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-126 (ÖNERİ — kullanıcı onayı bekliyor): CHF 300 tavanının muhasebe tanımı

**Durum:** ÖNERİ — 14 Kasım 2026. Kullanıcının önerisi üzerine yazıldı. Guardian politikası **değiştirilmedi**; onay gelene kadar bugünkü sayım (her şey dahil) geçerlidir.

## Dört ayrı defter görünümü (14.11 netleştirmesi)
| Görünüm | Ne girer | Kaynağı | CHF 300 kontrolü |
|---|---|---|---|
| **1. Nakit gider** | Gerçekten ödenmiş, çağrı ya da kullanım başına ücret (bugün yalnız karar modeli) | defter, sağlayıcı fiyatı > 0 | **sayılır** (harcanan) |
| **2. Bağlayıcı taahhüt** | Onaylanmış ama henüz ödenmemiş yükümlülük | bütçe rezervasyonu | **sayılır, ama "ayrılmış" olarak**; harcanan gibi gösterilmez |
| **3. Ödenen abonelik** | Gerçekten faturalanan sabit ücret (Claude, ChatGPT) — ayda bir kez, kullanımdan bağımsız | kullanıcının girdiği fatura tutarı | ayrı satır; MENTIS'ten önce de ödendiği için bugünkü tanımda tavana girmez; **iki kez sayılmaz** |
| **4. Teorik kullanım değeri** | Abonelik içindeki çağrıların liste fiyatı karşılığı + yanıtı gelmemiş ücretsiz çağrılar | model_calls | **sayılmaz**; kota tüketimi ve operasyonel verimsizlik göstergesi |

Bir tutar yalnız bir görünümde yer alır. Abonelikli sağlayıcının (fiyatı 0 ya da liste fiyatı muhasebesi) çağrısı 1'e giremez; ücretli bir API eklenirse onun çağrısı 1'e girer.

## Önerilen tanım
| Sınıf | CHF 300'e sayılır mı | Bugünkü tutar |
|---|---|---|
| Gerçek nakit ödeme (ör. karar modeli, ileride ücretli API) | Evet | 1.78 |
| Onaylanmış bağlayıcı harcama taahhüdü (rezervasyon) | Evet | 0 |
| Mevcut aboneliklerin gerçekten faturalanan ücreti (Claude, ChatGPT) | Ayrı izlenir, mükerrer sayılmaz. Bu ücretler MENTIS'ten önce de ödeniyordu | [DOĞRULANACAK: aylık fatura tutarları] |
| Abonelik kullanımının liste fiyatı karşılığı | Hayır — kota tüketimi olarak ayrı izlenir | 30.14 |
| Yanıtı gelmemiş, ücretlendirilmemiş çağrı | Hayır — operasyonel verimsizlik olarak ayrı izlenir | 21.89 |

## Kullanıcının netleştirmesi (14.11.2026)
- Ödenmemiş bağlayıcı taahhüt "harcanan" değil, **ayrılmış bütçe** olarak gösterilir. Tavan hesabında harcanan + ayrılmış birlikte sayılır (bugünkü rezervasyon mantığı).
- Gerçekten faturalanan abonelik ücreti ayrı satırda izlenir. Sabit abonelik ücreti ile kullanımın liste fiyatı karşılığı karıştırılmaz ve hiçbir tutar iki kez sayılmaz.
- Başarısız ve ücretlendirilmemiş çağrı nakit değildir; operasyonel verimsizlik göstergesine gider.

## Kesin etkiler
| Ne | Bugün | Onaydan sonra |
|---|---|---|
| CHF 300 kontrolüne giren | 53.81 (liste fiyatı + işlenmemiş + nakit) | nakit 1.78 + ayrılmış 0 |
| Abonelik ücreti | izlenmiyor | ayrı satır; tutarı senin girmen gerekir [DOĞRULANACAK: Claude ve ChatGPT aylık fatura] |
| Kota tüketimi | harcama gibi görünüyor | ayrı gösterge (belirteç ve liste fiyatı karşılığı) |
| Operasyonel verimsizlik | harcama gibi görünüyor | ayrı gösterge (işlenmemiş çağrı sayısı ve kota karşılığı) |
| Onay eşikleri, izin sınırları, günlük paylar | aynı | **aynı** |

## Sınırlar
- Bu değişiklik hiçbir yeni harcama yetkisi doğurmaz. Tavan CHF 300 kalır.
- Ücretli bir API eklenirse, onun her çağrısı gerçek nakit sayılır ve tavana girer.
- Abonelik kotası nakit sayılmasa da günlük paylar (ADR-116/117) korunur; kota israfı ayrıca ölçülür.

## Etkiler ve güvenlik
- Tavan yükselmez, yeni harcama yetkisi doğmaz. Bütçe rezervasyonu, onay eşiği ve izin sınırları aynen kalır.
- Etkisi: harcama göstergesindeki "kullanılan" değer 53.81'den yaklaşık 1.78'e iner. Kota ve verimsizlik ayrı göstergelere geçer.
- Risk: abonelik kotası "bedava" sanılıp tüketilebilir. Karşı önlem olarak günlük pay sınırları (ADR-116/117) aynen kalır, kota ayrı panelde izlenir.
- Uygulama, Guardian bütçe kayıtlarında bir sınıf alanı ve raporlama değişikliği gerektirir. Defter append-only kalır. Onaydan sonra yapılır.

## Onay için
Kullanıcı "ADR-126'yı onaylıyorum" derse uygulanır; onay ayrıca `docs/25-acik-kararlar.md`'ye kaydedilir.
