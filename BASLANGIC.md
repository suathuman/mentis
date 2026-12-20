# Başlangıç — Claude Code'a verilecek ilk mesaj

Bu seti boş bir klasöre aç, o klasörde Claude Code'u başlat ve aşağıdaki metni yapıştır. Mesaj yalnızca Faz 1'i yaptırır.

```text
Bu depo MENTIS şartname setidir. Önce CLAUDE.md'yi, sonra docs/faz-1-is-plani.md ve
docs/faz-1-senaryolari.md'yi oku.

Görevin yalnızca FAZ 1 (Yürüyen iskelet, Mac-tek). Faz 2 ve sonrasına ait hiçbir şey yazma.

Sırayla:
1. docs/05-guardian.md, docs/06-orchestrator-pulse.md, docs/07-sozlesmeler.md,
   docs/19-runtime.md (§19.7), docs/23-test-kapilari.md ve contracts/ klasörünü oku.
2. docs/faz-1-is-plani.md'deki 14 adım için uygulama planı çıkar: her adımda hangi
   modül, hangi teknoloji seçimi (gerekçesiyle), hangi test senaryoları. Planı bana
   göster ve onayımı bekle. Onaysız kod yazma.
3. Onaydan sonra adım adım ilerle. Her adımda: önce test, sonra kod, sonra testi
   çalıştır, sonra python3 tools/check_spec.py.
4. İlk adım depo iskeleti ve CI. İkinci adım: contracts/schemas, contracts/examples
   ve contracts/fixtures/invalid'i kod tarafında doğrulayan testler (G01).
5. Her kapı için docs/faz-1-senaryolari.md'deki senaryoları aynı kimlikle
   (ör. G02-S3) teste çevir. Bulduğun her yeni hatayı yeni senaryo olarak ekle.

Kurallar:
- ADR-035–044 başlangıç tasarımıdır; onlara göre inşa et.
- [ADAY] teknolojilerde en basit çalışan seçeneği al ve gerekçesini docs/adr/
  altına yeni ADR olarak yaz. Faz 1'de dış servis, bulut, model çağrısı ve
  ücretli API yok.
- Durum geçişleri contracts/state_machines.yaml'dan, risk kuralları
  contracts/risk_rules.yaml'dan okunur; koda elle kopyalama.
- Bir kapının senaryoları geçmeden o adıma "çalışıyor" deme.
- Her adım sonunda built / functional / reliable ayrımıyla kısa rapor ver.
- Emin olmadığın veya şartnameyle çelişen bir şey olursa dur ve sor.
```

## Sonraki oturumlar

Her oturumda tek adım ver:

```text
CLAUDE.md'yi ve docs/faz-1-is-plani.md'yi oku. Onaylı planın N. adımını yap.
Bitince kapı senaryolarını ve tools/check_spec.py'yi çalıştır, raporla.
```

## Faz 1'den önce senin yapman gerekenler

Hiçbiri Faz 1'i kilitlemez; ama ne kadar erken kapanırsa o kadar iyi. Tam liste: `docs/24-yol-haritasi.md` §24.6.

- ADR-035–044'e itirazın varsa şimdi söyle; yoksa başlangıç tasarımı olarak uygulanır.
- Faz 3'ten önce: the operating company'nin hesap ve yetki durumu (`O-30`, `O-31`).
- Faz 2'den önce: model sağlayıcılarına hangi veri sınıflarının gidebileceği (`O-17`).
