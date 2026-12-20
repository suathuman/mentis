# ADR-142 — Yama önerisi hattı: MENTIS kendi deposu için yama önerir, uygulamaz

**Durum:** KABUL (kullanıcı, MBS-006 §2, 18.11.2026: izole yama önerisi ve otonom mühendislik mimarisi; canlı çekirdeğin kendiliğinden değiştirilmesi, Guardian'ın gevşetilmesi ve yeni yetki bu kabule dahil değil). Altyapıyı Claude Code hazırladı; çözüm kodu yazılmadı.
**İlgili:** ADR-066 (teslimat hattı, gizli kabul), ADR-088 (öz değişim hattı), ADR-089 (MENTIS kurar, akıl hocası sınar), ADR-117/122 (Codex kafesi), ADR-139 (pay muhasebesi).

## Bağlam
- MENTIS'in kendi kodunu geliştirmesinin önünde iki eksik vardı (MBS-004, kodda doğrulandı): (1) kod üreten model depoyu göremiyordu — Codex boş bir geçici dizinde, komut çalıştıramayan bir kafeste koşuyor; (2) "yama öner → yalıtılmış ortamda sına → kabule sun" görev türü yoktu.
- Öz değişim hattı `kernel/` ve `tests/`'i korur. Bu koruma doğrudur ve kalır.

## Karar (önerilen)
1. **Depoya erişim, dosya sistemi erişimi değildir.** Model dosya okumaz; deterministik kod bağlamı hazırlar (`domains/evolution/patchwork.py`):
   - Anlık kopya: yalnız Git'te izlenen dosyalar (`git archive`), salt-okunur. Teşhis ya da çözüm içerebilecek notlar (`docs/notlar/`, `ilerleme/`, plan belgeleri, `CLAUDE.md`) girmez. Sır taraması bulgu verirse kopya silinir ve kullanılmaz.
   - Model önce dosya dizininden (yol + üst düzey tanım adları) en çok 8 dosya seçer; içerikleri bütçe sınırında veriye konur.
2. **Yama biçimi:** yeni dosyalar teslimat hattının paket biçiminde (`# dosya: <yol>` + tam hâl); mevcut dosyalar ara/değiştir bloğuyla (`# değiştir: <yol>`, ARA metni dosyada tam bir kez geçmeli). Gerekçe: `kernel/rhythm.py` ~55 bin karakter; tam dosya Codex'in 8000 belirteçlik çıkış sınırına sığmaz. İzinli hedefler `kernel/`, `domains/`, `workers/`, `apps/`, `tools/`; model yalnız yeni `tests/test_oz_*.py` ekleyebilir. Mevcut testler, conftest, sözleşmeler, göçler ve proje ayarları değiştirilemez.
3. **Değerlendirme:** teslimat hattının sandbox'ı (ağsız; MENTIS ev dizini, kullanıcı klasörleri ve SSD okunamaz; yalnız çalışma dizinine yazılır; önce kanarya). Sırayla modelin testleri, görünür ilgili testler, modelin hiç görmediği bağımsız kabul testleri. Aynı set yamasız kopyada da koşar (taban ve süre karşılaştırması).
4. **Gizli test sızmaz:** gizli testler, çıktısı modele dönen bütün takımlar (modelin testleri, görünür testler) bittikten sonra çalışma dizinine konur. Aday kod ev klasörünün tamamını (yalnız Python ortamına giden yol açık), `/private/tmp` ve `/Volumes`'ı okuyamaz: ana ağaç, worktree'lerdeki teşhis notları, gizli testin kopyaları, `~/.ssh` ve `~/.codex` kapalı (gerçek kopyada sınandı). başarısız denemede modele yalnız "N geçti, M kaldı" gider (kaynak satırı, test adı ve hata mesajı gitmez). Teslimat hattındaki (ADR-066) geri bildirimden daha sıkıdır, çünkü pytest başarısız testin kaynak satırını basar (testte yakalandı).
5. **Sonuç yalnız öneridir.** Hiçbir yere uygulanmaz. Kabul kullanıcı onayıyla olağan birleştirme yolundan; geri dönüş `git revert`. Canlı kodu kendiliğinden değiştirme yetkisi yoktur.
6. **Model çağrısı Model Gateway'den geçer** (veri sınıfı INTERNAL; Codex INTERNAL alabilir). Pay muhasebesi dışında çağrı yapılmaz.

## Kanıt (17.11.2026)
- `tests/test_patchwork.py` (7 test, sahte modelle): ara/değiştir biçimi (tam bir kez, belirsizlikte ret); model testleri koşarken gizli testin yokluğu ve özel klasörün okunamaması; anlık kopya kapsamı ve salt-okunurluk; sır taraması (gerçek biçimli anahtar yakalanır, test fikstürü değil); kapsam kapısı; zincirin tamamı (kapsam reddi → yanlış yama gizli testte kalır → doğru yama öneri olur; gizli testin metni ve adı ve teşhis notu modele gitmez; kaynak depo değişmez); aday kodun MENTIS ev dizinini okuyamaması.
- Gerçek pilotun çevrimdışı tabanı: v9 kopyası 618 dosya, 13 dosya dışlandı, sır taraması temiz, teşhis izi yok. Gizli kabul: 1 geçti, 1 kaldı (K2). Görünür `tests/test_rhythm.py`: 19 geçti; alt süreç başlatan 1 test sandbox içinde koşamadığı için dışarıda.

## Kabul ölçütü
- Ölçüt modele sözle verilir; teşhis verilmez (ADR-089: akıl hocası şartname ve gizli test yazar). Pilot için ölçüt `pilot-1.json`'da. Gizli test değişmedi (SHA `ae774c12…`).

## Açık kalan
- Görev türünün MENTIS'e bağlanması (işçi adımı + kontrol süreci yöntemi) yapılmadı; hat bugün yalnız modül olarak çalışıyor.
- Gerçek model çalıştırması: canlıya geçişten sonra (ADR-139 muhasebesi). Bağlam bütçesi: `kernel/rhythm.py` tek başına ~55 bin karakter; 8 dosyalık bağlam ~150 bin karakterle sınırlı `[DOĞRULANACAK: Codex bağlam penceresinde yeterli mi]`.
- Görünür testlerin seçimi şimdilik elle; bağımlılık analiziyle otomatikleşmeli.

## MBS-006 eki — görev sistemine bağlantı (18.11.2026, Claude Code)
- **Görev:** `TASK-YAMA-*`, tek plan adımı `patch_propose`. İşçi yalnız RPC ile konuşur: `patch.prepare` (anlık kopya + yamasız taban + sınıf düşürme ön denetimi) → model (dosya seçimi) → `patch.context` → model (yama) → `patch.verify` (sandbox), en çok N deneme. Her model çağrısı Model Gateway'den geçer (ADR-139 pay denetimi); pay doluysa görev bekler.
- **Gizli testler** MENTIS ev dizininde (`patchwork/gizli/<ad>/`), görev kaydında yalnız adı ve SHA-256 özeti; özet tutmazsa değerlendirme kurulmaz ve görev başarısız olur (model çağrısı açılmaz). Modele ve işçiye gizli testin metni, adı ya da çıktısı gitmez; yalnız "N geçti, M kaldı".
- **Sorun metni** MENTIS'in kendi yardım isteğinden kelimesi kelimesine; akıl hocasının kabul ölçütü ayrı, kayıtlı bir alandır (`criterion`, ADR-089). Metin INTERNAL'a inmeden önce kişisel veri, kullanıcının özel adları ve proje etiketleri denetlenir (`patch.declassify` denetim kaydı).
- **Yalıtım:** aday kod ve açtığı alt süreçler ağsız; ev klasörü, `/Volumes`, `/private/tmp` okunamaz; yalnız geçici çalışma dizinine yazar; CPU süresi, tek dosya boyutu (256 MiB) ve açık dosya sınırı alt süreçlere de uygulanır. Süreç SAYISI sınırı macOS'ta kullanıcı geneli olduğu için konmaz (canlı MENTIS'i etkilerdi).
- **Sonuç:** geçen yama `patchwork/is/<görev>/oneri.diff` + `teshis.md` olarak yazılır; hiçbir ağaca uygulanmaz. Son sonuç yardım isteğinin kaydına yazılır ve öz değerlendirme kanıtında "kendi yama denemen" satırı olarak görünür.
- **Başlatma:** `mentis yama gizli <ad> <test_*.py>` (akıl hocası), `mentis yama oner --yardim N --gizli <ad> --sha <özet> [--olcut ...] [--gorunur "..."]`, `mentis yama durum <görev>`. CLI'dan açılan görev akıl hocası başlatmasıdır; MENTIS'in kendiliğinden başlattığı iş sayılmaz.

