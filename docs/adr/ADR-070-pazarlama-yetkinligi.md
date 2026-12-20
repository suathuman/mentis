> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-070: Pazarlama yetkinliği — tek kaynaklı bilgi tabanı, kanıt düzeyi, teklif denetimi

**Durum:** KARAR — kullanıcı talimatı, 11 Kasım 2026: "MENTIS her konuda kendini sürekli geliştirsin, özellikle pazarlamada; her iş modelinin altında pazarlama yatıyor; temellerine, yapılarına, işleyişine ve nöropazarlamaya hâkim olsun ve iyi kullansın."

## Karar
1. **Bilgi tabanı.** `ops/bilgi/pazarlama.yaml` pazarlama bilgisinin tek kaynağıdır. Her ilke: ne olduğu, MENTIS'in bir teklifte nasıl uygulayacağı, **kanıt düzeyi** (`GUCLU`, `ORTA`, `TARTISMALI`, `CURUTULMUS`, `CERCEVE`, `KURAL`), kaynağı ve etik sınırı. İlk sürüm 52 ilke, 11 alan: temel, konumlandırma, teklif, fiyat, mesaj, davranış, nöro, kanal, araştırma, ölçüm, etik.
2. **Dürüst nöropazarlama.** Sistem ölçüm yapamaz (EEG, fMRI, göz izleme yok); alanın yayımlanmış bulgularını ilke olarak kullanır. Çürütülmüş ya da yinelenemeyen iddialar ("sürüngen beyin", "satın alma düğmesi", "kararların %95'i bilinçaltı", bilinçaltı reklam, davranışsal hazırlama) tabanda **kullanılmaz** işaretiyle durur: sistemin neyi kullanmayacağını da bilmesi gerekir.
3. **Kullanım.** Görevler ilkeleri kanıt olarak alır (`knowledge.bundle`; `PUBLIC`, veri bloğu, talimat değil). Hızlı komutta dördüncü adım türü: `pazarlama_bilgisi`. Üretilen metin kullandığı ilkenin kimliğini ve kanıt düzeyini yazar.
4. **Denetim.** `mentis ventures offer-check <dosya>`: yasak iddia (vaat, sahte aciliyet, çürütülmüş model, kanıtsız oran) `HATA`; eksik teklif bileşeni `UYARI`.
5. **Etik sınır değişmez.** İkna teknikleri alıcıyı yanıltmak için kullanılmaz: sahte kıtlık, sahte yorum, gizli maliyet, gelir garantisi, izinsiz ileti, kırılgan kişiyi hedefleme yok (`PZ-ETK-01`, I-22, `no_guaranteed_income_claims`).

## Sınırlar — abartmamak için
- "Kusursuz hâkimiyet" ölçülebilir bir durum değildir. Ölçülebilen: (a) ilkelerin doğru ve kaynaklı olması, (b) çıktının kurallara uyması, (c) gerçek alıcıların tepkisi. Bugün yalnızca (b) kısmen ölçülüyor.
- Kaynak adları bellekten yazıldı; künyeler ve hukuk maddeleri okunarak doğrulanmadı (`[DOĞRULANACAK]`). Kanıt düzeyleri yazarın değerlendirmesidir.
- Denetçi sözcük eşleştirmesidir; ikna gücünü ya da doğruluğu ölçmez.
- Pazarlamanın gerçek ölçüsü yanıt ve ödeme oranıdır (`value_verified`). Gönderim kanalı olmadığı için bu ölçüm yapılamıyor.

## Sürekli gelişme nasıl işleyecek (sıradaki adımlar)
1. Bilgi tabanı sürümlüdür; her değişiklik kaynak ve gerekçeyle yapılır.
2. EVOLUTION ölçüm seti `pazarlama-v1`: aynı teklif işini bilgi tabanıyla ve onsuz yaptırıp kör puanlama (karar kuralı koşudan önce kayıtlı).
3. Kaynakların doğrulanması: künyeler ve hukuk metinleri Fetch Gateway üzerinden okunup kaynak kaydına bağlanır.
4. Gönderim kanalı açıldığında: her ilke gerçek deneyle (yanıt oranı) sınanır; işlemeyen ilkenin düzeyi düşürülür.

## Kapanma kanıtı
`tests/test_marketing.py`; gerçek kurulumda bilgi tabanını kullanan bir emir ve mevcut teklif taslaklarının taraması: [değerlendirme](../hedef-degerlendirme.md).
