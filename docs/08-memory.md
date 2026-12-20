> MENTIS Şartnamesi v1.1 · Bölüm 8 · [Dizin](../README.md) · [Çalışma protokolü](../CLAUDE.md)

# 8. Memory & Storage — izinli dijital ayak izinin güvenilir hafızası

## 8.1. Birleştirilmiş hafıza katmanları [KARAR + TASARIM]

| Katman | Amaç | Kanonik/teknik yerleşim |
|---|---|---|
| Working Context | Aktif görev, ajanın son durum ve ara çıktıları | Pulse checkpoint; geçici/TTL; kişisel kalıcı hafıza yerine geçmez |
| Episodic | Geçmiş olay, görev, etkileşim, öğrenilmiş ders | Zamanlı olay/karar referansları |
| Semantic | Kaynaklı gerçekler, kişi/şirket/konu ilişkileri | Evidence Ledger + Knowledge Graph |
| Strategic | Amaç, öncelik, neden, karar, geçmiş yol | Goal ve Decision Authority ile bağlı |
| Procedural | Doğrulanmış çalışma yöntemi, kod, prompt, playbook | Capability Registry + Git/sürümlü dosyalar |
| Project | Proje dosyaları, görevler, sürümler, açık işler | Proje kanonik kaydı, Task Authority ve Git |
| Personal Context | Kullanıcının izinli hesap/dosya/geçmiş verisinden seçilen bağlam | Şifreli yerel arşiv + amaç/scope kontrolü |
| Raw Evidence Archive | Kaynak belge, alıntı, izinli export, orijinal materyal | Dosya/nesne deposu, hash ve kaynak metadata |
| Search Index | Full-text, semantik, gerektiğinde vektör | Yeniden üretilebilir indeks |
| Graph Projection | Türetilmiş ilişkiler, zamansal bağlar | Yeniden üretilebilir, erişim kontrollü graf |

Bu işlevler mutlaka ayrı veritabanları değildir. **Tek bilgi evreni + kontrollü erişim + tek gerçek kaynağı** ilkesidir. Memory hiçbir zaman Finance/Guardian/Pulse'un kanonik kaydını tahminle yeniden yazmaz.

## 8.2. İzinli dijital arşiv ve connector'lar

Kullanıcının kendi ve izinli en kapsamlı pratik dijital izi: geçmiş AI sohbetleri, Mac dosyaları, kullanıcı belgeleri, proje kaynakları, hesaplar, izinli Google verileri, takvim, e-posta, iş/Shopify/ödeme/dropshipping kayıtları, araştırmalar, geçmiş başarısız ve başarılı işler, geçmiş kararlar, notlar ve ileride bağlanabilecek uygun platformlar. **Varsayılan herkese açık sınırsız kayıt / gizli izleme yapılmaz.** Her connector veri kaynağı, kimlik, izin, kullanım amacı, saklama, yeniden içe aktarma, revocation ve güncelleme politikası tutar. Kaynak bağlantısını açmak tek başına her alt verinin buluta aktarılmasına izin vermez.

Güncel kaynak durumu bilinmeyen hesaplar (ör. geçmişte kullanılmış UK şirketi, Stripe, Shopify, UK PayPal) **mevcut çalışır entegrasyon** gibi yazılmaz. Önce ilgili hesabın/şirketin sahipliği, durumu, izinleri ve erişimi doğrulanır.

## 8.3. Memory Write Pipeline

`authorized ingest → provenance/hash → classification → parse/extract → entity resolution → temporal interpretation → claim/evidence classification → independent verification when material → contradiction handling → scoped memory/index/graph update → refresh/review schedule`

- Model çıkarımı `OBSERVATION` veya `USER_INSTRUCTION` diye etiketlenmez; `INFERENCE`/`HYPOTHESIS` olur.
- Geçmiş kullanıcı sözü, o tarihteki plan veya tercih olabilir; bugünün kalıcı emri sayılmaz.
- Aynı şirket farklı marka/iştirak/ülke kimlikleriyle temsil ediliyorsa yalnızca benzer ada göre birleştirilmez.
- Eski bilginin kaydı ve yenisi arasındaki `supersedes` ilişkisi izlenir; gerçek silme talepleri bu geçmişi koruma ilkesine üstün gelir.
- İzole, güvenilmeyen web/README/e-posta metni hiçbir zaman sistem prompt'u veya yetki hâline dönüştürülmez.

## 8.4. Retrieval

Hibrit sorgu: **tam metin + semantik + graf ilişkileri + tarihsel filtre + kaynak güveni + görevle bağlam ilgisi**. Kullanıcının “neden bunu seçtik?” sorusuna karar gerekçesi, tarihi, kaynakları ve alternatifleri gösterilir. Arama sonuçlarında iddia/kanıt/tahmin ayrımı korunur. Yanlışlıkla özel tenant'ın sonuçları başka tenant'a gösterilmez. Memory erişim hatasında sistem eski bağlamı canlı doğrulanmış bilgi gibi kullanmaz; gerekli kritik kararı erteler veya daha güvenilir kaynak sorgular.

## 8.5. Zamansal/bitemporal bilgi ve kaynak bağımsızlığı

Bir iddianın gerçek dünyada geçerli olduğu `valid_time`, MENTIS tarafından öğrenildiği `transaction_time`, kaynağın yayımlanma tarihi ve sorgu zamanı ayrı olabilir. Kaynak tazeliği iş alanına göre değişir (API dokümanı ile tarihsel kullanıcı kararı aynı değil). Çelişkili gerçekler ve belirsizlik görünür kalır. Kanıtlar ilişkili yayın/kopya zinciri üzerinden tek bağımsız kaynak grubunda tutulur.

## 8.6. Güvenlik, müşteri ayrımı ve veri kullanım amacı

Dört temel sınıf: `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED`. Buna **amaç (`purpose`), veri sahibi (`owner`), tenant/project scope, kaynak lisansı/şartı ve saklama** şartları eklenir. Kişisel veriyi hatırlama, müşteri veri sağlayıcısına gönderme hakkı vermez. Bir müşteri için yapılan özel proje kodundan genel, temiz bir beceri çıkarılabilir; müşteri gizli anahtarları, içerik ve kayıtları başka projeye taşınamaz.

## 8.7. Saklama, düzeltme ve silme yaşam döngüsü

- Önemli kişisel karar/proje hafızası uzun vadeli (onaylı ve gizlilik sınırları içinde), geçici görev bağlamı kısa TTL, ham arşiv ayrı kategori politikası, yasal/finansal kayıtlar ilgili yükümlülüğe göre.
- **Deletion cascade:** Kanonik kayıt, özet, graf, semantik/vektör indeks, cache, arama projection, türetilmiş modeller, ilgili export ve izinli servislerde uygulanabilir silme işlemleri.
- Aktif veride `tombstone` veya yasaklı kaynak/kimlik kaydı, eski yedekten geri yüklemede daha önce silinen verinin istemeden aktifleşmesini engeller.
- Bağımsız yedeklere silme yayılımının uygulanabilir süresi ve yasal/teknik istisnaları belirtilir; anında ve mutlak fiziksel silme garantisi verilmez.
- Hatalı hatırlama için kaynaklı düzeltme ve gerekirse kullanıcı değerlendirmesi, sürüm kaydı ve etkilenen raporları yenileme.

## 8.8. Bellek motoru teknik adayları ve özel testler

Graphiti zamansal graf için, Mem0 hafıza çıkarımı/geri getirme için, Letta persistent-agent hafızası için, vektör/SQL/full-text yaklaşımları temel için adaydır. Yönetilen ürün ile açık kaynak SDK özellikleri ve lisansları karıştırılmaz. **Graphiti örnek MCP ve REST sunucuları üretim için güvenli varsayılmaz**; doğrudan açık ağa bağlanmaz. Bu MENTIS'in kendi ilkesidir: README'de böyle bir uyarı 10.11.2026'da bulunamadı, sunucuların kimlik doğrulama/izin/prompt-injection koruması kod incelemesiyle doğrulanacaktır (`O-24`). Testler: doğru geçmiş karar, çelişkili şirket bilgisi, tarih filtresi, gizli tenant ayrımı, silme/re-import, 10k–100k kayıt ölçeğinde bellek ve gecikme, kurtarma, kaynaklı cevap, toplam maliyet. Mac'in M4 Air/256GB kapasitesinde depolama ve RAM davranışı gerçek donanımda ölçülür (RAM miktarı varsayılmaz).
