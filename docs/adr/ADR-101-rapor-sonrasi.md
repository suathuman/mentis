> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-101: Rapor sonrası adım — öğrenileni doğrula, derinleştir, sisteme uygula

**Durum:** KARAR — 12 Kasım 2026. Kullanıcı talimatı (ilk çalışma raporunu okuduktan sonra): "Bu bilgilerin hepsini öğrensin, araştırıp daha da geliştirsin; sistemlerimizi geliştirmeye de odaklansın; hedeflere giden yolda bu bilgileri düzgün kullanabilsin. Her noktada MENTIS'e kendisinin nasıl yapacağını, geliştireceğini, öğreneceğini öğret."

## Karar
Bir çalışma raporu son değildir. Büyük sentez tamamlanınca sistem kendiliğinden bir adım daha atar:
1. **Kendi sorularını yazar:** rapordaki en önemli ve kanıtı en zayıf iddia ve yöntemleri bağımsız kaynaklarla doğrulamak ya da derinleştirmek için en çok sekiz araştırma sorusu. Sorular müfredata girer ve olağan öğrenme döngüsünde araştırılır (tek kaynağın iddiası → kaynaklı ilke yolu).
2. **Sistemini geliştirmeyi önerir:** en çok üç gelişim önerisi; raporun hangi bölümüne dayandığı, ölçülebilir etkisi ve ilk adımı yazılıdır. Öneriler olağan öneri kuyruğuna girer; sınırları gevşeten öneri kaydedilmez.
3. **Raporun karar kuralları işe gider:** tamamlanmış raporların "kullanım" ve "ilk adımlar" bölümleri girişim gözden geçirmesine (kurucu ve eleştirmen) ve öz değerlendirmeye kanıt olarak verilir.

## Öğrenme zinciri (bütün hâli)
kaynak → altyazı → not → ilke + yöntem → ara sentez → büyük rapor → **kendi doğrulama soruları + gelişim önerileri** → bağımsız araştırma → kaynaklı ilke → işe göre seçim → iş çıktısında kullanım izi → çakışma uyarısı → (sırada) sonuçla ölçüm.

## Sınırlar
- Rapor tek anlatıcıya dayanır; karar kuralları işe "sayıları kanıt değildir" notuyla gider.
- Öneri kuyruğu doluyken (12 açık öneri) yeni öneri kaydedilmez; kullanıcı kararı bekleyen öneriler birikmiş durumda.

**Testler:** `tests/test_study.py`.
