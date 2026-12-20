> MENTIS Şartnamesi v1.1 · [Çalışma kılavuzları](README.md) · [Dizin](../../README.md)

# Günlük keşif turu

**Ne yapar:** `tools/gunluk_kesif.py` kayıtlı üç kaynaktan (UK Contracts Finder, Remotive, Hacker News) yeni talep sinyallerini okur, fırsat adaylarını yeniden değerlendirir ve sonucu ilerleme ekranının günlüğüne yazar. Yalnızca okur: mesaj göndermez, para harcamaz, model çağırmaz. Kaynakların hız sınırları içinde kalır (Remotive: günde 1 çağrı).

**Elle çalıştırma:**

```bash
cd ~/Mentis/mentis && tools/gunluk_kesif.py
```

Aynı gün ikinci kez çalıştırılırsa aynı görevleri yeniden oluşturmaz. Süre: Hacker News başlığının büyüklüğüne göre 10–15 dakika.

**Zamanlama (kurulu DEĞİL):** her gün kendiliğinden çalışması için bir `launchd` görevi gerekir. Bu, Mac'te kalıcı bir ayar olduğu için kullanıcı onayıyla kurulur. Kurulursa: Mac açık ve SSD takılıyken günde bir kez çalışır; SSD takılı değilse yedek ve arşiv adımları atlanır, keşif yine çalışır.

**Sonuç nerede görülür:** ilerleme ekranı (canlı günlük), 3B Universe (fırsat adayları ve beceri düğümleri), `bin/mentis ventures demand` ve `bin/mentis ventures top`.

**Durdurma:** `bin/mentis stop` (Guardian durdurması Fetch çağrılarını da keser).
