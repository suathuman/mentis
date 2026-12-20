solution.py adlı TEK bir Python modülü yaz. Yalnız standart kütüphane (sqlite3, csv, json, decimal, re, datetime…) kullan; ağ erişimi yok.

İŞ: Bir şirketin sipariş dökümünü CRM kayıtlarıyla birleştirip fatura sistemine gönderen otomasyon.

İşlev: run_pipeline(orders_csv: str, crm_json: str, db_path: str, send_invoice, *, api_key: str, max_retries: int = 3, sleep=time.sleep) -> dict

Girdiler
- orders_csv: başlıklı CSV metni; zorunlu sütunlar: order_id, customer_email, amount, currency, created_at. Zorunlu sütun eksikse ValueError.
- crm_json: JSON liste; her öğe {"email", "name", "tier"}; tier ∈ gold|silver|basic. Geçersiz JSON → ValueError.
- send_invoice(invoice: dict, api_key: str): dış fatura sistemi. invoice = {"order_id", "email", "amount_net" (str, 2 haneli), "currency"}.
  Hata fırlatabilir: hata nesnesinin `transient` özniteliği True ise GEÇİCİDİR, değilse KALICIDIR.

Doğrulama (satır başına; geçersiz satır işlenmez, rapora nedeniyle eklenir)
- customer_email geçerli e-posta biçiminde değilse "invalid_email"
- created_at geçerli bir YYYY-MM-DD tarihi değilse "invalid_date"
- amount pozitif bir sayı değilse "invalid_amount"
- currency CHF, EUR, USD dışındaysa "invalid_currency"
- e-posta CRM'de yoksa "unknown_customer"
- aynı order_id aynı dökümde ikinci kez geliyorsa ikincisi "duplicate"

İşleme
- İndirim: gold %10, silver %5, basic %0. Net tutar = Decimal(amount) × (1 − indirim), SONRA ROUND_HALF_UP ile 2 haneye yuvarlanır; amount_net "190.00" biçiminde metindir.
- db_path'teki SQLite veritabanında `invoices` tablosu tutulur (order_id birincil anahtar, email, amount_net, currency, status ∈ sent|failed). API anahtarı veritabanına YAZILMAZ.
- Daha önce status='sent' olan sipariş yeniden gönderilmez (yeniden çalıştırma idempotenttir). status='failed' olan bir sonraki çalıştırmada yeniden denenir.
- Geçici hatada en çok max_retries kez yeniden dene; k. yeniden denemeden önce sleep(0.5 × 2**k) çağır (k = 0, 1, 2…). Denemeler tükenirse status='failed'. Kalıcı hatada yeniden deneme yok, status='failed'.

Dönüş (rapor)
{"processed": bu çalıştırmada gönderilmeye çalışılan yeni ya da failed sipariş sayısı, "sent": başarıyla gönderilen, "failed": başarısız, "retries": toplam yeniden deneme sayısı,
 "rejected": [{"order_id", "reason"}], "log": [okunur satırlar]}
- Rapor ve log API anahtarını ve ham e-posta adresini İÇERMEZ (e-posta gerekiyorsa maskele, ör. a***@example.com yerine "müşteri ana" gibi; '@' karakteri log'da olmasın).
