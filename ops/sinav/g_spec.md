ÇOK DOSYALI bir Python paketi yaz (her dosya ayrı kod bloğunda, ilk satırı "# dosya: <göreli yol>"). Yalnız standart kütüphane; ağ erişimi yok.

İŞ: Elindeki TEST EDİLMİŞ BİLEŞENLERİ BİRLEŞTİR (veri bloklarında kodları var): lead uygulaması (arayüz, API, arka plan senkronu), kullanıcı/rol sistemi (PBKDF2, HMAC token) ve Stripe ödeme çekirdeği (imzalı webhook, idempotent olay, abonelik ve gelir).
Bileşenleri mümkün olduğunca YENİDEN KULLAN; sıfırdan yazma. Ürün: potansiyel müşteriyi ödeyen aboneye dönüştüren küçük B2B paneli.

İşlev: app/__init__.py içinde create_app(db_path: str, secret: str, stripe_secret: str, crm, *, now=time.time) -> WSGI uygulaması

Uç noktalar
- GET / → 200 text/html; app/templates/index.html şablonundan ("<h1>Potansiyel Müşteriler</h1>" ve email/company formu). Girdi kaçışlanır.
- POST /leads (form) → 303 "/" ; POST /api/leads (JSON) → 202 / 400 (geçersiz e-posta) / 409 (aynı e-posta).
- POST /users, POST /login → kullanıcı/rol bileşenindeki gibi (ilk kullanıcı admin; sonrakileri yalnız admin; token "Authorization: Bearer").
- GET /api/leads → yalnız oturum açmış kullanıcı (staff ya da admin); yoksa 401. {"leads": [{"id","email","company","status"}]}
- GET /api/customers → yalnız admin (staff → 403, oturumsuz → 401). {"customers": [{"email","subscription","status","revenue"}]}
- POST /webhooks/stripe → Stripe imzalı olay (başlık HTTP_STRIPE_SIGNATURE, sır stripe_secret, tolerans 300 sn, zaman now()). Geçersiz imza → 400, hiçbir şey değişmez.
  - checkout.session.completed: object {"customer_email", "subscription", "customer"}; e-postası kayıtlı lead varsa lead durumu "customer", abonelik "active". Yanıt 200.
  - invoice.paid: object {"subscription", "amount_paid"} → gelir eklenir. invoice.payment_failed → "past_due". customer.subscription.deleted (object.id) → "canceled".
  - Aynı olay kimliği ikinci kez → 200 {"duplicate": true}, yeniden işlenmez.
- Bilinmeyen yol 404.
