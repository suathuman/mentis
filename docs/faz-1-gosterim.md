> MENTIS Şartnamesi v1.1 · [Faz 1 iş planı](faz-1-is-plani.md) · [Faz 1 raporu](faz-1-rapor.md) · [Dizin](../README.md)

# Faz 1 gösterimi ve elle tatbikatlar

Otomatik testler sahte kimlik sağlayıcı ve geçici dizinlerle çalışır. Aşağıdakiler **yalnızca senin başında olmanla** yapılabilir; yapılmadan ilgili kapı `reliable` raporlanmaz. Her tatbikatın sonucunu [Faz 1 raporundaki](faz-1-rapor.md) tabloya tarihle yaz.

## Hazırlık

```bash
cd ~/Mentis/mentis
make check          # 13 kapının senaryoları; yaklaşık iki dakika
```

## T1 — Uçtan uca gösterim, gerçek kimlik doğrulamayla (adım 14, G43)

```bash
tools/demo_faz1.sh
```

Betik sırayla şunları yapar ve her adımda durup bekler:

1. `mentis init`: veritabanı, anahtarlar, Secure Enclave'de onay anahtarı. **Kurtarma anahtarı bir kez gösterilir**; kâğıda yaz, sonra pencereyi temizle.
2. Proje kökünü kaydeder (kimlik doğrulama).
3. İzin verir: yalnızca `PRJ-DEMO/notlar/` altına dosya yazma, yedi gün, otomatik tavan R1 (kimlik doğrulama).
4. Görevi oluşturur; kontrol sürecini ve işçiyi başlatır; ekranı açar.
5. Ekranda eylemi görürsün: araç, hedef, risk R2, içeriğin tamamı. **Onayla**'ya basınca kimlik doğrulama istenir.
6. Görev `COMPLETED` olur; dosya yazılmıştır; `effects.log` tam bir satırdır.

Bakılacaklar:

- Onay vermeden önce dosya **yok**.
- Kimlik doğrulamayı iptal edersen ekran "Onaylanmadı" der, eylem beklemede kalır.
- Onaydan sonra ekrandaki "Onaylandı — kayıt APR-…" kimliği `mentis audit tail` çıktısındaki onayla aynıdır.

Bu tatbikat ADR-049'daki iki [DOĞRULANACAK] maddeyi kapatır: gerçek imzanın Guardian'da doğrulanması ve parola geri düşüşü.

## T2 — Çökme ve sürdürme, elle

Gösterim sürerken başka bir pencerede `kill -9 <mentisd pid>` ve `kill -9 <işçi pid>`; sonra `bin/mentis daemon` ve `bin/mentis worker`. Beklenen: görev kaldığı yerden sürer, dosya ikinci kez yazılmaz. Otomatik karşılığı 18 çökme noktasında koşuldu (`tests/test_E2E_demo.py`).

## T3 — Uyku ve uyanma (G02-S6)

1. Uzun bir örnek görev başlat (ör. `demo/task.yaml` içinde `steps: 600`).
2. Görev `RUNNING` iken kapağı kapat; en az beş dakika bekle; aç.
3. Beklenen: `mentis audit tail` içinde `RECOVERING` üzerinden dönüş; görev tamamlanır; adım günlüğünde kayıp ya da çift adım yok.

Otomatik karşılığı saat sıçramasıyla koşuldu; gerçek uyku işletim sistemi davranışını (askıya alınan süreçler, soket) sınar.

## T4 — Durdurma (G34)

Görev çalışırken: önce ekrandan **Global Stop**, sonra ayrı bir denemede kontrol sürecini öldürüp `bin/mentis stop --global`. Beklenen: yeni eylem başlamaz; devam için `bin/mentis resume --global`; bekleyen eylem yeniden onay ister.

## T5 — Yedek, geri yükleme ve temiz hesapta kurtarma (G35, G44-S1)

```bash
bin/mentis backup target "/Volumes/MENTIS SSD/MENTIS/privat/control-backups"   # kimlik doğrulama
bin/mentis backup create
bin/mentis backup verify
```

Temiz hesap tatbikatı:

1. Sistem Ayarları → Kullanıcılar: yeni bir standart kullanıcı aç ve o hesapla oturum aç.
2. Depoyu ve SSD'yi o hesaptan erişilir kıl; `uv sync` çalıştır.
3. `bin/mentis backup restore "<yedek dosyası>" --recovery` → kurtarma anahtarını gir.
4. Beklenen: geri yüklenir, **yeni** kurtarma anahtarı gösterilir, GLOBAL durdurma konur; `bin/mentis status` görevleri ve denetim zincirini gösterir.
5. Süreyi ve yedeğin yaşını [runbook](runbooks/README.md) §2'ye yaz (`O-13`).

## T6 — Temiz hesapta gösterim ("Bitti" tanımı)

T5'teki yeni hesapta, boş bir ev diziniyle `tools/demo_faz1.sh`. Faz 1 iş planının "Bitti" tanımındaki madde budur.
