# MENTIS — Bütünleşik Mimari ve Geliştirme Şartnamesi

> **Sürüm:** 1.1 — 10 Kasım 2026 (v1.0: 3 Kasım 2026)
> **Durum:** Hedef şartname. Çalışan ürün, test edilmiş teknoloji envanteri veya gelir kanıtı değildir.
> **Kapsam:** CORE · VENTURES · EVOLUTION · Guardian · Orchestrator · Pulse · Memory · Discovery · Cognition · Capability Factory · Model Router · Runtime · Mission Control · gözlemlenebilirlik · test · yol haritası.
> **Başvuru kaynağı:** 18 Ekim–3 Kasım 2026 mimari görüşmelerinde alınan kararlar, 3 Kasım 2026 dokümantasyon kontrolleri ve 10 Kasım 2026 gözden geçirmesi.
> **Biçim:** Bölünmüş belge seti (ADR-034). v1.0'ın tek dosyası bu setle değiştirilmiştir.

## Nasıl okunur

- **Başlamak için:** [`BASLANGIC.md`](BASLANGIC.md).
- **Claude Code / geliştirme ajanı:** önce [`CLAUDE.md`](CLAUDE.md), sonra yalnızca görevin dokunduğu dosya.
- **İlk kez okuyan:** [1](docs/01-vizyon-ve-prensipler.md) → [2](docs/02-karar-envanteri.md) → [3](docs/03-sistem-sinirlari.md) → [24](docs/24-yol-haritasi.md) → [25](docs/25-acik-kararlar.md).
- **v1.0'dan ne değişti:** [`CHANGELOG.md`](CHANGELOG.md).

## Statü etiketleri

| Etiket | Anlamı |
|---|---|
| **[KARAR]** | Kullanıcıyla kesinleşmiş tercih; uygulayıcı değiştiremez. |
| **[TASARIM]** | Kararlarla uyumlu mühendislik çözümü; kanıtla iyileştirilebilir. |
| **[TASARIM — ADR-0xx]** | v1.1'de eklenen, kullanıcı onayı bekleyen öneri. |
| **[ADAY]** | İncelenecek teknoloji veya servis; seçilmiş değildir. |
| **[KULLANICI İZNİ]** | Kullanıcının açık yetkisi olmadan etkinleşmez. |
| **[DOĞRULANACAK]** | Canlı teknik, finansal, hukuki veya donanım testine bağlı. |
| **[GELECEK]** | Mevcut sürümün bağımlılığı olmayan ileri safha. |

Dokunulmaz olan: karar cümleleri (bölüm 2), değişmezler (bölüm 26) ve ticari hedef sayıları (§1.3). Kural ayrıntısı [bölüm 0](docs/00-kullanim-ve-dogruluk.md)'dadır.

## Bölümler

| § | Dosya | İçerik |
|---|---|---|
| 0 | [Kullanım ve doğruluk sınırı](docs/00-kullanim-ve-dogruluk.md) | Etiketler, öncelik sırası |
| 1 | [Vizyon ve prensipler](docs/01-vizyon-ve-prensipler.md) | Misyon, üç alan, ticari hedefler |
| 2 | [Karar envanteri](docs/02-karar-envanteri.md) | ADR-001–034 kararları, ADR-035–044 önerileri |
| 3 | [Sistem sınırları](docs/03-sistem-sinirlari.md) | Güven alanları, kanonik veri sahipleri |
| 4 | [Goal Authority](docs/04-goal-authority.md) | Hedef sözleşmesi, öncelik, dört zaman ufku |
| 5 | [Guardian](docs/05-guardian.md) | Yetki, risk, bütçe, geçitler, kimlik, anahtarlar |
| 6 | [Orchestrator ve Pulse](docs/06-orchestrator-pulse.md) | Görev yaşam döngüsü, lease, paralellik |
| 7 | [Sözleşmeler](docs/07-sozlesmeler.md) | Event, outbox, evidence, göçler |
| 8 | [Memory](docs/08-memory.md) | Hafıza katmanları, silme, arşiv |
| 9 | [Discovery](docs/09-discovery.md) | Kaynak keşfi ve araştırma |
| 10 | [Capability Factory](docs/10-capability-factory.md) | Beceri yaşam döngüsü, build/buy/reuse |
| 11 | [Cognition ve Simulator](docs/11-cognition-simulator.md) | Karar döngüsü |
| 12 | [Model Router](docs/12-model-router.md) | Yönlendirme, fallback |
| 13 | [CORE](docs/13-core.md) | Kişisel dijital zihin |
| 14 | [VENTURES](docs/14-ventures.md) | Fırsat, teklif, satış, teslimat |
| 15 | [Finance](docs/15-finance.md) | Ledger, tüzel kişi, rezerv |
| 16 | [EVOLUTION](docs/16-evolution.md) | Deney, canary, rollback |
| 17 | [Mission Control](docs/17-mission-control.md) | Arayüz, onay ekranı, Companion |
| 18 | [Computer ve Voice](docs/18-computer-voice.md) | Mac kontrolü, "Hey MENTIS" |
| 19 | [Runtime](docs/19-runtime.md) | Mac, SSD, bulut, kontrol düzlemi, yedek |
| 20 | [Observability](docs/20-observability.md) | İzleme, olay yönetimi, kill switch |
| 21 | [Teknik yığın ve repo](docs/21-teknik-yigin-ve-repo.md) | Adaylar, monorepo |
| 22 | [GitHub adayları](docs/22-github-adaylari.md) | İncelenecek depolar |
| 23 | [Test kapıları](docs/23-test-kapilari.md) | G01–G45, türler, ölçütler |
| 24 | [Yol haritası](docs/24-yol-haritasi.md) | Fazlar, ince dilimler, Faz 0 listesi |
| 25 | [Açık kararlar](docs/25-acik-kararlar.md) | O-01–O-51 |
| 26 | [Değişmezler](docs/26-degismezler.md) | I-01–I-28, bütünsel senaryolar |
| 27 | [Kaynaklar](docs/27-kaynaklar.md) | Resmî dokümantasyon bağlantıları |
| 28 | [İzlenebilirlik](docs/28-izlenebilirlik.md) | Konuşulan konu → bölüm |
| 29 | [İş emri](docs/29-is-emri.md) | Kabul beyanı |

Ek dosyalar: [Sözlük](docs/sozluk.md) · [Faz 1 iş planı](docs/faz-1-is-plani.md) · [Faz 1 senaryoları](docs/faz-1-senaryolari.md) · [Faz 2](docs/faz-2-is-plani.md) · [Faz 3](docs/faz-3-is-plani.md) · [Kaynak doğrulama kaydı](docs/kaynak-dogrulama.md) · [Tehdit modeli](docs/threat-model/README.md) · [Runbook'lar](docs/runbooks/README.md) · [Claude Code'a ilk mesaj](BASLANGIC.md).

Kararlar: [`docs/adr/`](docs/adr/README.md). Sözleşmeler (`contracts/`): `required_fields.yaml` (zorunlu alanların tek kaynağı), `schemas/` (JSON Schema), `examples/` (geçerli örnekler), `fixtures/invalid/` (reddedilmesi gerekenler), `state_machines.yaml`, `risk_rules.yaml`, `egress_matrix.yaml`.

Bölüm numaraları v1.0 ile aynıdır; metindeki "§5.5" gibi atıflar ilgili dosyada aynı başlık numarasıyla bulunur.

## Set denetimi

```bash
pip install -r tools/requirements.txt
python3 tools/check_spec.py
```

## Bu sürümde doğrulanmayanlar

- ADR-035–044 tasarım önerileri yalnızca gözden geçirmeyle sınandı; hiçbiri kodla veya testle doğrulanmadı.
- Hukuki özetlerden İsviçre ve Birleşik Krallık kuralları düzenleyici rehber sayfalarından doğrulandı; ABD kuralı ve yasa metinlerinin kendisi okunmadı.
- Neon Pilot deposu, SIMAP'in API dokümanı, Zefix, G2 ve TrustMRR sayfaları okunamadı. Tam döküm: [kaynak doğrulama kaydı](docs/kaynak-dogrulama.md).
- Mevcut aboneliklerin tutarı, sağlayıcı fiyatları ve the operating company'nin hesap durumu bilinmiyor.
- ADR-001–030 için ayrıntılı gerekçe dosyası yok.

Ayrıntı: [`docs/25-acik-kararlar.md`](docs/25-acik-kararlar.md).

## Faz 1 kodu (11 Kasım 2026)

Bu depo şartnamenin yanında Faz 1'in çalışan kodunu (Mac-tek yürüyen iskelet) ve Faz 2'nin çevrimdışı kurulabilen kısmını içerir. Durum ve sınırlar: [Faz 1 raporu](docs/faz-1-rapor.md), [Faz 2 raporu](docs/faz-2-rapor.md).

```bash
uv sync                 # ortam (.venv)
make check              # şartname denetimi + lint + Faz 1 ve Faz 2 kapı senaryoları (~2,5 dk)
make hooks              # denetimi commit kancası olarak kur
bin/mentis --help       # kullanıcı komutları
tools/demo_faz1.sh      # gerçek kimlik doğrulamayla gösterim (docs/faz-1-gosterim.md)
```

Model çağrısı, bulut, ücretli servis ve dış hesap yoktur. Uzak depoya gönderim yapılmaz.
