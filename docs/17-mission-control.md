> MENTIS Şartnamesi v1.1 · Bölüm 17 · [Dizin](../README.md) · [Çalışma protokolü](../CLAUDE.md)

# 17. Mission Control, Universal Workspace, 3D Universe ve global komut

## 17.1. Görsel yön [KARAR]

Arayüz referansı: **https://sumequities.com/** — sinematik, karanlık, holografik hissi olan, üç boyutlu beyin/knowledge-graph estetiği. Referans tasarım dili içindir; başka sitenin kodunu veya korunan tasarım unsurlarını izinsiz kopyalama amacı değildir. **İşlevsellik görsellikten üstündür.** Gerçek bilgi/görev/araç/finans durumuyla ilişkili düğümler, kenarlar, akışlar ve etkileşimler.

## 17.2. Evrensel çalışma alanı [KARAR]

Kalıcı yan navigasyon: `Universe`, `CORE`, `VENTURES`, `Personal Goals/Projects`, `Finance/Portfolio`, `Research/Discovery`, `Memory/Knowledge`, `EVOLUTION`, `Agents/Tasks`, `Guardian/Approvals`, `System Health/Settings`. Tüm alanlarda ortak global arama ve hızlı komut; geçişte proje/kişi/görev bağlamı korunur. Kullanıcının anlık kontrolü, stop/pause/permissions/rollback ve kritik uyarılar erişilebilir kalır.

## 17.3. Üç etkileşim seviyesi

1. **Universe:** Canlı gerçek veriyle ilişkilendirilmiş 3D proje/knowledge graph; kişi, proje, şirket, kaynak, beceri, deney, görev, karar ve finans bağlantıları; zoom, odak, filtre, zaman yolculuğu, renk/ikon/animasyon yalnızca veri temelli.
2. **Dedicated 2D Workspaces:** İşe özel, erişilebilir ve verimli ekranlar. Finance'te gerçek kâr, VENTURES'ta pipeline, CORE'da hedef, Evolution'da deney karşılaştırması, Research'te kaynak/kanıt, Guardian'da izin/denetim.
3. **Global Search & Command:** Doğal dil ile soru, geçmiş karar arama, dosya/proje bulma, yeni çok aşamalı görev başlatma; arama ve gerçek dış eylem talebi net ayrılır; Guardian uygulanır.

## 17.4. 3D karmaşıklık yönetimi

Tüm düğümleri her zaman çizme zorunluluğu yok. Proje/alan/hedef/time-range filtreleme, önem merkezli yerleşim, community clustering, lazy-loading, düşük LOD, viewport culling, klavye/liste/2D alternatifleri, reduced-motion ve erişilebilirlik gerekir. Binlerce düğümde Mac M4 Air üzerinde gerçek FPS/RAM/ısınma performansı ölçülür. Arayüz kaynak verisinden kopmuşsa `stale/offline` gösterir; sahte canlı ilerleme animasyonu kullanılmaz.

## 17.5. Gerçek veri bağları

| UI bileşeni | Kanonik kaynak | Başarısızlık görünümü |
|---|---|---|
| Task status | Pulse | Son doğrulama zamanı + stale |
| Approval | Guardian | Güvenli kilitli mod |
| User goal progress | Goal/CORE | Kanıt yoksa unverified |
| Finance | Finance Ledger | Reconciliation pending/stale |
| 3D relationships | Memory projection + source refs | Kaynak eksikliği gösterilir |
| Evolution dashboard | Evaluation Registry | Test tamamlanmadı etiketi |
| Cloud/Mac health | Telemetry | Offline/unknown açık |

## 17.6. Onay ekranı

Gerçek alıcı, hesap, tam değiştirilebilir içerik, hedef, tutar, veri, risk, süre, dış etki ve iptal sınırı gösterilir. Onay, son gerçek işlem parametrelerinin hash/sürümüyle bağlanır. Kullanıcı `Approve`, `Reject`, `Revise`, `Pause`, `Revoke` ve ilgili stop seviyelerini kullanabilir. Onay sonucu güvenilir backend kaydıyla kesindir; yalnızca ön yüz taslağı değildir.

## 17.7. Bildirimler [KARAR]

Kritik güvenlik ve durdurulmuş yüksek etkili işlemler hemen; onay bekleyen işler gerektiğinde; rutin ilerleme toplu digest ve gerektiğinde çalışma alanı durumu. Aynı olay için bildirim tekilleştirme, kullanıcıya ayarlanabilir önem/sıklık, sessiz mod, anlamlı risk sinyali, tekrarlayan reddedilmiş önerileri azaltma. Desteklenen push/e-posta/diğer yetkili kanal seçimi ayrı konfigürasyondur.

## 17.8. Companion — Mac dışı onay ve durdurma [TASARIM — ADR-040]

**Aşama A (Mac-tek, §19.7):** Companion yoktur. Mac kapalıyken hiçbir iş koşmadığı için bekleyen onay da oluşmaz. Telefona giden bildirim yalnızca bilgilendirir, işlem yaptırmaz.

**Aşama B (kontrol düğümü):** Kontrol düğümü, telefondan açılabilen minimal bir web arayüzü sunar:

- Bekleyen onay kartları (alıcı, hesap, tutar, risk, içerik özeti, payload hash'i), `Approve` / `Reject`.
- `Task Stop`, `Project/Venture Stop`, `Global Stop`.
- Sistem durumu: çalışan görevler, son doğrulama zamanı, bayat/çevrimdışı işaretleri.

Kurallar:

- Kimlik: cihaza bağlı, parolasız kimlik doğrulama (passkey/WebAuthn **[ADAY]**, `O-36`).
- **R4 uzaktan onaylanamaz**; kart "Mac'te incele" olarak görünür.
- `RESTRICTED` içerik telefonda gösterilmez; yalnızca özeti ve hash'i görünür.
- Companion ikinci bir yetki otoritesi değildir; yalnızca Guardian Registry'ye istek gönderir.

**Arayüz olmadan durdurma (her aşamada):**

1. Mac'te komut satırı: `mentis stop --global` (uygulama penceresi açılmasa da çalışır).
2. Aşama B'de Companion.
3. Son çare, MENTIS'ten bağımsız: sağlayıcı panellerinden API anahtarlarını iptal etme. Hangi panelde hangi anahtarın olduğu [runbook'larda](runbooks/README.md) tutulur ve G34 tatbikatında denenir.
