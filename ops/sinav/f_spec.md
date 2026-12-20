ÇOK DOSYALI bir Python paketi yaz. Her dosyayı ayrı bir kod bloğunda ver; her bloğun İLK satırı "# dosya: <göreli yol>" olsun (ör. "# dosya: app/__init__.py"). Yalnız standart kütüphane kullan; ağ erişimi yok.

İŞ: Potansiyel müşteri (lead) kayıt uygulaması: kullanıcı arayüzü + JSON API + veritabanı + dış CRM entegrasyonu (taklit istemciyle) + arka plan işi.

Dosyalar (en az bunlar)
- app/__init__.py   → create_app(db_path: str, crm) -> WSGI uygulaması
- app/db.py         → SQLite şeması ve sorgular (parametreli)
- app/jobs.py       → run_pending(app_or_db_path, crm, *, max_retries=3, sleep=time.sleep) -> dict
- app/templates/index.html → arayüz şablonu; içinde tam olarak "<h1>Potansiyel Müşteriler</h1>" satırı ve name="email" ile name="company" alanlı, /leads'e POST eden bir <form> bulunur.
  Arayüz bu şablon DOSYASINDAN okunur (Python içine gömülü HTML değil).

Uç noktalar (create_app)
- GET /  → 200 text/html: şablon + kayıtlı lead'lerin listesi (e-posta, şirket, durum). Kullanıcı girdisi HTML'de KAÇIŞLANIR (XSS yok).
- POST /leads (form: application/x-www-form-urlencoded, alanlar email, company) → 303 yönlendirme "/" ; lead "queued" durumunda kaydedilir.
- POST /api/leads (JSON {"email","company"}) → 202 {"id", "status": "queued"}; e-posta geçersizse 400; aynı e-posta zaten varsa 409.
- GET /api/leads → 200 {"leads": [{"id","email","company","status","crm_id"}]}
- Bilinmeyen yol 404.

Arka plan işi (jobs.run_pending)
- "queued" ve "retry" durumundaki lead'leri sırayla işler: crm.create_lead(email, company) çağrılır, dönen sözlükteki "id" crm_id olarak kaydedilir, durum "synced".
- crm.create_lead bir istisna fırlatırsa ve istisnanın `transient` özniteliği True ise en çok max_retries kez yeniden dener (k. yeniden denemeden önce sleep(2**k), k = 0, 1, 2…; yani bekleme 1, 2, 4…); tükenirse durum "failed".
  Kalıcı hatada yeniden deneme yok, durum "failed".
- Dönüş: {"synced": n, "failed": n, "retries": n}. Aynı lead ikinci çalıştırmada yeniden gönderilmez.
