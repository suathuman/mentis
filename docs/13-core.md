> MENTIS Şartnamesi v1.1 · Bölüm 13 · [Dizin](../README.md) · [Çalışma protokolü](../CLAUDE.md)

# 13. CORE — kişisel dijital zihin ve proaktif yürütme

## 13.1. CORE'un amacı [KARAR]

Kullanıcıyı tanıyan, izinli geçmiş bağlamını kullanan, kişisel hedef ve projelere gerçek ilerleme sağlayan, mümkün oldukça bağımsız araştıran, görev gerçekleştiren, zaman/araçlarını yöneten ve faydasını öğrenen dijital zihin. CORE yalnızca VENTURES'a destek servisi veya sohbet cevaplayıcısı değildir. Kişisel projeler, öğrenme, teknoloji, düzenleme, zaman planlama, karar ve yaratıcı fikirler dâhil geniş, kullanıcının kendisinin belirlediği alanlarda çalışabilir.

## 13.2. CORE varlık modeli

`PersonalGoal`, `GoalMilestone`, `Project`, `Task`, `Routine`, `UserPreference`, `UserDecision`, `PersonalContextClaim`, `Resource`, `CalendarLink`, `DocumentLink`, `Outcome`, `Feedback`, `ProactiveSuggestion`, `AuthorizationScope`, `Reminder/NotificationPolicy`. Geçmiş kararların zaman ve kaynakları saklanır. Kullanıcının söylediği geçici bir plan, geri alınamaz kalıcı direktife dönüşmez.

## 13.3. CORE çalışma akışı

`Observe relevant authorized context → Identify protected priorities → Research options → Build plan → Create durable tasks → Perform authorized actions → Verify artifact/outcome → Record lesson → Recommend next useful action`. Uzun süren işlerde kaynak ve kararlar oturumlar arasında kalır. Aynı soru tekrar sorulmaz; kullanıcıdan yalnızca eksik, önemli, yetki gerektiren bilgi istenir. MENTIS değişen koşullara göre önceki planını güncelleyebilir; korunmuş hedef/izinler sessizce değiştirilmez.

## 13.4. Proaktif kişisel zihin

Fikir üretimi ve öncelik yönetimi dört zaman ufkunda sürer. Kullanıcının öngörülen yakın ihtiyacı, ilgili kaynakta güncelleme, son tarih, bağımlılık veya fırsat tespit edildiğinde araştırma ve hazırlık başlatabilir. Ancak gereksiz bildirim, sürekli soru, amaç dışı izleme ve aşırı API maliyeti başarısızlık sayılır. Her proaktif öneri için `goal_relevance`, `novelty`, `time_sensitivity`, `confidence`, `actionability`, `notification_priority`, `feedback` bulunur.

## 13.5. Günlük yaşam ve kişisel veri ayrımı

Kullanıcı açıkça yetkilendirirse e-posta, dosya, takvim, not, geçmiş AI konuşmaları, iş bilgileri ve hesaplar ilişkilendirilebilir. Bağlı kaynaktan gelen hassas veri yalnızca amaca yönelik gerekli alanda kullanılır. CORE'un özel verisi, VENTURES müşteri araştırmasına veya harici modellere otomatik aktarılmaz. İzin iptalinde connector durur; önceden içe aktarılan verinin saklama/silme politikası ayrıca uygulanır.

## 13.6. Computer/Screen/Visual/Voice ile birleşim

CORE Mac uygulamalarını açabilir, desteklenen API'lerle görev yürütebilir, izinli tarayıcı/masaüstü akışlarında çalışabilir, görsel ekran algısını uygun izinlerle kullanabilir. `OBSERVE → AUTHORIZE → ACT → VERIFY` döngüsü zorunludur. Görsel tıklama işlemin başarısı değildir; gerçek uygulama durumundan doğrulama gerekir. Wake-word talimatı da otomatik yüksek riskli yetki değildir.

## 13.7. CORE Evaluation

- Kullanıcı hedefi üzerinde doğrulanmış ara sonuç.
- Kişisel projenin kesinti sonrası doğru bağlamla sürmesi.
- Kullanıcı tarafından faydalı bulunan proaktif öneriler / öneri maliyeti.
- Zaman kazancı, yanlış hatırlama, yanlış işlem ve revizyon maliyeti.
- Gizlilik/amaç sınırlaması ve kullanıcı kontrolü.
- Bildirim ve gereksiz onay yükü.

Sadece görev sayısı, öneri sayısı veya sohbet kalitesi yüksek diye CORE başarılı sayılmaz.
