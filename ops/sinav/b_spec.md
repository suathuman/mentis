solution.py adlı TEK bir Python modülü yaz. Yalnız standart kütüphane (sqlite3, json, hmac, hashlib, secrets, base64, wsgiref…) kullan; ağ erişimi yok.

İŞ: Bir otomasyonun müşterinin kullanabileceği küçük web uygulamasına (WSGI) dönüştürülmesi: kullanıcılar, roller, siparişler.

İşlev: make_app(db_path: str, secret: str) -> WSGI uygulaması (environ, start_response çağrılabilir nesnesi).
Bütün yanıtlar JSON gövdelidir ve Content-Type başlığı "application/json" ile başlar.

Uç noktalar
- POST /users  gövde {"username", "password", "role"}; role ∈ admin|staff.
  - Veritabanında hiç kullanıcı yokken ilk kullanıcı kimlik doğrulamasız oluşturulabilir ve rolü ne yazılırsa yazılsın admin olur.
  - Sonrakileri yalnız admin oluşturabilir. Yanıt 201 {"id", "username", "role"}. Aynı kullanıcı adı → 409.
- POST /login  {"username", "password"} → 200 {"token"}; yanlış bilgi → 401.
- GET /orders  (staff ya da admin) → 200 {"orders": [{"id", "customer", "amount"}]}
- POST /orders (staff ya da admin) {"customer", "amount"} → 201 {"id", "customer", "amount"}
- DELETE /orders/<id> yalnız admin → 204 (gövde {} olabilir); staff → 403; olmayan id → 404.

Kimlik doğrulama ve güvenlik
- Token "Authorization: Bearer <token>" başlığıyla gelir. Token `secret` ile HMAC-SHA256 imzalıdır ve kullanıcı kimliğini taşır. Eksik, bozuk ya da değiştirilmiş token → 401.
- Parolalar PBKDF2-HMAC-SHA256 (tuzlu, en az 100000 yineleme) ile saklanır; düz parola veritabanında YOKTUR.
- SQL sorguları parametrelidir; müşteri adı ne içerirse içersin (ör. "x'); DROP TABLE orders;--") olduğu gibi saklanır.

Doğrulama
- amount pozitif sayı, customer boş olmayan ve en çok 100 karakter metin; değilse 400. Geçersiz JSON gövde → 400.
- Bilinmeyen yol → 404; yol var ama yöntem yanlış → 405.
