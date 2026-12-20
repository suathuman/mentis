> MENTIS Şartnamesi v1.1 · Bölüm 0 · [Dizin](../README.md) · [Çalışma protokolü](../CLAUDE.md)

# 0. Belgenin kullanım kuralları ve doğruluk sınırı

Bu set önceki mimari kararları **tek hakikat kaynağında birleştiren şartnamedir**; MENTIS'in bugünden çalıştığını, kaynak depolarının incelenip test edildiğini, dış servislerde hesap açıldığını, satış yapıldığını veya belirlenmiş kâr hedeflerine ulaşıldığını iddia etmez. Her teknik unsurun statüsü açıkça ayrılmalıdır:

- **[KARAR]** Kullanıcıyla daha önce kesinleşmiş mimari veya stratejik tercih; uygulayıcılar bunları kendiliğinden değiştiremez.
- **[TASARIM]** Kararlarla uyumlu mühendislik çözümü; sözleşmelerde normatif başlangıç tasarımıdır, kanıtla iyileştirilebilir.
- **[ADAY]** Benchmark, lisans, güvenlik ve maliyet incelemesi bekleyen teknoloji veya servis; seçilmiş/kullanılıyor değildir.
- **[KULLANICI İZNİ]** Kullanıcının açık yetkisi, hesap durumu veya finansal/risk tercihi olmadan aktif edilemez.
- **[DOĞRULANACAK]** Canlı teknik, finansal, hukuki, platform veya donanım testine bağlı gerçek.
- **[GELECEK]** Mevcut sürümün bağımlılığı olmayan ileri safha.

**Etiket kapsamı (v1.1):** Dokunulmaz olan üç şeydir: (1) `docs/02-karar-envanteri.md` tablosundaki **karar cümleleri**, (2) `docs/26-degismezler.md` içindeki **değişmezler**, (3) §1.3'teki **ticari hedef sayıları**. Bir başlıktaki [KARAR] etiketi, o bölümün ilgili ADR'yi uyguladığını gösterir; bölümün geri kalan ayrıntısı, ayrıca etiketlenmedikçe [TASARIM]'dır ve kanıtla iyileştirilebilir. Şüphede ADR ve değişmez metni bağlar, bölüm metni yorumdur. "[TASARIM — ADR-0xx]" etiketli bölümler v1.1'de eklenen ve kullanıcı onayı bekleyen önerilerdir (`O-32`).

**Öncelik çatışması sırası:** hukuki/güvenlik sınırı ve geçerli Guardian politikası > açık kullanıcının korunmuş hedef ve yetkileri > mevcut sözleşme ve yükümlülükler > diğer stratejik amaçlar > optimizasyon. Bu sıra kullanıcı amacına sadık ve güvenli uygulamayı temsil eder; kişisel kararları model kendi başına uyduramaz.

**Önemli:** Yalnızca planlamada konuşulmuş bir örnek, otomatik alınmış ürün lisansı veya yetki sayılmaz. Önceki konuşmalarda 'kesin' denilen **mimari yön** ile uygulanmamış **somut sağlayıcı seçimi** ayrıdır. Resmî dokümantasyon ve kullanım koşulları entegrasyon öncesi yeniden doğrulanır.

Bu set; gereksinim izlenebilirliği, modül arayüzleri, bağımlılık planı, kabul testleri, açık meseleler ve değişiklik kayıtlarıyla birlikte değerlendirilmelidir. Kullanıcının sonraki açık kararları versiyonlu ADR ile işlenir; önceki kararlar sessizce değiştirilmez.
