> MENTIS Şartnamesi v1.1 · [Yol haritası](24-yol-haritasi.md) · [Dizin](../README.md) · [Çalışma protokolü](../CLAUDE.md)

# Faz 1 iş planı — Yürüyen iskelet (Mac-tek)

**Amaç:** Hiçbir "akıllı" iş yapmayan ama güvenli zemini kanıtlanmış bir çekirdek. Faz 1 bittiğinde tek bir görev baştan sona şu yolu izler: oluşturulur → planlanır → Guardian riski türetir → onay istenir → eylem geçitten geçer → kanıt kaydedilir → görev `COMPLETED` olur; arada süreç öldürülse bile kaldığı yerden sürer ve aynı eylemi iki kez yapmaz.

**Kapsam sınırı:** LLM çağrısı yok, bulut yok, ücretli servis yok, dış hesap yok. İşçi (worker) deterministik bir örnek işçidir. Model, web ve gerçek dış eylem Faz 2–3'tedir.

**Teknoloji:** §21.1'deki tercihler [ADAY]'dır. Faz 1'de her katman için en basit çalışan seçenek alınır ve gerekçesi yeni bir ADR olarak yazılır; seçim Faz 1 kapılarını geçirmek zorundadır, başka bir şeyi değil.

## Adımlar

Sıra bağımlılık sırasıdır. Her adım: önce test, sonra kod, sonra kapının senaryoları. Her kapının asgari senaryo seti [Faz 1 senaryoları](faz-1-senaryolari.md) dosyasındadır.

| # | Adım | Teslim edilen | Kapı |
|---|---|---|---|
| 1 | Depo iskeleti ve CI | §21.2 yapısı; `tools/check_spec.py` CI'da; lint/test komutu | — |
| 2 | Sözleşme doğrulama | Hazır başlangıç şemaları (`contracts/schemas/`) kod tarafında yükleniyor; `contracts/examples/` geçiyor, `contracts/fixtures/invalid/` reddediliyor; kullanılan her dilde aynı sonuç | G01 |
| 3 | Kontrol veritabanı ve göç düzeneği | Mac dahili diskte tek yerel veritabanı; sürümlü göçler; eski sürüm kaydını yeni şemada açan test | G36 |
| 4 | Pulse çekirdeği | Görev deposu, durum makinesi (`contracts/state_machines.yaml`), kuyruk, lease + fencing token, checkpoint; kill/restart test düzeneği | G02 |
| 5 | Olay outbox/inbox | Durum değişikliği ile olay aynı işlemde; dispatcher crash testi; tekrar gelen olay etkisiz | G07 |
| 6 | Guardian kaydı ve PDP | Permission değerlendirme; varsayılan red; alt görev yalnızca üst görevin alt kümesini alır | G04 |
| 7 | Tool Manifest ve risk türetme | Manifest kaydı; `contracts/risk_rules.yaml` kural tablosu; `risk_hint` düşürme denemesi etkisiz; manifestsiz araç reddi | G41 |
| 8 | Budget Governor | Kök sınır (CHF 300), hiyerarşik limitler, atomik rezervasyon; paralel yarış testi | G06 |
| 9 | Action Gateway ve Action Ledger | Eylem durum makinesi (`contracts/state_machines.yaml`); idempotency anahtarı; sahte sağlayıcıyla yanıt kaybı → `UNKNOWN` → mutabakat | G03 |
| 10 | Onay ve kimlik doğrulama | Yerel yeniden kimlik doğrulama; payload özetine bağlı, süreli, tek kullanımlık, imzalı onay | G43 |
| 11 | Anahtarlar, şifreleme, yedek | Kök ve veri anahtarları; kurtarma anahtarı; kontrol veritabanının şifreli yedeği; gerçek geri yükleme ve kurtarma tatbikatı | G35, G44 |
| 12 | Durdurma | `mentis stop` (görev/ajan/proje/araç/global); durdurma sonrası yeni eylem başlamıyor; denetim kaydı | G34 |
| 13 | Asgari 2D ekran | Görev listesi, bekleyen onaylar, sistem durumu; kaynağından kopan veri "bayat" işaretli, son teyit zamanı görünür | G31 |
| 14 | Uçtan uca gösterim | Örnek görev: yerel proje dosyasında değişiklik (R2) → onay → eylem → kanıt → `COMPLETED`; ortasında süreç öldürme ve kurtarma | tümü yeniden |

Faz 1'in kapı kümesi `docs/23-test-kapilari.md` tablosunda "İlk faz = 1" olanlardır; `tools/check_spec.py` bu tabloyla yukarıdaki listenin aynı olduğunu denetler.

## Faz 1'de bilerek yapılmayanlar

- Model çağrısı, Model Gateway, Fetch Gateway (Faz 2).
- Memory, Source Registry, Discovery (Faz 2).
- Gerçek dış eylem: e-posta, ödeme, yayın (Faz 3).
- Bulut worker, kontrol düğümü, Companion (Faz 4).
- 3D arayüz, ses (Faz 7).

## "Bitti" tanımı

- Yukarıdaki kapıların her birinin senaryo seti `tests/` altında kayıtlı ve geçiyor.
- 14. adımdaki gösterim temiz bir kullanıcı hesabında baştan sona çalışıyor.
- Rapor `built / functional / reliable` ayrımıyla yazılmış; `value_verified` Faz 1'de **iddia edilmez**.
- Seçilen her teknoloji için ADR var; açık kalan konular `docs/25`'e eklenmiş.
