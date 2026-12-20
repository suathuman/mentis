> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-115: Tekrar tespiti — aynı kuralı söyleyen ilkeler tek kayıt sayılır

**Durum:** KARAR — 13 Kasım 2026. [Büyük geliştirme planı](../plan-2026-11-13-buyuk-gelistirme.md) adım 7 (ikinci parça). Dayanak: kullanıcı talimatı ("Birçok video aynı bilgiyi tekrar ediyorsa bunu yeni ve bağımsız kanıt gibi sayma") ve sistemin kendi önerisi (ilke bakımı: "kütüphanede tekrar var").

## Karar
1. Her ilke, kendinden eski ilkelerle karşılaştırılır. Adaylar yerel benzerlikle bulunur (ücretsiz); benzer adayı olmayan ilke model çağrılmadan "tekrar değil" diye işaretlenir.
2. Adayı olan ilke için "bu adaylardan biri aynı kuralı mı söylüyor" sorusu karar modeline sorulur (zıt öğüt aynı kural değildir). Olasılık 0,75 ve üstündeyse ilke o adayın **tekrarı** olarak kaydedilir.
3. Tekrar olan ilke işlere ayrıca verilmez; asıl ilkenin kanıt satırına "aynı kural N kayıtta daha geçiyor; M ayrı kaynak grubu" notu eklenir.
4. **Kaynak grubu:** aynı çalışmanın (aynı kanalın) bütün videoları tek gruptur; her web araştırması ayrı gruptur. Aynı anlatıcının bir şeyi on kez söylemesi tek kaynaktır. Bir kuralın farklı gruplarda geçmesi görünür kılınır ama "doğrulandı" sayılmaz.
5. Hiçbir ilke silinmez; eşleşme kaydı ayrıdır ve geri alınabilir.

## Sınırlar
- Aday bulma sözcük benzerliğine dayanır; farklı sözcüklerle söylenmiş aynı kural kaçabilir.
- Karar modelinin bu sorudaki doğruluğu ölçülmedi; ilk koşudan sonra eşleşen 20 çift elle okunacak.

**Testler:** `tests/test_tekrar.py`.
