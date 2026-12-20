# ADR-144 — Apify ile harcama korumalı, salt-okuma veri toplama

**Durum:** ÖNERİ.
- Kod yalıtılmış dalda: `adim/apify`.
- Canlıya alınması ayrı dağıtım onayı ister.
- MENTIS'in kullanması için manifest kaydı ve izin kullanıcı imzası ister: `ops/apify/imzala.sh`.

**İlgili:** ADR-037 (Fetch Gateway: yalnız GET, kimlik bilgisi yok), Action Gateway (G03/G04), kullanıcı kararı (18.11.2026: MENTIS ve Claude Code için ortak 29 USD/ay), `docs/notlar/apify-belgeler-2026-11-18.md`.

## Karar
1. **Yer:**
   - Apify bir Action Gateway aracıdır (`apify.run_actor`, `effect_class: READ`, `external: true`, `max_data_class: PUBLIC`).
   - Fetch Gateway kimlik bilgisi taşımaz ve POST yapmaz (ADR-037); Apify ikisini de gerektirir. Bu yüzden Fetch Gateway'in kuralları gevşetilmedi.
   - Yetki, risk, durdurma, defter ve uzlaştırma Action Gateway'in mevcut yolundan geçer.
2. **Harcama** (`kernel/capability_factory/apify.py`):
   - Çalıştırmadan önce kontrol: hesap kullanımı + defterde açık ayrılmışlar + en kötü maliyet ≤ 25 USD. 29 USD'ye kalan pay, gecikmeli muhasebeye karşı ayrılır.
   - En kötü maliyet: PPE'de çalıştırma tavanı + bellek × süre × 0,2 USD; kullanım başı Actor'da bellek × süre × 0,2 USD.
   - Çalıştırma sınırları: başına en çok 0,50 USD (MENTIS), 2 GB, 600 saniye, 200 öğe.
   - Hesap sınırı kullanıcının kararından (29 USD) yüksekse hiçbir çalıştırma başlamaz.
   - Gerçek maliyet `usageTotalUsd`'den okunur ve sonradan uzlaştırılır.
   - Gateway'in CHF bütçesine manifestteki üst değer (CHF 0,50) ayrılır; aylık CHF 300 kök sınırı aynen geçerli.
3. **Ortak defter:** `<home>/apify/defter.jsonl` MENTIS'in (`mentis:<eylem>`) ve Claude Code'un (`claude_code`) kullanımını ayrı kaydeder. Bütçe toplamı ortaktır.
4. **Güvenlik:**
   - Anahtar yalnız Anahtar Zinciri'nde tutulur; koda, deftere, günlüğe, model bağlamına ve Actor girdisine girmez.
   - Her çalıştırma `LIMITED_PERMISSIONS` ve sabitlenmiş kararlı sürümle başlar.
   - Tam izinli ya da kullanımdan kalkmış Actor reddedilir.
   - Girdide kimlik bilgisi alanı ve konut vekili olamaz.
   - Sonuç GÜVENİLMEYEN, PUBLIC içerik olarak alınır (`action.result_item`); içindeki talimat uygulanmaz.
5. **Keşif:** izin hedefi `*/*`; MENTIS Store'dan yeni Actor seçebilir. Seçim ücret modeline, izin düzeyine ve kullanıma bakılarak yapılır. Her çalıştırma yine bütçe ve izin kapısından geçer.

## Vermediği
Dış iletişim, yayın, hesap ya da abonelik değişikliği, ödeme, kişisel veri toplama, zamanlanmış çalıştırma, CORE veya INTERNAL veri çıkışı.

## Bilinen sınırlar
- Sonuç dosyası tek çalıştırmada en çok 400.000 karakter alınır.
- Planlayıcıya (araç seçimi) henüz bağlı değil: ilk kullanım noktası ticari doğrulama adımı olacak (sonraki dilim).
