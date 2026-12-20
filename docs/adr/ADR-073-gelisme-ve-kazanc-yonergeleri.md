> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-073: Gelişme ve kazanç yönergeleri — 5 kat aspirasyon, çok sağlayıcılı düşünme, alan bilgi tabanları, trend izleme, ekip yapısı

**Durum:** KARAR (yön) — kullanıcı talimatı, 11 Kasım 2026 gece. ADR-071'i tamamlar. Kullanıcının sözleri hafızaya fikir kaydı olarak da yazıldı.

## Yönergeler

| # | Yönerge | Karar | Bugün | Sıradaki somut iş |
|---|---|---|---|---|
| G1 | Kazanç hedefi koyduğumuzun 5 katı | `GOAL-VENTURES-PROFIT` v3: resmî basamaklar **değişmedi** (CHF 2.000 / 5.000); aspirasyon eklendi (CHF 10.000 / 25.000). İkisi de garanti değildir | Kayıtlı. Gerçekleşmiş gelir CHF 0 | Kazanç panosu (ADR-071 Y3) iki çizgiyi de gösterir |
| G2 | CORE (plan ve projeler) ile VENTURES (kazanç) eş zamanlı ve aynı düzeyde | §1.2 zaten böyle; I-13 korur | Hedefler ayrı kayıtlı; alan bazlı bütçe yok | Alan bazlı tahsis ve rapor (`O-05`) |
| G3 | Claude pahalıysa başka modeller (ChatGPT, Gemini, uygun altyapılar); yönlendirme kaliteli, sonra denetim | §12 Model Router. Yeni sağlayıcı: kayıt + bağdaştırıcı + kendi ölçümü. Seçim ölçüme göre: önce ucuz, kabul testi geçmezse güçlü (ADR-067) | Tek sağlayıcı (Claude, üç model). Model basamağı yalnızca teslimatta | Sağlayıcı bağdaştırıcıları (API anahtarını kullanıcı sağlar); her iş türü için kalite/maliyet ölçümü (`O-23`) |
| G4 | Her alanda sürekli öğrenme ve hâkimiyet | Pazarlamadaki kalıp her alana uygulanır: tek kaynaklı, kanıt düzeyli bilgi tabanı + denetçi + ölçüm seti | Yalnızca pazarlama (ADR-070) | Sıradaki alanlar: satış ve müzakere, fiyatlandırma ve finans, ürün ve teklif tasarımı, yazılım mimarisi, otomasyon (n8n), hukuk ve uyum, veri analizi |
| G5 | Saniyeler içinde, sürekli evrim | EVOLUTION: her değişiklik ölçülür; karar kuralı önceden kayıtlı; kötüleşen geri alınır (§16, I-14) | Bir ölçüm yapıldı (ADR-067) | Sürekli çalışan çekirdekte düzenli ölçüm döngüsü; bilgi tabanı sürümlerinin karşılaştırılması |
| G6 | Yüzlerce kişilik ekip gibi; kendi ekibini kurar | Çok ajanlı çalışma §6 ve §11'de var; ajan sayısı kendi başına değer değildir (§1.4) | Tek işçi, tek ajan türü | Rol tanımlı ajanlar (araştırma, teklif, teslimat, denetim, pazarlama); paralellik bütçe ve kalite ölçümüne bağlı |
| G7 | Trend ve pazar açıklarını izler; krizi fırsata çevirir; fırsat kaçırmaz | §9 Discovery, §14.6 | Üç keşif kaynağı; elle başlatılıyor | Sürekli keşif (Y1); trend kaynakları Source Registry'ye izin ve koşul denetimiyle; fırsat puanına "zamanlama" boyutu |
| G8 | Aklına gelen plan ve projeyi arayüzden söyler; düşünce planına ya da kazanç yöntemine eklenir | `mentis fikir` (yazıyla) var | Komut satırı; arayüzde giriş alanı ve ses yok | Arayüzde fikir girişi; fikrin türü (plan / proje / kazanç yöntemi); sesle giriş (Y6) |
| G9 | Kullanıcıya dair her güncel bilgiye erişim | ADR-059, ADR-061, ADR-063: yerel arşiv; iki kademe | Arşiv var; profil 90 madde; güncelleme elle | Arşivin düzenli artımlı alımı (Y1); bulut dışa aktarımları geldiğinde alım; profilin yenilenmesi |

## Değişmeyen sınırlar — "sınırsız" sözüne rağmen
Her biri ya üçüncü kişileri korur ya da kullanıcının kendi koyduğu sayıdır; kaldırılmaları ayrı ve açık karar ister (ADR-058).
- **Aylık harcama tavanı CHF 300.** Yeni model sağlayıcıları, abonelikler ve deneyler bunun içindedir. "5 kat" kazanç hedefine uygulanmıştır, harcama tavanına değil; tavanı değiştirmek ayrı bir karardır.
- **Veri çıkışı (I-24).** Kişisel arşivden alıntılar yalnızca adı sözleşmede yazılı sağlayıcıya gider. Yeni sağlayıcılar başlangıçta yalnızca `PUBLIC` ve `INTERNAL` veri alır; kişisel veriyi başka bir şirkete açmak ayrı karardır.
- **Dış iletişim izni (I-22)**, **şirket adına işlem (I-25)**, **yanıltıcı pazarlama yasağı (ADR-070)**, **gelir garantisi yok**.
- **Erişim, verilen izin kadardır.** Sistem kendi yetkisini genişletemez (I-03); yeni yetkiyi kullanıcı verir.

## Açık söylenmesi gerekenler
- "Her şeyi yapabilmek" ve "hiçbir eksik olmamak" ölçülebilir hedefler değildir. Ölçülebilen: kanıtlı yetenek sayısı, kabul testinden geçen teslimat, ölçüm setlerindeki puan, gerçekleşen kâr. Sistem yalnızca kanıtladığı işi teklif eder (I-27).
- "Yüzlerce kişilik ekip" bugünkü bütçe ve tek bilgisayarla karşılığı olan bir kapasite değildir. Paralel ajan, her biri model çağrısı demektir; CHF 300 tavanı içinde anlamlı paralellik onlarla değil birkaçla sınırlıdır.
- Claude bugün kullanıcının mevcut aboneliği üzerinden çalışıyor; kayıtlara liste fiyatı yazılıyor ama gerçek ek nakit çıkışı doğrulanmadı (`O-29`). Başka sağlayıcılar API anahtarı ve ayrı ödeme ister; "daha ucuz" olup olmadıkları ölçülmeden varsayılmaz.
- Evrim benzetmesi: sistem her adımda ölçerek iyileşebilir; iyileşmenin hızı ölçüm verisine bağlıdır. Pazarlama ve satışta veri, gerçek alıcı tepkisidir ve saniyelerde değil günlerde gelir.

## Kapanma kanıtı
Her satırın kendi kabul testi; değerlendirme belgesindeki kademe kaydı.
