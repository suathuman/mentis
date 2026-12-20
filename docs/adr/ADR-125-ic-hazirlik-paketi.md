> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-125: İç hazırlık paketi — gönderilmez

**Durum:** KARAR — 14 Kasım 2026. Kullanıcı talimatı: "değerli fırsatlar için dış iletişim yapmadan teklif, demo ve birim ekonomisi hazırla."

## Karar
1. Kâşifin en yeni çıktısından, kanıt düzeyi OLCUM, KAYNAKLI ya da TEK_KAYNAK olan en güçlü en çok 3 problem kartı için Codex'te birer hazırlık görevi açılır (`TASK-HAZIRLIK-<gün>-PRB-n`). VARSAYIM ve BILINMIYOR kartlara hazırlık yapılmaz.
2. Paket şu başlıkları içerir: teklif taslağı, etiketli birim ekonomisi, rakip/fiyat karşılaştırması, sentetik demo planı, en ucuz doğrulama deneyi ve açık riskler.
3. Paket yalnız SSD'de `dokumente/hazirlik/` altına yazılır. Var olan dosyanın üzerine yazılmaz. Planda gönderim, yayın ya da eylem adımı yoktur.
4. Girdi yalnız herkese açık problem kartıdır. Kullanıcının profili ve girişim kayıtları (gizli) Codex'e gitmez.

**Test:** `tests/test_kesif.py`.
