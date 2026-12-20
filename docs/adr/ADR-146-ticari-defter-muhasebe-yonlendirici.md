# ADR-146 — Kalıcı ticari defter, tüketim muhasebesi ayrımı ve araştırma/öğrenme için yönlendirici

Durum: öneri (MBS-012 §5/§6, 19.11.2026); canlıya alınması ayrı kullanıcı onayı ister.

## Bağlam
- İş listesindeki kapanmış kalemler son 40'a kırpılıyor. Tur ve adım sayacı yalnız kalemlerde durduğu için, tükenmiş bir girişimin kalemleri düşünce girişim odakta yeniden geçtiğinde kök araştırma kalemi sıfır sayaçla yeniden açılabiliyordu (v19 raporunda açık risk).
- KRITIK kaynak seviyesinde Claude/Codex adımlı işlerin kaybolmadığı kanıtlanmamıştı.
- Arka plan modeli (Haiku) tüketimi, önbellek okuma/yazma ve gerçek gider tek tabloda karışık; ölçülmeyen değer sıfır gibi görünüyordu.
- Yönlendirici yalnız ticari doğrulamada çalışıyordu.

## Karar
1. **Ticari defter** (`meta.ticari_defter`, kırpılmaz): girişim başına kullanılan tur ve adım, son karar ve hüküm, kilit (tükendi / adım sınırı / durdurma önerisi). Sayaç asla geri gitmez. Defter yoksa açık C kalemlerinden türetilir (canlıdaki OTI-F44938CE17 gibi). `route_focus` kilitli girişime A kalemi açmaz ve yeni kök kaleme defterdeki sayacı taşır; `pick_ticari` kilitli girişimi seçmez. Kilidi yalnız kullanıcı açar: `mentis ventures ticari-ac <VEN> "<neden>"`. Önceki turlar geçmişte kalır, yeni tur 1'den sayılır.
2. **KRITIK sırası:** model adımlı CORE ve ticari görev READY kalır, erteleme nedeni yazılır, işçi yeniden başlasa da sırada durur, seviye düşünce alınır (test).
3. **Muhasebe** (`kernel/accounting.py`): pay muhasebesi (sayılan girdi), liste fiyatı eşdeğeri (USD, ödenen değil), kayıtlı gerçek gider (CHF) ayrı; ana model ile ikincil modeller (modelUsage'daki diğer kayıtlar, ör. Haiku) ayrı; dökümsüz çağrı "ölçülmedi" (None), sıfır değil. `tools/kaynak_raporu.py` ve `mentis kaynak` bunu kullanır.
4. **Yönlendirici genişlemesi:** `mentis arastir` ve RTM-OGRENME, aynı (normalleştirilmiş) soru son 14 günde tamamlanmış bir araştırma ya da öğrenme göreviyle yanıtlandıysa model çağırmaz; önceki görev kimliği ve yaşı gösterilir, `router.reuse` denetim kaydı bir kez yazılır. Kullanıcı `--yenile` ile her zaman taze ister.

5. **Abonelik koruması (Claude CLI):** MENTIS Claude'u yalnız kullanıcının abonelik oturumuyla çağırır. `--bare` (yerel `claude --help` 2.1.327: OAuth ve anahtar zincirini okumaz, yalnız ANTHROPIC_API_KEY / apiKeyHelper) hiç verilmez; API kimlik değişkenleri (ANTHROPIC_API_KEY, AUTH_TOKEN, BASE_URL, Bedrock/Vertex/Foundry, CLAUDE_CODE_SIMPLE) alt sürece geçmez. Oturum yok / anahtar geçersiz hatası "gönderilmedi, faturalanmadı" (ProviderDown) sayılır. Çıktı abonelik dışı bir kimlik kaynağı bildirirse (apiKeySource / auth.source) sonuç kabul edilmez ve süreç ömrü boyunca yeni Claude çağrısı gönderilmez. "--bare gelecekte -p için varsayılan olacak" bilgisi yerel yardım metninde görülmedi [DOĞRULANACAK]; json çıktı biçimi kimlik kaynağını bildirmiyorsa koruma ortam ve bayrak düzeyinde kalır.

## Sonuç
- Şema değişmez (43). Yeni yetki, sağlayıcı ya da harcama yok.
- Kalan risk: yeniden kullanım yalnız birebir aynı soruda çalışır; benzer ama farklı sorular yine araştırılır (bilinçli: kalite önce). Abonelik kotasının ikincil model tüketimini nasıl saydığı [DOĞRULANACAK].
