> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-080: Öğrenme döngüsü — araştır, damıt, kullan, ölç

**Durum:** KARAR (ilk üç halka) + AÇIK (ölçüm) — 12 Kasım 2026. Kullanıcı talimatı: "Bu adımları çok ayrıntılı planla ve sisteme entegre et; her konuda, her kaynaktan sürekli öğrensin."

## Döngü
| Halka | Ne yapar | Nerede | Durum |
|---|---|---|---|
| 1. Sor | Müfredattaki sıradaki soru; sistem öz değerlendirmede kendi sorusunu ekler | ADR-079 | Çalışıyor |
| 2. Araştır | Web araştırması; en az dört sayfa açılır, en az iki birincil kaynak; topluluk kaynakları "topluluk görüşü" diye işaretlenir | ADR-078, `domains/ventures/research.py` | Çalışıyor |
| 3. Damıt | Raporun "uygulanabilir ilkeler" bölümü model çağırmadan ayrıştırılır: kural, dayanak, geçerli olmadığı durum, bağlantılar. Bağlantısız ilke `ZAYIF` | `domains/core/principles.py` | Bu adımda yazıldı |
| 4. Kullan | İlkeler kanıt bloğu olarak verilir: araştırma kolu sonraki her araştırmaya; bütün kollar öz değerlendirmeye ve girişim önerisine | `knowledge.bundle` (konu `ilkeler`), `self.bundle` | Bu adımda yazıldı |
| 5. Ölç | Aynı iş ilkelerle ve ilkesiz yapılır, kör puanlanır; karar kuralı koşudan önce kayıtlı | EVOLUTION (§16) | **Yazılmadı** |
| 6. Düzelt | İşe yaramayan ya da çelişen ilkenin gücü düşürülür ya da kaldırılır | — | **Yazılmadı** |

## Kararlar
1. **İlke talimat değildir.** Web'den derlenmiş rapordan geldiği için güvenilmeyen veridir (I-08): görevlere veri bloğu olarak verilir; görevin kendi kurallarıyla çelişirse görevin kuralları geçerlidir. Sistemin yetkisini, sınırını ya da iznini değiştiremez.
2. **Damıtma belirlenimcidir.** Model çağrısı ve maliyeti yoktur; rapor kalıba uymuyorsa ilke çıkmaz (uydurma yok). Aynı kural ikinci kez yazılmaz.
3. **Kaynaklar.** Araştırma açık web'i okur; halka açık topluluk ve platform sayfaları (Reddit, forumlar, YouTube anlatımları, pazar yerleri, uygulama mağazaları, sosyal medyadaki uygulayıcılar) kaynak çeşitliliği için kullanılır ama tek başına kanıt sayılmaz. **Hesap açılmaz, giriş yapılmaz, erişim engeli zorlanmaz**; açılamayan sayfa "açılamadı" diye yazılır. Giriş gerektiren içerik (özel gruplar, ücretli raporlar) kapsam dışıdır; her biri ayrı izin ve sağlayıcı koşulu ister.
4. **Yeni ritim gerekmez.** Damıtma, kullanıcının zaten kaydettiği öğrenme işleminin içinde yapılır.

## Ölçüm planı (halka 5; sıradaki iş)
- **Set:** her koldan 3 görev (ör. "şu pazar için talep kanıtı topla", "şu iki seçenekten birini gerekçeyle seç"), kabul ölçütleri önceden yazılı: kaynak sayısı ve birincil kaynak oranı, "bulunamayanlar" dürüstlüğü, sonuçla kanıt uyumu.
- **Koşu:** aynı görev ilke bloğuyla ve bloksuz; puanlayan model hangi sürüm olduğunu bilmez.
- **Karar kuralı (koşudan önce kayıtlı):** asgari 6 görev; ortalama fark eşiğin altındaysa "etkisi gösterilemedi" yazılır ve ilke tabanı görevlerden çıkarılmaz ama "öğrendi" denmez.
- **Sınır:** puanlayan da bir modeldir; gerçek ölçü, bu ilkelerle seçilen işlerin gerçek sonuçlarıdır.

## Açık söylenmesi gerekenler
- "Her kaynak" hedefi bugün açık web ile sınırlıdır. Video içeriği yalnızca sayfadaki metin kadar okunur; görüntü ve ses izlenmez.
- İlkenin doğruluğu denetlenmiyor: bağlantının kuralı gerçekten desteklediği makinece doğrulanmaz.
- Bu döngü bilgi biriktirir; becerinin arttığını ancak halka 5 gösterir.

## Kapanma kanıtı
`tests/test_principles.py`, `tests/test_ogrenme.py`; gerçek kurulumda ilk raporlardan damıtılan ilkeler: [değerlendirme, 2. bölüm](../hedef-degerlendirme-2.md).
