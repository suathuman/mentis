> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-137: Kota ölçümü — model çağrılarının ham kullanım dökümü

**Durum:** KARAR — 14 Kasım 2026 (kod), 15 Kasım 2026 (belge). Kullanıcı talimatı: "Claude kota optimizasyonunu güvenilir şekilde tamamla; yalnız hız için değil, kalite ve kanıt bütünlüğü korunarak."

## Bağlam
ADR-136, Claude web araştırmasının çağrı başına ~133 bin giriş belirteci harcadığını ölçtü. Bu sayı `ClaudeCli.complete` içinde şu toplamdan geliyordu: `input_tokens + cache_creation_input_tokens + cache_read_input_tokens`. Yani yeni girdi, önbellek yazma ve önbellek okuma ayrılmadan tek sayı olarak yazılıyordu.

Ayrıca WebFetch sayfa özetleri ikincil bir modelde (Haiku) işleniyor. Bu tüketim ana `usage` alanında görünmüyor, yalnız `modelUsage` içinde görünüyor. Bu nedenle hangi tüketimin kotaya ne kadar yansıdığı bilinmiyordu.

## Ölçüm (14.11.2026, gerçek kurulumda iki deneme araştırması)
| Deneme | Tur | Yeni girdi | Önbellek yazma | Önbellek okuma | Çıktı | İkincil (Haiku) girdi | API eşdeğeri | MENTIS kaydı |
|---|---|---|---|---|---|---|---|---|
| p3 (mevcut talimat) | 29 | 16 | 36.274 | 178.361 | 12.557 | 198.479 | $0,429 | 214.651 |
| p4 (kısa talimat) | 13 | — | 23.589 | 73.119 | 9.207 | 113.502 | $0,269 | ~96.700 |

Sonuçlar:
- Kaydedilen sayının %80'inden fazlası **önbellek okuması**.
- **Yeni girdi** neredeyse sıfır.
- İkincil model tüketimi ana kayıttan **büyük** ama hiç kaydedilmiyordu.
- Kayıtlı sayı, gerçek kota yükünü hem şişiriyor (önbellek okuma, tam fiyattan sayılıyor) hem eksik gösteriyor (ikincil model). Abonelik limitinin bu bileşenleri nasıl saydığı Anthropic tarafından açıklanmıyor. Bu yüzden **limit hesabı doğrulanmış değildir**.
- Kısa talimat (p4) turu ve tüketimi yaklaşık yarıya indirdi. Ancak tek çiftlik bir ölçüm, olumlu kanıtın kaçırılıp kaçırılmadığını göstermez. Talimat kısaltması bu ADR'de **yapılmadı**.

## Karar
1. `Completion`'a isteğe bağlı `usage: dict | None` alanı eklendi; varsayılanı `None`, mevcut çağıranlar etkilenmez.
2. `claude_cli.usage_breakdown(out)` aşağıdaki alanları ayrı ayrı döker:
   - `fresh_in`, `cache_write`, `cache_read`, `out`;
   - `turns`, `api_cost_usd`, `api_ms`;
   - `models`: model başına `inputTokens`, `outputTokens`, `cacheReadInputTokens`, `cacheCreationInputTokens`, `thinkingTokens`, `costUSD`.
3. Codex dökümü: `fresh_in` (= `input_tokens − cached_input_tokens`), `cache_read`, `out`, `reasoning_out`.
4. Döküm, `model.call` denetim kaydının `detail.usage` alanına yazılır. Göç yok, tablo değişmedi.
5. **Değişmeyenler:**
   - `input_tokens` ve `output_tokens` toplamları;
   - maliyet hesabı (`cost_rappen` / `carry_rappen`);
   - günlük Claude payı (`meta.claude_budget`, ADR-116) ve onun saydığı sayı;
   - Guardian izinleri.

   Ölçüm önce gelir. Pay ya da fiyat hesabını değiştirmek ayrı bir kararla yapılacak.

## Sınırlamalar
- `costUSD` ve `total_cost_usd` liste fiyatıyla API eşdeğeridir. Abonelikte gerçek ödeme değildir, kota birimi de değildir.
- `modelUsage` alanı Claude CLI'nin belgelenmemiş çıktısıdır. Biçimi değişirse döküm boş kalır; toplam sayımı yine çalışır.
- Codex `cached_input_tokens` vermezse `fresh_in` toplam girdiye eşit görünür.
- Eski çağrılarda döküm yoktur. Karşılaştırma ancak bu değişiklikten sonraki çağrılarla yapılabilir.

## Geri alma
Tek commit'tir: `git revert <commit>`. Göç ve veri biçimi değişikliği yoktur. Eski denetim kayıtlarındaki fazladan `usage` anahtarı okuyanları etkilemez.

## Açık (sonraki adımlar)
- Günlük payın önbellek okumasını ayrı ağırlıkla sayması (ölçüm biriktikten sonra, kullanıcı kararıyla).
- Talimat kısaltmasının olumlu kanıt kaçırma oranı: eşli ölçümle sınanacak.
- Jev elemesindeki yanlış negatifler: ayrı inceleme.
- Yerel model: 15.11.2026 bellek/disk olayı nedeniyle devre dışı. Yeniden değerlendirme performans, ekonomik fayda ve kaynak sınırı doğrulanınca yapılacak.

## Kapanma kanıtı
- `tests/test_kota_olcum.py`: yeni girdi, önbellek ve ikincil model ayrımı.
- Gerçek kurulumda yeni `model.call` kayıtlarında `detail.usage` görülmesi.
