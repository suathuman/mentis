# ADR-143 — Ticari kanıt türleri, bağımsız doğrulama, yetkili düzeltme ve MENTIS'in kendi araştırma sorusu

**Durum:** ÖNERİ. Yalıtılmış uygulandı (v15, dal `adim/ticari-kanit`); canlıya alınması ayrı kullanıcı onayı ister (MBS-008 §2: v14 onayı sonraki dağıtımları kapsamaz).
**İlgili:** ADR-140 (otonomi döngüsü), ADR-141 (ekonomik misyon, kanıt merdiveni), ADR-138 (ticari doğrulama sırası), MBS-008 §3–§5, §9, §11–§12.

## Bağlam
18.11.2026'da ilk otonom ticari döngü (RTM-OTONOMI-TICARI, KRR-F1CB42C9, VEN-GLADSHEIM-SMM) DEVAM hükmü verdi. Rapor şunu söylüyordu:
- ödeme kanıtı "bulunamadı";
- 8 fiyattan 5'i yazılım aboneliği (Buffer, Hootsuite);
- rakip hizmet fiyatlarının üçü tek alan adından (sidora.ch).

Eski kural ödeme alanındaki fiyat sayfası bağlantısını ödeme kanıtı saydı; fiyat türlerini ayırmadı. v14'teki düzeltme bir sözcük kuralıydı. MBS-008 bunu yeterli bulmadı: karar anahtar sözcüğe, fiyat ya da bağlantı sayısına dayanmamalı.

## Karar
1. **Türlü iddialar** (`domains/ventures/evidence.py`):
   - Araştırma raporu tek bir JSON bloğuyla biter: her iddianın türü, `var: true|false`, kaynağı, tarihi, pazarı, segmenti, kapsamı, para birimi, tutarı ve dönemi.
   - Türler:

     | Tür | Merdiven düzeyi |
     |---|---|
     | rakip hizmet fiyatı | yayımlanmış fiyat |
     | yazılım abonelik fiyatı | hizmet alımı kanıtı değil |
     | iş ilanı/maaş | hizmet alımı kanıtı değil |
     | satın alma bütçesi | ödeme niyeti |
     | gerçekleşmiş sözleşme | gerçekleşmiş satın alma |
     | müşteri ödeme davranışı | gerçekleşmiş satın alma |
     | kendi teklifimiz | iç kayıt |
     | kendi tahsilatımız | iç kayıt |
     | müşteri problemi | — |
     | model varsayımı | — |
   - "Kendi teklifimiz" ve "kendi tahsilatımız" yalnız iç kayıttan gelir; web araştırması bunları beyan edemez.
2. **Asimetrik güven:**
   - Türü model verir. Kod bir iddiayı yalnız düşürebilir, yükseltemez. `var: false` olumsuz kanıttır; "bulunamadı / doğrulanamadı / bilinmiyor" olumlu sayılmaz.
   - Fiyat kaydı sınıflandırmada ödeme türüne çıkarılamaz.
   - Ödeme düzeyi bir iddia ancak bağımsız doğrulamadan geçerse sayılır. Doğrulama: ikinci, ayrı bir model okuması, birebir alıntıyla. Kod alıntıda tutarı ve ödeme/alım ifadesini arar.
   - Durumlar: DOGRULANMADI, DOGRULANDI, DOGRULANAMADI. Doğrulama sayfayı kodla açmaz ve bu kayda yazılır.
3. **Kodun hükmü:**

   | Hüküm | Koşul |
   |---|---|
   | SINIFLANDIRMA | eski biçim rapor |
   | DOGRULAMA | rakip fiyat ölçütü (≥3 iddia, ≥3 alan adı) tuttu ve ödeme iddiası var |
   | DEVAM | ölçüt tuttu ve doğrulanmış ödeme kanıtı var |
   | YENI_ARASTIRMA | odak fiyat ya da ödeme |
   | DURDURMA_ONERISI | hiç fiyat yok |

   - Eksik ödeme kanıtı girişimi elemez; yalnız doğrulanmış fırsat olarak yükselmeyi engeller.
4. **Yetkili düzeltme** (`autonomy.reassess_ticari`, ticari ritmin üretecinde):
   - Eski kuralla verilmiş DEVAM'lar AYNI raporla yeniden değerlendirilir; yeni araştırma yapılmaz.
   - Hüküm değişirse eski karar silinmez ve değiştirilmez. Yeni bir düzeltme kararı tespiti, nedeni ve geçersiz kılmayı kaydeder.
   - Eski takip kararı ve ona bağlı geliştirici kalemi gerekçesiyle kapanır, yeni hükme göre sonraki adım açılır. İşlem idempotent; doğrudan veritabanı düzenlemesi yok.
5. **Adım zinciri ve kendi sorusu:** iş kalemi bir adım taşır.
   - Adımlar: `arastirma`, `siniflandirma` (Codex, aynı rapor, bağlantısız), `dogrulama`, `soru_taslagi` (Codex).
   - DEVAM'dan sonra sıradaki belirsizlik (farklılaşma → kanal → teslimat maliyeti) için MENTIS kendi sorusunu ve kabul ölçütünü yazar; sabit şablon yok.
   - Kod soruyu denetler: şema, uzunluk, bağlantı ya da iç işaret yok, veri çıkış denetimi, izinli kabul türleri, `min_kaynak` 2–6, aynı soru tekrarı yok. Geçen soru yeni araştırma kalemi olur.
   - Taslak modeli ham web metnini görmez; yalnız kodla sayılmış durumu görür.
6. **Sınırlar:**
   - Girişim başına kullanıcı kararı olmadan en çok 8 adım, araştırmada en çok 3 daraltma turu.
   - Aynı anda tek ticari görev; mükerrer kalem yok.
   - Web gerektirmeyen adımlar Codex'le yürür ve Claude payını kullanmaz.
7. **Yeni yetki yok:** bütün adımlar mevcut VENTURES PUBLIC model izinleriyle yürür (`PERM-VENTURES-MODEL-ARASTIRMA`, `PERM-VENTURES-MODEL-CODEX`). Canlı kayıtta aynı görev türüyle yüzlerce Codex çağrısı PUBLIC olarak geçti.

## Sonuçlar
- Canlı Gladsheim raporu artık DEVAM vermez: önce SINIFLANDIRMA, sınıflandırmadan sonra YENI_ARASTIRMA (odak fiyat; rakip fiyatı tek alan adından). Test: `tests/test_ticari_kanit.py`.
- Mission Control geçersiz kılınan kararı "GEÇERSİZ KILINDI", doğrulanmamış kanıtı "doğrulanmamış" gösterir.
- Bilinen sınırlar:
  - Doğrulama ikinci bir model okumasıdır; sayfa kodla açılmaz. Bu yüzden DEVAM hükmü ve Mission Control etiketi GEÇİCİ olarak işaretlenir. Kodla sayfa açma (Apify aracı, dal adim/apify) imza ve dağıtımdan sonra bu adımın yerine geçebilir.
- Veri çıkış denetimine takılan adım sessizce durmaz; kullanıcı karar paketine C kalemi olarak düşer. Tarih içeren bağlantılar (ör. /2023/03/14/) kişisel veri örüntüsüne takılabilir: güvenli yönde (gönderilmez).
  - Kod alıntının bağlamını anlamaz; yalnız tutarı ve ödeme ifadesini arar.
  - Kendi soru taslağında kabul ölçütü yalnız iddia türü ve kaynak sayısıdır.

## Kapanma kanıtı
- Canlıda en az bir ikinci ticari araştırmanın insan görevi açılmadan yürütülmesi.
- Gladsheim düzeltme kararının canlı kayıtta görünmesi.
