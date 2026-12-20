# ADR-145 — Durdurulmuş girişim koruması, korunan kullanıcı projeleri ve kaynak koruması

Durum: kabul (kullanıcı kararı MBS-011, 19.11.2026)

## Bağlam
- `store_proposals()` model önerisini aynı `venture_id` ile yeni sürüm olarak yazıyordu: DURDURULDU bir girişim sessizce yeniden açılabiliyordu.
- Kullanıcı GLADSHEIM'ı kendi projesi olarak korumaya aldı: MENTIS izler, izinli bilgiyi okur, genel ders çıkarır; müdahale etmez, geliştirmez, ticari kullanmaz, kendi girişimi saymaz.
- Sürekli Test geri alınabilir biçimde askıya alındı; geri alma yolu yoktu.
- 19.11'de `ventures duraklat 0` gün sayısı yerine neden sanıldı (7 gün duraklatma, 30 sn sonra düzeltildi).

## Karar
1. Model önerisi (takma ad dahil, kanonik kayıt üzerinden) DURDURULDU girişimin aşamasını değiştiremez: öneri reddedilir, `venture.proposal_rejected` denetim kaydı yazılır.
2. Yeniden açmayı yalnız kullanıcı yapar: `mentis ventures devam <VEN> "<neden>"` (actor `user:`). Durdurmadan önceki aşama denetim kaydından okunur; ret kaydı ve geçmiş korunur. `olumsuz_kanit` ve `mukerrer` ile durdurulan ve korunan proje açılmaz.
3. Korunan kullanıcı projeleri `meta.korunan_projeler` (tohum: GLADSHEIM). Eşleşen öneri saklanmaz; eşleşen girişime ticari iş kalemi açılmaz; öneri talimatı MENTIS'ten kullanıcının projelerinden bağımsız, farklı sektörlerde kendi girişimlerini keşfetmesini ister. Listeyi yalnız kullanıcı, imzalı kontrol düzlemi değişikliğiyle değiştirir (kind `ventures.protected.set`, R4; CLI `mentis ventures korunan --ekle/--cikar` yalnız isteği hazırlar). Düz yazma yolu yoktur.
4. Durdurulmuş ya da korunan girişimin açık C kalemi veya görevde kalmış işi başka bağımsız girişimin seçilmesini engellemez (pick_ticari).
5. `duraklat <sayı>` tek sayısal argümanı gün sayısı olarak okunur.
6. Kaynak koruması (`kernel/resources.py`, pulse alma noktasında): disk boş alanı (statvfs), swap doluluğu, `kern.memorystatus_level` ve MENTIS'in kendi süreç ağacı (çekirdek + işçi + Claude/Codex CLI alt süreçleri; RSS ve ağır alt süreç sayısı) ölçülür.
   - NORMAL: ağır alt süreç tavanı 2.
   - BASKI (disk < 20 GiB, swap > %85, bellek seviyesi < 25 ya da MENTIS RSS > 3000 MB): paralellik düşer — aynı anda tek görev, ağır alt süreç tavanı 1; öğrenme durmaz, sırayla yürür (dağıtım kapısı 25 GiB üstü olağan; takas başka uygulamalar yüzünden sürekli yüksek olabilir). Düşük öncelikli iş yalnız KRITIK seviyede bekler.
   - KRITIK (disk < 15 GiB ya da bellek seviyesi < 10): yalnız CORE ve ticari iş, ağır model alt süreci açılmaz.
   - Kullanıcı emri hiçbir seviyede bekletilmez. Bekleyen iş düşmez (`deferrals` kaydı). Seviye değişimi bir kez denetim kaydına yazılır. Sıkıştırılmış bellek ölçülemiyor: None kalır, sıfır sayılmaz.
   - Eşikler `<home>/kaynak-esikleri.json` ile değiştirilir. `mentis kaynak` yalnız rapor verir: başka süreç kapatılmaz, dosya silinmez. Temizlik araçları ancak doğrulanmış envanterle (yol, boyut, sha256, kullanıcı onayı, kopyala-doğrula) eklenebilir; bu sürümde yok.

## Sonuç
Durdurma kararları kalıcıdır ve geri alınması açık bir kullanıcı eylemidir. Korunan proje listesi yetki doğurmaz, yalnız kısıtlar.
