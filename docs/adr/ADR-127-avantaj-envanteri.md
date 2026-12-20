> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-127: Avantaj envanteri — kodla, üç sınıflı

**Durum:** KARAR — 14 Kasım 2026. Kullanıcı talimatı: "avantajlarımızı MENTIS kendisi araştırsın; doğrulanmış / geliştirilebilir / varsayım olarak ayırsın."

## Karar
`mentis ventures avantaj`, izinli kayıtlardan model çağırmadan bir envanter çıkarır:
- teslimat kanıtları;
- çalışan sağlayıcılar ve başarı oranları;
- yedek tatbikatı;
- beceriler;
- profil belgesindeki yetenek, deneyim, proje ve varlık kayıtları.

Envanter SSD'ye yazılır; önceki sürüm tarihli kopya olarak kalır. Sınıflar:
- **Doğrulanmış:** yalnız sistemin kendi ölçtüğü.
- **Geliştirilebilir:** belgeden kaynaklı ama bir işte sınanmamış olan.
- **Varsayım:** kaynaksız olan ya da bağımsız doğrulanmamış yetki.

Envanter fırsat keşfini daraltmaz (ADR-124): önce problem bulunur, sonra avantaj değerlendirilir. İçerik gizlidir ve dış modele gitmez.

**İlk sonuç (14.11):** 6 doğrulanmış (hepsi iç altyapı ya da küçük teslimat), 71 geliştirilebilir, 1 varsayım (the operating company yetkisi).

**Test:** `tests/test_avantaj.py`.
