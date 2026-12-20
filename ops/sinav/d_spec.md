solution.py adlı TEK bir Python modülü yaz. Yalnız standart kütüphane kullan; ağ erişimi yok.

İŞ: Bir SaaS ürününün ödeme sağlayıcısından (Stripe) gelen webhook olaylarını güvenle işleyip abonelik durumunu tutan çekirdek.

İşlev: make_handler(db_path: str, signing_secret: str, *, tolerance: int = 300, now=time.time) -> handle(payload: bytes, signature_header: str) -> tuple[int, dict]

- İmza: Stripe'ın resmî "Stripe-Signature" başlık biçimi ve imza doğrulama yöntemi (webhook signing secret ile) aynen uygulanır; tolerans saniye cinsinden `tolerance`, zaman `now()`.
  İmza geçersiz, eksik ya da zaman damgası tolerans dışındaysa (400, {"error": ...}) döner ve hiçbir şey kaydedilmez.
- Olay gövdesi Stripe olay nesnesidir (JSON): {"id": "evt_…", "type": …, "data": {"object": {…}}}. Aynı olay kimliği ikinci kez gelirse yeniden işlenmez: (200, {"duplicate": true}).
- Desteklenen olay türleri ve etkileri (abonelik kimliği nesnedeki "subscription" ya da abonelik nesnesinin "id" alanıdır; müşteri "customer"):
  - checkout.session.completed → abonelik "active"
  - invoice.paid → abonelik "active", tahsil edilen tutar (amount_paid, en küçük para biriminde tam sayı) toplam gelire eklenir
  - invoice.payment_failed → abonelik "past_due"
  - customer.subscription.deleted → abonelik "canceled"
  - Diğer türler: (200, {"ignored": true}) ve kaydedilmez.
- İşlenen olay: (200, {"subscription": <kimlik>, "status": <durum>}).
- Durum ve gelir SQLite'ta kalıcıdır; yeni bir handler aynı veritabanıyla öncekini görür.

Ek işlev: status(db_path: str, subscription_id: str) -> dict | None → {"subscription", "customer", "status", "revenue"}; yoksa None.
