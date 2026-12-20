> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-138: Ticari doğrulama soruları öğrenme ve ölçümden önce; durdurulmuş girişime dayanan soru en sonda

**Durum:** KARAR — 15 Kasım 2026. Kullanıcı: "13 Kasım'dan beri bekleyen ticari doğrulama sorularını genel öğrenme sorularının önüne almanı onaylıyorum … önceden reddedilmiş fikirleri yeniden gündeme alma."

## Bağlam
Öncelik motoru (`kernel/pulse._priority`) bütün öğrenme ve ölçüm görevlerini aynı seviyede (2) tutuyor ve oluşturulma saatine göre alıyordu. Kayan 24 saatlik Claude payı günde yaklaşık 15 araştırmaya yetiyor (ADR-136/137). Sonuç olarak:
- 13.11'den beri bekleyen 13 ticari soru, kullanıcının genel soruları ve ölçüm çiftleri (OLCUM2) arasında sıra bekledi;
- 7 günlük kayıtlı Claude girdisinin yalnızca %3,9'u sistemin ticari sorularına gitti; %27,2'si genel öğrenme sorularına, %14,9'u ölçüm çiftlerine.
- Bekleyen soruların bir kısmının gerekçesi durdurulmuş girişimlere dayanıyor (VEN-KAR-PANELI, VEN-SSS-BOT).

## Karar
- `TASK-OGRENME-S-*` (sistemin ticari soruları) öncelik **1** alır: genel öğrenme (U) ve ölçüm (OLCUM2) sorularından önce gelir.
- Gerekçesinde (`learning_items.why`) adı geçen girişimin son sürümü `DURDURULDU` ise öncelik **3** olur, yani en sona iner.
- Öncelik 0'daki korunan işler değişmez (öz değerlendirme, girişim, kâşif, hazırlık, kullanıcı emri).
- Değişiklik yalnızca sıralamadır: hiçbir soru silinmez; kota, pay, Guardian yetkisi ve harcama sınırı değişmez.

## Sınırlama
Kural yalnızca açık `VEN-*` kimliğini tanır. Gerekçesinde kimlik geçmeyen ama durdurulmuş fikirle ilgili sorular öncelik 1'de kalır (15.11.2026'da: 3224C40E CRM temizliği, 68C74859 kâr takibi). Bunları metin benzerliğiyle tahmin etmek yerine, soruya girişim kimliği eklenmesi ya da kullanıcı kararıyla ertelenmesi (`research.swap`) gerekir.

## Geri alma
Tek commit: `git revert <commit>`. Veri ya da göç değişikliği yoktur.

## Kapanma kanıtı
- `tests/test_ticari_oncelik.py` geçer.
- Gerçek kuyrukta salt-okunur simülasyon (15.11.2026): 10 ticari soru başta, 11 ölçüm görevi ve profil görevi ortada, durdurulmuş girişime bağlı 2 soru sonda.
