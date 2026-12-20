> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-071: Birey olarak MENTIS — kullanıcının yedi yönergesi ve sıraya alınması

**Durum:** KARAR (yön ve öncelik) — kullanıcı talimatı, 11 Kasım 2026 gece. Hepsi şartnamede zaten vardır (§1.1, §13, §14, §17, §18); bu kayıt onları öne alır ve sıraya koyar.

## Yönergeler ve bugünkü durum

| # | Yönerge | Şartnamedeki yeri | Bugün | Sıradaki somut iş |
|---|---|---|---|---|
| Y1 | Komut bekleyen değil, kendi düşünen ve iş başlatan bir birey | §1.1, §13 (proaktif CORE), I-19, G22 | **Yok.** Her koşuyu Claude Code başlatıyor | Sürekli çalışan çekirdek: oturum açılınca başlar; zamanı gelen işi (keşif, değerlendirme, strateji) kendisi görev yapar. Her iş kayıtlı hedefe bağlı, izin ve bütçe içinde |
| Y2 | İlke ve planları kendi vizyonu olarak taşır | §1, `docs/26`, ADR-068 | Kısmen: hedefler kayıtlı, görevler hedefe bağlı | Her model görevine misyon ve değişmez özeti kanıt bloğu olarak verilir; çıktılar ona göre denetlenir |
| Y3 | Hangi işten ne kadar, ne zaman kazanmayı beklediğini kullanıcı görür | §14.6–14.7, §15, I-12, I-18 | **Yok.** Deney ve fırsat kayıtları var; gelir tahmini yok | Girişim kaydı: varsayımlar, aralıklı tahmin (düşük / beklenen / yüksek), güven, gerçekleşen. Tahmin her yerde "tahmin" etiketiyle; gerçekleşen ayrı (I-12). 3B'de girişim düğümleri |
| Y4 | 3B'de MENTIS çekirdeği merkezde; iyi tasarım ve kullanışlı gezinme | §17 | **Yapıldı (bu adım):** çekirdek merkeze sabit, belirgin; imlece yakınlaşma, klavye, "Çekirdek" düğmesi | Girişim ve tahmin düğümleri (Y3); görsel cilanın sürmesi |
| Y5 | Tarayıcı sayfası değil, bilgisayarda çalışan bir uygulama | §17, `docs/21` (Tauri 2 [ADAY]) | **Yok.** Yerel web sayfası | Masaüstü kabuğu: menü çubuğu simgesi, kendi penceresi, oturum açılışında başlama. Yığın seçimi ölçümle (`docs/21`) |
| Y6 | "Mentis" denince ekranda açılır; sesli komut | §18.5 "Hey MENTIS", `O-19` | **Yok.** Motor adayı bile seçilmedi | Yerel uyandırma sözcüğü ve konuşma tanıma adaylarının ölçümü (yanlış tetikleme, CPU/RAM); mikrofon izni, dinleme göstergesi, kapatma |
| Y7 | Uygulama, otomasyon (n8n dahil) ve Claude Code programlarını planlar, kodlar, pazarlar | §10, §14, ADR-066, ADR-070 | Kısmen: tek dosyalık modül teslimatı; pazarlama bilgi tabanı | Çok dosyalı proje teslimatı (çalışma alanı, test, düzeltme döngüsü); n8n iş akışı teslimatı; her biri kabul testli |

## Sıra
Y4 (bitti) → Y1 → Y3 → Y2 → Y7 → Y5 → Y6. Gerekçe: Y1 olmadan "birey" yoktur; Y3 kullanıcının hâkimiyetidir; Y5 ve Y6 arayüzdür ve yol haritasında Faz 7'dedir (§24.5 kısma sırasında ilk kalem). Kullanıcı bunları öne almak istiyor; güvenlik kapıları kısılmadan yapılır.

## Açık söylenmesi gerekenler
- **MENTIS kendi dil modeli değildir ve olmayacaktır.** Kendi modüler çekirdeği (hafıza, hedef, yetki, görev, ölçüm) olan ve düşünmek için model sağlayıcılarını kullanan bir sistemdir (§1.1 "C yaklaşımı", §12 Model Router). Kendi modelini eğitmek CHF 300 tavanıyla ve bu donanımla yapılamaz. "Birey" olan, sürekliliği ve hedefleri taşıyan çekirdektir.
- **Gelir tahmini garanti değildir** ve hiçbir yerde gerçekleşmiş gelir gibi gösterilmez (I-12, `no_guaranteed_income_claims`). Bugün dürüst tahmin "veri yok"tur: gönderilmiş teklif ve müşteri yanıtı olmadığı için dönüşüm oranı bilinmiyor.
- **Özerklik izinlerin içindedir.** Kendi başlattığı işler de kayıtlı hedefe, verilmiş izne, CHF 300 tavanına ve dış iletişim kapısına bağlıdır (ADR-058). Yeni yetkiyi kullanıcı verir.
- **Sürekli dinleme mahremiyet konusudur** (I-19): yerel işleme, görünür gösterge ve tek tuşla kapatma olmadan açılmaz.

## Kapanma kanıtı
Her yönergenin kendi kabul testi ve değerlendirme belgesindeki kademe kaydı.
