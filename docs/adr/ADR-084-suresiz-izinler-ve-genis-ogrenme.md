> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-084: Süresiz izinler, geniş öğrenme sınırları ve izin sınırlarının gerçekten sayılması

**Durum:** KARAR — 12 Kasım 2026. Kullanıcı talimatı: "İzinler niye bitiyor, sürekli kalsın. Niye sınır koyuyorsun; MENTIS istediği kadar araştırıp öğrenebilmeli."

## Bulgu (hata)
İzin kullanımı yalnızca eylem tablosundan sayılıyordu; model çağrıları ayrı tabloda tutulduğu için model izinlerindeki "günde en çok N çağrı" ve "toplam tutar" sınırları **fiilen uygulanmıyordu**. Kullanıcıya bildirilen "günde 15 araştırma" sınırı gerçekte yoktu (son 24 saatte 19 araştırma çağrısı yapıldı). Zarar yok: toplam harcama CHF 4,16 ve aylık kök tavan (CHF 300) her zaman uygulanıyordu. Düzeltildi; düzeltmesiz başarısız olan gerileme testi eklendi.

## Karar
1. **İzin sınırları model çağrıları için de sayılır** (günlük çağrı, tutar, eşzamanlılık).
2. **Tutar sınırı 30 günlük kayan penceredir.** Alanın adı `total_cost_chf` olarak kalır; anlamı "son 30 günde" olur. Aksi hâlde süresiz bir izin ilk tavana ulaştığında sonsuza dek dururdu.
3. **İzinler süresizdir.** Şema bir bitiş tarihi istediği için tarih 10 yıl sonrasına yazılır. Süre sınırı benim (Claude) koyduğum bir önlemdi (ADR-058: "izinler dar ve süreli"); kullanıcı bunu kaldırdı. İzin yine iptal edilebilir.
4. **Öğrenme sınırları genişler.** Günde 12 öğrenme sorusu (3'tü); sistem haftada 40 soruyu kendi müfredatına ekleyebilir (6'ydı); model izinlerinde günde 80 çağrı; 30 günde araştırma için CHF 60, diğer model izinleri için CHF 30.

## Değişmeyenler
- **Aylık toplam CHF 300** (kullanıcının kendi sayısı; I-26). Yukarıdaki sınırların toplamı bunun içindedir.
- Veri sınıfı ve sağlayıcı kuralları (I-24), dış iletişim izni (I-22), şirket adına işlem (I-25), sistemin kendi yetkisini genişletememesi (I-03).
- Öneri kuyruğu sınırı (12): bu bir harcama sınırı değil, kullanıcının karar verebilmesi içindir.

## Riskler — açık yazılması gerekenler
- Süre sınırı, özerk kipte kalan az sayıdaki korumadan biriydi: unutulmuş bir izin artık kendiliğinden kapanmaz. Kalan korumalar: günlük çağrı ve 30 günlük tutar sınırları, kök tavan, veri sınıfı, `mentis stop`.
- Araştırma kullanıcının Claude aboneliği üzerinden yapılıyor. Günde onlarca araştırma, aboneliğin kullanım sınırlarına takılabilir ve kullanıcının kendi Claude kullanımını yavaşlatabilir; plan türü doğrulanmadı (`O-29`).
- Daha çok soru daha çok öğrenme demek değildir: ilkelerin işi iyileştirdiği henüz gösterilmedi (ADR-081).
- Yeni sınır sayıları benim seçimimdir; kullanıcı "sınır olmasın" dedi. Sıfır sınır yerine geniş sınır seçtim, çünkü hatalı bir döngü sınır yokken aylık tavanın tamamını bir gecede harcayabilir.

## Kapanma kanıtı
`tests/test_G17_model.py` (sınırların sayılması), `tests/test_ogrenme.py`; izinlerin yeni sürümleri kullanıcının çalıştıracağı `tools/izin_kalici.sh` ile verilir.
