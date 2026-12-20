> MENTIS Şartnamesi v1.1 · Bölüm 18 · [Dizin](../README.md) · [Çalışma protokolü](../CLAUDE.md)

# 18. Computer & Application Control, görsel algı, Voice ve JARVIS bağlantısı

## 18.1. Araç erişim önceliği

**Resmî API > desteklenen uygulama entegrasyonu > izinli tarayıcı otomasyonu > macOS Accessibility/UI Automation > ekran/görsel algılama ile kontrollü GUI eylemi.** Farklı araç yöntemleri aynı işlem için iki bağımsız etki yapmamalıdır; Action Ledger ve Gateway ortak kalır. Platform kısıtları, kullanım koşulları, 2FA ve kullanıcı güvenlik kontrolleri atlatılmaz.

## 18.2. Mac kullanım becerileri

Dosya okuma/düzenleme, terminal ve kod geliştirme, browser, desteklenen uygulama kontrolü, pencere/ekran algısı, izinli sistem durumu, araştırma kaynakları, belge üretimi, proje dosyası kontrolü. Hassas terminal işlem, silme, üretim push, sistem izinleri, hesap değişikliği, dış iletişim ve finansal araçlar Guardian riskine göre engellenir veya onay alır. Terminalde ajanlara host çapında sınırsız root/admin vermek yok; izole çalışma alanı, allowlist ve audit.

## 18.3. Observe–Act–Verify

GUI eyleminde önce hedef uygulama/window/account ve ilgili öğe belirlenir; görünüm değişiminde yeniden doğrulama yapılır. Etki riskli ise uygun onay ve snapshot/güvenli geri dönüş. Tıklama başarısı değil, dış uygulamanın beklenen durumuna ulaşması başarı sayılır. Yerel Mac offline/sleep iken ekran otomasyonu çalışmaz; yalnızca checkpoint/bekleme.

## 18.4. Görsel/çevresel algılama

Gelecekte desteklenen ekran, kamera, cihaz durumu ve kullanıcı tarafından açıkça yetkilendirilen sensörler üzerinden bağlamsal farkındalık geliştirilebilir. Görsel/ses kaydının sürekli ve görünmez olması varsayılan değildir. OS erişimi, kullanıcı onayı, saklama ve veri amacı ayrı denetlenir. Filmlerdeki mutlak ortamsal farkındalık vaat edilmez.

## 18.5. “Hey MENTIS” [KARAR]

Mac'te 'Hey MENTIS' sözü uygulamayı açar/öne getirir, ayarlanmış ise sesli komut alır. Mümkünse yerel wake-word, açık mikrofon izni, dinleme göstergesi, gizlilik modu, mute ve devre dışı bırakma. Yanlış tetiklenme/kaçırma, CPU/RAM maliyeti, macOS sleep kısıtları ve komut doğruluğu test edilir. Yüksek etkili sesli komut kullanıcı kimliği ve Guardian onayı gerektirir. MENTIS başlangıçta çoğunlukla **sessiz/görsel**; ayrı gelecek JARVIS projesi konuşan persona olabilir.

## 18.6. Iron Man J.A.R.V.I.S. / F.R.I.D.A.Y. yetenek haritası

| Filmden ilham alan yetenek | MENTIS'te gerçekçi karşılığı | Durum/sınır |
|---|---|---|
| Uzun süreli kişisel tanıma | İzinli ve kaynaklı Personal Context/Memory | CORE çekirdek hedefi |
| Sesli uyandırma/komut | Yerel wake-word, STT, izinli eylem | “Hey MENTIS” mevcut kapsamda |
| Masaüstü/uygulama kontrolü | API, Accessibility, browser/GUI | OS ve Guardian kısıtlı |
| Ekran ve çevre farkındalığı | Yetkili screen/camera/sensör işleme | Destek ve gizlilik koşuluna bağlı |
| Stratejik düşünme | Cognition, bağımsız araştırma, Simulator | Kesin geleceği bilme yok |
| Paralel uzman ajanlar | Orchestrator/dinamik Workforce | Bütçe ve koordinasyon sınırı |
| Uzun süreli bağımsız görev | Pulse, Mac/cloud worker | Local-only offline kalır |
| Araştırma ve icra | Discovery, Capability Factory, Tool Layer | İzin ve kaynak doğrulama |
| Anlık güvenlik ve durum | Guardian, telemetry, Mission Control | Tüm olaylar anlık garanti değil |
| Kendini geliştirme | Evolution, test, canary/rollback | Kritik değişiklik onaylı |
| 3D/holografik sunum | 3D Knowledge Universe; AR/VR daha sonra | Gerçek hologram mevcut MVP değil |
| Cihazlar arası entegrasyon | Yetkili API/cihaz connector'ları | Cihaz ve platform uygunluğu gerekir |
