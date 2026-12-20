> MENTIS Şartnamesi v1.1 · Bölüm 11 · [Dizin](../README.md) · [Çalışma protokolü](../CLAUDE.md)

# 11. Cognition, Simulator ve karar kalitesi

## 11.1. Cognition'ın amaçları [KARAR]

Kullanıcının niyet ve bağlamını anlamak, bağımsız araştırma yapmak, bilgi ve varsayımları ayırmak, yaratıcı fikir/hipotez üretmek, geçmiş hataları kullanmak, alternatif yollar ve fırsat maliyeti hesaplamak, plan kurmak, deney kararı vermek, risk ve belirsizliği raporlamak, verilen yetki içinde yürütmeyi başlatmak. Bu tek modele sabitlenmiş uzun cevap üretmek değildir.

## 11.2. Karar döngüsü

`Interpret → Retrieve Context → Generate Hypotheses → Gather & Challenge Evidence → Compare Alternatives → Simulate when justified → Check Guardian/Resource Envelope → Research More / Prototype / Experiment / Act / Pause → Verify Outcome → Learn`

Kararın etkisi yüksek, geri alınması zor veya kaynaklar çelişkiliyse bağımsız doğrulama ve karşıt hipotezler gerekir. Basit/geri alınabilir işte tek model/deterministik kod yeterli olabilir. Ajan çoğunluk oyu güvenilir kanıtın yerini tutmaz. Aynı ilk kaynağa dayanan beş ajan bağımsız değildir.

## 11.3. Simulator [KARAR + TASARIM]

Gelecek tahminine kesinlik atfedilmez; temel/iyimser/kötümser/kritik hata/alternatif yatırım senaryoları, duyarlılık analizi ve gerekiyorsa senaryo olasılıkları üretilir. Varsayımlar açık, geçmişte kalibrasyonlu ve sonuçlarla sonradan karşılaştırılır. Örnek alanlar: müşteri CAC ve yenileme, kâr marjı, nakit runway, teslimat süresi, CORE proje son tarihi, Mac bulut iş yükü, teknik risk, model kalite/maliyet dengesi.

Önce basit, ölçülebilir modeller; karmaşık Monte Carlo veya optimizasyon ancak veri ve karar değeri gerekliyse. Tahmin değişkenlerini gerçek doğrulanmış olaylardan ayrı sakla. Simülasyon asla gerçek harcama veya satış yetkisi üretmez.

## 11.4. Research-to-Execution

Araştırmanın sürdürülmesi mi yoksa prototip/pilot/uygulama mı daha iyi sorusunu risk, belirsizlik, yeni bilginin marjinal değeri, maliyet ve zaman baskısıyla çöz. Düşük riskli tersine çevrilebilir işleri hızlı sınayabilir; yüksek etkili kararda kapsamlı due diligence, downside, rezerv, başarı eşiği ve kullanıcı onayı gerekir. 'Daha fazla araştırma' da bütçe ile sınırlıdır.
