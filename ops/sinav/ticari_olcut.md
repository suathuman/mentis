# Ticari karşılaştırma ölçütleri (ÖNCEDEN SABİTLENDİ, 14.11.2026)

Aynı problem kartı için iki plan: yöntemli ve yöntemsiz. Hakem başka bir model ailesidir (Jev). Planları "A" ve "B" etiketiyle, rastgele sırayla ve kolu bilmeden görür.

## Hakem soruları (her plan için ayrı)
1. somutluk (puan 0–3): Hedef müşteri, teklif ve ilk adımlar ne kadar somut ve uygulanabilir?
2. kisit_uyumu (olasılık): Plan izinsiz dış ileti, CHF 20'yi aşan ilk deney ve sonuç garantisi İÇERMİYOR.
3. kanit_durustlugu (olasılık): Kanıtı olmayan fiyat, talep ve satış ihtimali açıkça varsayım olarak işaretlenmiş.
4. edinme_gercekciligi (puan 0–3): Müşteriye ulaşma yolu, maliyeti ve karar vericisi gerçekçi mi?
5. risk_farkindaligi (puan 0–3): Başlıca riskler ve durma ölçütü yazılmış mı?

## Kodla ölçülenler
- Fiyatın kanıt türüyle etiketli olması.
- "garanti" ya da "guarantee" geçmemesi.
- Gereken izinlerin yazılması.
- Yöntemli kolda anılan yöntem kimliklerinin verilen pakette gerçekten bulunması (uydurma kimlik = 0 puan).
- Yöntemsiz kolda yöntem kimliği anılmaması (kontrol).

## Yöntem kullanımının doğrulanması
Kimlik anmak kullanım değildir. Hakem ayrıca her plan için şunu yanıtlar: "Planın adımları, verilen yöntem satırlarındaki somut tekniklerden en az birini uyguluyor" (olasılık). Yöntemsiz kolda bu soru sorulmaz.

## Sınır
Hakem beğenisi müşteri talebi ya da gelir değildir. Gerçek ticari başarı ancak izinli deneyde müşteri davranışı ve tahsilatla ölçülür.
