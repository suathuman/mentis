> MENTIS Şartnamesi v1.1 · Bölüm 12 · [Dizin](../README.md) · [Çalışma protokolü](../CLAUDE.md)

# 12. Model Router ve model/sağlayıcı dayanıklılığı

## 12.1. Dinamik yönlendirme [KARAR]

Görev zorluğu, gereken kalite, gecikme, toplam maliyet, veri hassasiyeti, mevcut sağlayıcı sağlığı, önceki gerçek görev başarıları ve özel araç yeteneklerine göre yerel/uzak, genel/uzmanlaşmış model seçimi. Model çoğaltımı gerekli olmadığı sürece yapılmaz. Düşük güven/kalite durumunda uygun güçlü modele yükselt, farklı kanıt/araç çağrısı iste veya işi durdur.

## 12.2. Model Performance Registry

Model kimliği, sabitlenebilen sürüm, izin verilen sağlayıcılar, veri işleme/bölge koşulu, görev tipleri, maliyet birimi, token kullanımı, latency, hata türleri, araç doğru çağrı oranı, kod test kalitesi, araştırma kaynak doğruluğu, geri çağırma kalitesi, tutarlılık, kullanıcı/müşteri sonuçları ve benchmark dataset sürümü tutulur. Yönetilen sağlayıcıdaki model adının değişmesinin davranış değiştirebileceği göz önüne alınır.

## 12.3. Fallback

Transient hata → sınırlandırılmış retry; rate limit → uygun bekleme; sağlayıcı kesintisi → yalnızca yetkili ve gizlilik açısından uygun alternatif; kalite regresyonu → önceki model sürümü/alternatif; gizli veriyi uygun olmayan sağlayıcıya otomatik taşıma **yasak**. Checkpoint bozulmaz. Güvenlik veya kalite eşiği tutmuyorsa task bekletilir ve neden görünür olur.

## 12.4. Maliyet/kalite optimizasyonu

Aynı işi klasik algoritmayla güvenilir çözebiliyorsak LLM kullanılmaz. İlgili benchmark/test ve gerçek toplam maliyet; başvuru modelinin ucuz token'ının daha pahalı hata veya insan düzeltmesi yaratıp yaratmadığını da ölçer. Model maliyeti girişim/proje/alan bazında Finance ve System Cost Ledger'a dağıtılır.
