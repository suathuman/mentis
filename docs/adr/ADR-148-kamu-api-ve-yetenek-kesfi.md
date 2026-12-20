# ADR-148 — Salt-okuma kamu API aracı ve MCP Registry'den yetenek keşfi

**Durum:** ÖNERİ (v20c, adim/v20c). Canlıya geçiş ve imzalar kullanıcıda.

## Bağlam
MBS-012 §3 şunları istiyor:
- ücretsiz, yüksek değerli entegrasyonların paralel ilerlemesi (OSV, TED, USAspending, Frankfurter);
- MCP Registry'nin salt kayıt okumanın ötesinde, MENTIS'in kendi ihtiyacına araç bulmasına hizmet etmesi.

Fetch Gateway yalnız GET yapar. Gövdeli istek Action Gateway'den geçmelidir (CLAUDE.md §5). OSV, TED ve USAspending sorguyu POST gövdesiyle alır.

## Karar
1. **`api.read_query` aracı**
   - Manifest: READ, external, REVERSIBLE, PUBLIC, CHF 0, risk tabanı R1. Riski Guardian türetir:
     - dış hedef → en az R3;
     - ilk kez kullanılan uç nokta → bir kez onay.

     Kurallar gevşetilmedi.
   - Uç nokta izin listesi kodda sabit (`kernel/capability_factory/public_api.py`): kimlik → https alan adı + tam yol + JSON şeması. İzin dosyası (`PERM-VENTURES-API-OKUMA`) hedefleri tek tek sayar; joker yok.
   - Kimlik bilgisi, çerez ve özel başlık gönderilmez.
   - Kişisel veri ya da kimlik bilgisi kalıbı içeren gövde gönderilmez.
   - Yönlendirme izlenmez. Sınırlar 2 MB ve 20 sn. Sonuç güvenilmeyen veridir.
2. **Frankfurter:** Fetch kaynağı (`SRC-FRANKFURTER`, yalnız `/v2/rates`) olarak eklendi. Ticari kullanım serbest, anahtarsız.
3. **Jina Reader: ENGELLENDİ**, iki nedenle:
   - koşullara göre API erişimi anahtarla veriliyor; anahtarsız ticari kullanım açık değil;
   - vekil okuyucu, kaynak izin listesini fiilen atlar.

   Bu bir eleme değildir; koşul doğrulanınca yeniden değerlendirilir.
4. **Yetenek keşfi** (`domains/core/capability_discovery.py`, ritimler `RTM-YETENEK-KESFI` / `RTM-YETENEK-ISLE`):
   - **İhtiyaç** yalnız yönlendiricinin `model_okuma` kararlarından gelir, yani doğrulama için araç bulunamayan iddialardan. İhtiyaç yoksa görev açılmaz.
   - **Arama terimi** kamuya açık iki parçadan türetilir: iddia türü ve alan adının ana etiketi.
   - **Erişim:** Registry yalnız imzalı `SRC-MCP-REGISTRY` üzerinden GET ile okunur.
   - **Puanlama** kodla yapılır: bakım (durum, son güncelleme, en son sürüm), kimlik gereksinimi, veri çıkışı, depo. Lisans ve "free" iddiası registry'de doğrulanmış alan değildir; `[DOĞRULANACAK]` kalır.
   - **Kayıt:** Adaylar `meta.yetenek_adaylari` içine `DEGERLENDIRILDI` durumuyla yazılır.
   - **Bağdaştırıcı:** Yalnız anahtarsız, etkin, son 180 günde güncellenmiş, uzak (kurulum gerektirmeyen) adaylar için **plan** olarak önerilir. Paket kurulmaz, uzak sunucu çağrılmaz.
5. **İmza:** Yeni imza gerektiren her şey tek bir yeniden çalıştırılabilir pakette (`~/Mentis/imza-paketi-2/imzala.sh`).

## Değerlendirilen alternatifler
- **Fetch Gateway'e POST eklemek:** Reddedildi. Fetch "yalnız GET, gövde yok" değişmezini bozar.
- **Registry paketlerini kurup denemek:** Reddedildi. Tedarik zinciri riski var ve kullanıcı onayı yok.
- **Jina'yı anahtarlı kullanmak:** Yeni hesap ve olası ücret gerektirir; onaylanmadı.

## Sonuçlar
- **Yetenek ihtiyacı kendi yönlendirme kayıtlarından:** Yönlendiricinin araç bulamadığı iddialar artık ölçülüyor ve araç keşfine dönüşüyor. Yetenek ihtiyacını MENTIS kendi kayıtlarından çıkarıyor; Claude Code ihtiyaç uydurmuyor.
- **OSV ile bağımlılık denetimi:** OSV imzalanınca MENTIS kendi bağımlılık açığı denetimini Claude Code olmadan yapabilir. Bunun için bir görev planı gerekir; o plan sonraki dilimde.
- **TED ve USAspending ile kanıt:** TED ve USAspending gerçekleşmiş sözleşme kanıtı sağlar. Bu, kanıt türlerinde `gerceklesmis_sozlesme` merdiven basamağıdır.

## Kapanma kanıtı
- **Testler:** `tests/test_kamu_api.py` ve `tests/test_yetenek_kesfi.py`. AUTONOMOUS kipte şu davranışlar sınanıyor:
  - ilk kullanım R4 ve tek onay;
  - sonraki kullanım R3 ve izin kapsamında;
  - kapsam dışı uç nokta DENY.
- **Canlı duman:** 19.11'de yalnız curl ile, MENTIS dışında yapıldı. Dört uç nokta da HTTP 200 döndü.
