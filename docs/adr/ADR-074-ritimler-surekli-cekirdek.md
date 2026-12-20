> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-074: Ritimler ve sürekli çalışan çekirdek — sistem zamanı gelen işi kendisi başlatır

**Durum:** KARAR — 11 Kasım 2026. ADR-071'in Y1 yönergesi: "komut bekleyen değil, kendi iş başlatan".

## Karar
1. **Ritim.** Sistemin kendiliğinden başlattığı her tekrarlı iş bir ritim kaydıdır: kimlik, sürüm, bağlı hedef ve alan, amaç, sıklık (günlük ya da haftalık; en erken saat), üreteç adı, koşu başına maliyet tavanı, açık/kapalı. Örnekler: `ops/ritim/`.
2. **Ritmi kullanıcı kaydeder.** `rhythm.register` imzalı kontrol düzlemi değişikliğidir (`mentis rhythm add <dosya>`). Sistem kendi kendine ritim ekleyemez; böylece süreklilik gerekçesiz kayıt ve maliyet doğurmaz (I-19) ve yetki kendiliğinden genişlemez (I-03).
3. **Üreteçler kapalı listedir.** Kayıt yalnızca koddaki bir üretecin adını seçer; komut ya da kod taşıyamaz. İlk üç üreteç: `kesif_gunluk` (üç kaynaktan okuma; model ve harcama yok), `puanlama` (yerel yeniden değerlendirme; keşif bittikten sonra), `strateji_haftalik` (bir model çağrılı strateji görevi).
4. **Ritim yetki vermez.** Ürettiği görev olağan yoldan geçer: hedef kuralı (ADR-068), izin, bütçe, geçitler. İzni bitmiş bir ritmin görevi reddedilir ve bu görünür.
5. **Bir dönem bir kez.** Koşu kaydı (ritim, dönem) çiftinde tektir. Başarısız koşu aynı dönemde yeniden denenmez; kayıtta `FAILED` olarak durur (yeniden deneme fırtınası yok).
6. **Durdurma ve bütçe.** Küresel durdurma varken ritim iş başlatmaz (I-21). Kalan aylık bütçe koşu tavanının altındaysa koşu `SKIPPED` yazılır.
7. **Sürekli çalışan çekirdek.** `mentis serve`: kontrol süreci ve sandbox'taki işçi; işçi ölürse artan beklemeyle yeniden başlatılır; kapanışta işçi de kapanır. `mentis service install|status|stop|uninstall`: bunu oturum açılışında başlayan bir macOS kullanıcı hizmeti yapar (yönetici yetkisi istemez; kaldırmada dosya silinmez, yeniden adlandırılır).

## Bilerek yapılmayanlar
- **Sistem kendi görevini henüz icat etmiyor.** Ritimler önceden tanımlı işleri başlatır. Strateji önerilerini kendiliğinden göreve çevirme ayrı bir adımdır ve aynı sınırlarla (kapalı adım dili, hedef, izin, tavan) yapılacaktır.
- Mac kapalıyken ya da uykudayken iş yürümez; açıldığında o günün dönemi başlar (I-16).
- Gerçek uyku/uyanma ve günlerce kesintisiz çalışma denenmedi; kademe `functional`.

## Geri dönüş
`mentis service uninstall`; ya da ritmi `enabled: false` yeni sürümle kaydetmek; ya da `mentis stop`.

## Kapanma kanıtı
`tests/test_rhythm.py` (15 test; biri gerçek süreçlerle); gerçek kurulumda ilk kendiliğinden koşu: [değerlendirme](../hedef-degerlendirme.md).
