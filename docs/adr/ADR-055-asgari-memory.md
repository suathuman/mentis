> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-055: Asgari Memory — kaynaklı, kapsamlı, zamanlı kayıt ve tam metin arama

**Durum:** KARAR (Faz 2) — uygulama planı adım 4–5

## Karar
Kayıtlar kontrol veritabanındadır. Her kayıt: alan + proje kapsamı, veri sınıfı (kaynağından düşük olamaz), iddia türü, konu anahtarı, ham arşiv işaretçisi ve özeti, bağımsızlık grubu, geçerlilik aralığı, `supersedes`. Kurallar:

- Kapsamsız ya da kaynaksız kayıt yazılamaz.
- Model çıktısına dayanan kayıt yalnızca `INFERENCE`/`HYPOTHESIS`/`FORECAST` olabilir; dış içeriğe dayanan kayıt `USER_INSTRUCTION`, `DECISION` ya da `OBSERVATION` olamaz; `USER_INSTRUCTION` yalnızca kullanıcının kendi sözünden yazılır.
- Sorgu varsayılan olarak yalnızca yürürlükteki kaydı döndürür; geçmiş tarih ve "geçmişi de göster" açıkça istenir.
- Aynı kökten gelen kopyalar tek bağımsızlık grubundadır. Aynı konuda yürürlükte, farklı içerikli kayıtlar çelişki olarak işaretlenir; biri seçilmez.
- Silme: önce silme günlüğü, sonra kanonik kayıt, dizin, türetilmiş kayıtlar ve içerik öğeleri; silinen içeriğin özetleri yasaklı listeye girer ve yeniden içe aktarılamaz. Yedekten dönüşte günlük uygulanır.
- Arama SQLite FTS5'tir. Vektör arama yoktur (§24.5).

## Bilinen sınırlar
- `RESTRICTED` dışındaki kayıt metni tam metin dizininde **düz metindir** (ADR-050'deki K2 sapmasının devamı: canlı veritabanı FileVault'a dayanır).
- Varlık çözümleme, çıkarım ve özetleme yoktur; konu anahtarını yazan belirler.
- Zamansal doğruluk yalnızca 15 soruluk sentetik sette ölçüldü; eşik yazılmadı (`O-35`).

## Kapanma kanıtı
`tests/test_G09_G12_memory.py`.
