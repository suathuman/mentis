# MENTIS — çalışma protokolü

Bu dosya kısa ve bağlayıcıdır. Ayrıntı `docs/` altındadır; setin tamamını her oturumda okuma, yalnızca görevin dokunduğu dosyayı aç.

## MENTIS nedir

Kullanıcıya ait kişisel dijital zihin: izinli bağlamı kaynaklı hatırlar, araştırır, planlar, kod yazar, izinli işleri yürütür, sonuçlardan öğrenir. Üç eşit alan: **CORE** (kişisel hedef ve projeler), **VENTURES** (doğrulanmış faaliyet kârı), **EVOLUTION** (ölçülmüş iyileşme). Hepsinin üstünde **Guardian** (yetki) ve **kanıt** (tamamlanma beyanla değil kanıtla) durur.

Bu set bir hedef şartnamedir; çalışan ürün değildir.

## Dokunulmazlar

1. `docs/02-karar-envanteri.md` tablosundaki karar cümleleri (ADR-001–034).
2. `docs/26-degismezler.md` içindeki değişmezler (I-01–I-28).
3. Ticari hedef sayıları: 90. gün CHF 2.000, 180. gün CHF 5.000 aylık faaliyet kârı; aylık toplam harcama en fazla CHF 300, her şey dahil.

Bunlarla çelişen bir şey gerekiyorsa değiştirme; `docs/25-acik-kararlar.md`'ye açık karar veya `docs/adr/`'ye ADR önerisi yaz ve kullanıcıya sor.

Bölümlerdeki geri kalan ayrıntı [TASARIM]'dır: kanıtla iyileştirilebilir. ADR-035–044 kullanıcı onayı bekleyen önerilerdir.

## Her görevde

1. Görevi bir hedefe ve bir kabul testine bağla.
2. İlgili modül dosyasını ve dokunduğu sözleşmeyi oku. Başka modülün kanonik kaydına doğrudan yazma (`docs/03`, §3.3).
3. Sözleşme değişecekse önce `contracts/`'ı değiştir, sonra `python3 tools/check_spec.py` çalıştır. Geçmeden kod yazma.
4. İzole branch/worktree'de çalış. Özel arşivi, API anahtarını ve müşteri verisini prompt'a, log'a ve Git'e alma.
5. Dış etkisi olan her şey (ağ, para, mesaj, yayın, silme) bir geçitten geçer: Action, Model veya Fetch Gateway. Geçidi atlayan kod mimari hatadır.
6. Riski sen belirleme; Guardian türetir. Manifesti olmayan aracı çağırma.
7. Harcama, dış iletişim, sözleşme, üretim değişikliği: önce Guardian kapsamını ve kullanıcı onayını kontrol et.
8. Test geçmediyse veya sonuç belirsizse `DONE` deme; `blocked` ya da `partial` de ve hata çıktısını ver.
9. Raporda dört kademeyi ayır: `built` → `functional` → `reliable` → `value_verified`. "Çalışıyor" ile "para kazandırıyor" ayrı şeylerdir.
10. Hata yaptıysan gizleme: bağımsız test, sürümlü geri dönüş ve olay kaydı (`docs/20`, §20.3).
11. Doğrulamadığın şeyi doğrulanmış gibi yazma. Sayı, fiyat, lisans, hukuki kural uydurma; `[DOĞRULANACAK]` olarak işaretle.

## Nereye bakmalı

| İş | Dosya |
|---|---|
| Şu an hangi fazdayız, sırada ne var | `docs/24-yol-haritasi.md`, `docs/faz-1-is-plani.md`, `docs/faz-2-is-plani.md`, `docs/faz-3-is-plani.md` |
| Bir tehdit hangi kontrolle karşılanıyor | `docs/threat-model/README.md` |
| Faz 1'den önce kapanması gerekenler | `docs/24-yol-haritasi.md` §24.6, `docs/25-acik-kararlar.md` |
| Yetki, onay, risk, bütçe, geçitler, anahtarlar | `docs/05-guardian.md` |
| Görev durumu, kuyruk, lease, checkpoint | `docs/06-orchestrator-pulse.md` |
| Sözleşme alanları, şemalar, örnekler | `contracts/required_fields.yaml`, `contracts/schemas/`, `contracts/examples/`, `contracts/fixtures/invalid/` |
| İzinli durum geçişleri | `contracts/state_machines.yaml` |
| Risk kuralları, veri çıkış matrisi | `contracts/risk_rules.yaml`, `contracts/egress_matrix.yaml` |
| Bir kapının test senaryoları | `docs/faz-1-senaryolari.md` |
| Bir terimin anlamı | `docs/sozluk.md` |
| Bir dış kaynağın doğrulanıp doğrulanmadığı | `docs/kaynak-dogrulama.md` |
| Olay, kanıt, outbox | `docs/07-sozlesmeler.md` |
| Hafıza, silme, arşiv | `docs/08-memory.md` |
| Kaynak keşfi, araştırma sınırı | `docs/09-discovery.md` |
| Yeni araç, depo, beceri alma | `docs/10-capability-factory.md`, `docs/22-github-adaylari.md` |
| CORE iş akışı | `docs/13-core.md` |
| Fırsat, teklif, satış, teslimat | `docs/14-ventures.md` |
| Fatura, tahsilat, kâr, tüzel kişi | `docs/15-finance.md` |
| Deney, canary, rollback | `docs/16-evolution.md` |
| Arayüz, onay ekranı, Companion | `docs/17-mission-control.md` |
| Mac, SSD, bulut, kontrol düzlemi | `docs/19-runtime.md` |
| Repo yapısı ve yığın adayları | `docs/21-teknik-yigin-ve-repo.md` |
| Bir özelliğin "bitti" sayılma ölçütü | `docs/23-test-kapilari.md` |

## Kapsam baskısı

Zaman kutusu aşılırsa `docs/24` §24.5'teki sırayla kıs. Güvenlik kapıları (`SIFIR-İHLAL`) hiçbir zaman kısılmaz.

## Set denetimi

```bash
uv sync                                  # ortam: .venv (PyYAML, jsonschema, test araçları)
.venv/bin/python tools/check_spec.py     # yalnızca şartname denetimi
make check                               # şartname denetimi + lint + Faz 1 kapı senaryoları
```

Sözleşme örneklerini, bağlantıları ve kapı–faz–değişmez eşlemesini denetler. Hata varken değişiklik birleştirilmez.
