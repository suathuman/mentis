# ADR-147: Otonom mühendislik hattı, ürün hattı iskeleti ve O-3 talep deneyi hazırlığı

Durum: öneri. Kullanıcının MBS-012 §2/§4 isteğine göre yazıldı; ritmin kaydı ve canlıya alınması kullanıcı imzasıyla olur.

## Bağlam
- O-2 imzalı. Yama hattı (ADR-142) vardı, ama görevi yalnız `mentis yama oner` açıyordu. O komut kullanıcı/akıl hocası komutudur ve gizli testleri akıl hocası kurar.
- Kullanıcı kuralı: Claude Code'un başlattığı çalışma MENTIS'in bağımsız başarısı sayılmaz.
- Ürün geliştirme ve gerçek talep deneyi hazırlığı için yol yoktu.

## Karar
1. **Ritim `RTM-OTO-MUHENDISLIK`** (üreteç `oto_muhendislik`, CORE, 180 dakikada bir aşama):
   - **Aday seçimi:** Kaynak, MENTIS'in kendi B kalemidir. Kalemin odak kaydının ya da önerisinin kaynak görevi `task.create` denetim kaydında `rhythm:` aktörüyle oluşmuş olmalı; `user:cli` ve dış başlatma seçilmez. Korunan projeye ya da durdurulmuş girişime değinen kalem seçilmez.
   - **TANIM:** MENTIS sorunu, kabul ölçütünü ve en çok 8 dosyayı kendisi yazar. Kod uzunluğu, sır ve yol denetimi yapar; metin INTERNAL'a indirgeme denetiminden geçer.
   - **KABUL:** Ayrı rol (bağımsız kabul testi yazarı), yama YOKKEN 1–3 gizli test yazar. Kod denetimi: ad `test_gizli_*.py`, sözdizimi, test işlevi var, ağ/alt süreç/shutil içe aktarımı yok, boyut, ad çakışması yok. Testler `patchwork/gizli/OTO-…` altında salt-okunur saklanır, özet görev kaydına sabitlenir.
   - **YAMA:** Mevcut hat (`patchwork.task_plan`). Sağlayıcı: O-2 geçerliyse Codex; değilse Gateway'in araçsız yedeği. Gizli testler yama yazarına gitmez.
   - **SONUÇ:** Hüküm kaydedilir. "Anlamlı" yalnız gizli testler yamasız tabanda düşüp yamalı kopyada geçtiyse.
   - Yama hiçbir ağaca uygulanmaz.
   - Aynı anda tek koşu.
2. **Köken:** `autoeng.provenance` görevi açan aktörü (`task.create`), `inputs.patch.initiator` alanını ve koşu kaydını karşılaştırır. `mentis yama durum` bunu gösterir. Kullanıcının ya da Claude Code'un açtığı görev, sahte `initiator` alanı taşısa bile MENTIS başarısı sayılmaz.
3. **Ürün hattı iskeleti** (`domains/ventures/products.py`):
   - Boş iskelete yalnız `urun/` ve `tests/test_oz_*.py` yazılır.
   - Gizli kabul testleri yazara gitmez; değerlendirme yama hattının sandbox'ında yapılır.
   - Geçen sürüm `urunler/<VEN>/surum-n/` altına yazılır, `yayinlanmadi: true` işaretiyle. Girişim kartına bağ (`urun_baglari`) düşer.
   - Korunan ya da durdurulmuş girişime ürün kurulmaz.
   - Ritim ya da işçi bağlantısı henüz yok; bir sonraki adım.
4. **O-3 adımı `talep_deneyi_hazirligi`:**
   - **Açılış:** MENTIS'in etkin, korunmayan girişimi DEVAM ya da BILGI_KAZANILDI hükmü alınca bir kez açılır.
   - **Görev:** Web araştırmasıyla pazar yeri ya da açılış sayfası seçilir; birincil kaynak gerekir.
   - **Kod denetimi:**
     - bütçe CHF 0, zarar sınırı 0, süre 21 gün;
     - tek kanal, `pazar_yeri` ya da `acilis_sayfasi` (e-posta/mesaj yok);
     - kanal gerekçesinde bağlantı;
     - fiyat aralığı pozitif;
     - teklif metni offer-check'te HATA vermez;
     - kişisel veri yok.
   - **Sonuç:** Paket `talep_paketleri` içine yazılır ve C kalemi olarak "yayın onayı" kullanıcıya düşer.
   - **Kullanıcı komutu:** `mentis ventures talep-paketi <VEN> --yaz <dizin>` deney kaydını ve teklif metnini dosyaya yazar. Deneyi başlatmak ve yayımlamak kullanıcıdadır.

## Değişmeyenler
- Üretime uygulama yetkisi yok.
- Yeni sağlayıcı, harcama, dış iletişim ya da yayın yok.
- Guardian ve risk kuralları aynı.
- O-2 yalnız `patch_propose`.
