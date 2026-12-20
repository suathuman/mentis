solution.py adlı TEK bir Python modülü yaz. Yalnız standart kütüphane kullan; ağ erişimi yok.

İŞ: n8n'e İÇE AKTARILABİLİR bir iş akışı (n8n'in resmî workflow JSON biçimi) üreten işlev. İş akışı, web formundan gelen potansiyel müşteri kaydını doğrulayıp CRM'e gönderir.

İşlev: build_workflow() -> dict   (json.dumps ile n8n'e yapıştırılabilir sözlük)

Gereken davranış
1. Tetikleyici: n8n'in Webhook düğümü; HTTP POST; yol "lead"; yanıtı ayrı bir "Respond to Webhook" düğümü verir (webhook buna göre ayarlanır).
2. Doğrulama: n8n'in IF düğümü; gövdedeki e-posta boş değilse doğru dal.
3. Yanlış dal: "Respond to Webhook" düğümü JSON yanıt ve HTTP 400 döner.
4. Doğru dal: n8n'in HTTP Request düğümü CRM'e POST eder (URL https://crm.example.com/api/leads). Kimlik bilgisi düğüm parametresine YAZILMAZ; n8n'in kimlik bilgisi (credentials) başvurusuyla, Header Auth türünde verilir.
   - Bu düğüm hata durumunda en az 3 kez yeniden dener ve denemeler arasında en az 1000 ms bekler (n8n'in düğüm ayarlarıyla).
   - Hata olursa iş akışı durmaz: düğümün hata çıktısı ayrı bir dala gider (n8n'in "hata çıktısıyla devam et" ayarı).
5. Başarı dalı: "Respond to Webhook" 200 ile JSON yanıt döner. Hata dalı: "Respond to Webhook" 502 ile JSON yanıt döner.
6. İş akışında döngü yoktur; her bağlantının hedef düğümü vardır; düğüm adları benzersizdir; iş akışı ayarlarında yürütme sırası n8n'in güncel ("v1") sırasıdır.
7. Hiçbir parametrede gizli değer (token, API anahtarı, "Bearer …") bulunmaz.
