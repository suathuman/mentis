> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-133: Özel sektör kanıt türleri, "araştırılmadı" ≠ "talep yok", soru takası

**Durum:** KARAR — 14 Kasım 2026. Kullanıcı talimatları: "Satıcının yayımladığı fiyat gerçekleşmiş ödeme kanıtı değildir." "Henüz araştırılmayan ülkeler 'talep yok' olarak etiketlenmesin." "Kota doluysa düşük değerli soruları ertelemeyi değerlendir; sınırları otomatik genişletme."

## Karar
1. **Kanıt türleri** (güçlüden zayıfa): tahsil edilmiş/gerçekleşmiş ödeme > kazanılmış sözleşme > doğrulanabilir ödeyen müşteri örneği > satıcının ya da platformun beyan ettiği ödeyen müşteri > ayrılmış bütçe > satıcı fiyatı > ihale duyurusu > iş ilanı.
   - "Güçlü ödeme kanıtı" yalnız ilk üçtür.
   - Satıcı fiyatı yalnız fiyat kanıtıdır.
   - Tekrarlanan satın alma ayrı bir boyuttur ("tekrar").
2. **Ülke başına:** "arastirilmadi" (veri yok) ve "kanit_bulunamadi" (bakıldı, bulunamadı) ayrıdır. Tanınmayan değer "araştırılmadı" sayılır; hiçbir ülke kanıtsız "talep yok" olarak işaretlenmez. "Çok pazarda kanıt" boyutu satıcı fiyatını ve ilanı saymaz.
3. **Soru takası** (`research.swap`):
   - Her yeni soru için henüz araştırılmamış bir sistem sorusu ertelenir; bekleyen yük ve Claude kotası artmaz, haftalık sınır yükseltilmez.
   - Ertelenen soru silinmez (meta: `learning_deferred`, geri alınabilir).
   - Kişisel bilgi ve yineleme denetimleri aynen uygulanır.
   - 14.11'de durdurulmuş girişimlere ait 3 soru ertelendi; yerine 3 alt segment doğrulama sorusu girdi.

## Kaynak lisansları (14.11'de veri seti düzeyinde okundu; taslaklar etkin değil)
| Kaynak | Lisans ve koşul | Hariç tutulan |
|---|---|---|
| Eurostat | Ticari dahil yeniden kullanım, kaynak gösterilerek (2011/833) | AB/EFTA/aday dışı ülke verisi; CH/LI dış ticaret; AT 8 haneli ticaret; üçüncü taraf verisi |
| World Bank | Kendi veri setleri CC BY 4.0 (ticari dahil, atıf) | ODbL, mikroveri, üçüncü taraf ve özel lisanslı setler; her göstergenin lisansı meta veride doğrulanır |
| US Census | API ile hizmet geliştirmeye izin; zorunlu "endorsed değil" ibaresi | kişi ya da işletmeyi yeniden tanımlama yasak |

Önceki "World Bank kullanılmaz" kararı (ADR-132), veri seti lisansları okununca düzeltildi. Üçü de **pazar yapısı** kanıtıdır, ödeme kanıtı değildir.

**Test:** `tests/test_kesif.py`, `tests/test_soru_takas.py`, `tests/test_talep.py`.
