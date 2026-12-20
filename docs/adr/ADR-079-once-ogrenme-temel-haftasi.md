> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-079: Önce öğrenme — temel haftası, müfredat ve sistemin kendi müfredatını büyütmesi

**Durum:** KARAR — 12 Kasım 2026. Kullanıcı talimatı: "Şu an doğrudan para kazanmaya çalışması kayıp olur. Önce nasıl araştırılır, nasıl düşünülür, bilgi nereden alınır, paraya nasıl gidilir, piyasa ve gündem nasıl izlenir — bunları öğrensin; temeli sağlam kursun. Ve bunu ben demeden kendisi fark edip kursun."

## Karar
1. **Öncelik değişir.** Bu hafta amaç gelir değil, temeldir. Girişim önerileri "öneri" olarak durur; hiçbiri için satış adımı atılmaz. Haftalık girişim gözden geçirmesi sürer ama öğrenme raporları biriktikçe anlam kazanır.
2. **Müfredat.** `ops/ogrenme/mufredat.yaml`: dört kolda 20 çekirdek soru — araştırma yöntemi (5), düşünme ve karar (4), para ve iş modelleri (7), piyasa ve gündem (4). Sorular herkese açık bilgidir; sıra öğrenme sırasıdır (önce "iyi araştırma nasıl yapılır").
3. **Günlük öğrenme ritmi.** Sistem her gün sıradaki en çok üç soruyu web araştırma sağlayıcısıyla (ADR-078) araştırır; her rapor kaynaklıdır ve sonunda "uygulanabilir ilkeler" (kural, dayandığı kaynak, ne zaman geçerli olmadığı) içerir. Raporlar `dokumente/ogrenme/` altına yazılır.
4. **Sistem kendi müfredatını büyütür.** Öz değerlendirme (ADR-076) artık "öğrenmem gerekenler"i de yazar; geçerli sorular müfredata kendiliğinden eklenir ve öğrenme ritmi onları da araştırır. Kullanıcının söylemesi gerekmez.
5. **Bu özerkliğin sınırları.** Eklenen soru: kişisel bilgi taşıyamaz (web'e gider), yinelenemez, dört koldan birinde olmalıdır; sistem haftada en çok 6 soru ekleyebilir. Ekleme yetki ya da yeni harcama tavanı doğurmaz: sorular yalnızca kullanıcının kaydettiği ritim ve verdiği araştırma izni içinde, günde en çok üç araştırma ve koşu başına CHF 0,90 tavanıyla araştırılır.

## Bilerek yapılmayanlar
- Öğrenme raporları henüz ilkeye damıtılıp bilgi tabanına (pazarlama kalıbında) işlenmiyor ve sonraki görevlere kanıt olarak verilmiyor. Rapor okumak öğrenmek değildir: ilke çıkarılıp kullanılmadıkça ve etkisi ölçülmedikçe "öğrendi" denmez.
- Raporların doğruluğu makinece denetlenmiyor (ADR-078).
- Sistem müfredat dışındaki süreçlerini (yeni ritim, yeni izin, yeni araç) kendi kuramaz; bunları öz değerlendirmede önerir, kullanıcı kaydeder (I-03).

## Sıradaki işler
1. Damıtma: her koldaki raporlardan kaynaklı ilke tabanı (araştırma, düşünme, para, piyasa) ve bunların strateji, girişim önerisi ve araştırma görevlerine kanıt olarak verilmesi.
2. Ölçüm: ilke tabanıyla ve onsuz aynı işi yaptırıp kör karşılaştırma (EVOLUTION).
3. Araştırma sorusunu girişimden kişisel veriden arındırarak üretme.

## Kapanma kanıtı
`tests/test_ogrenme.py`; gerçek kurulumda ilk günün üç öğrenme raporu: [değerlendirme, 2. bölüm](../hedef-degerlendirme-2.md).
