> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-090: Akıl hocası kanalı, rol dağılımı ve dış depo değerlendirmesi (ruflo)

**Durum:** KARAR — 12 Kasım 2026. Kullanıcı talimatı: "MENTIS takıldığında sana sorsun, akıl hocası ol. İş dağılımı ve ajan sistemi için bu depoyu incele, kur; MENTIS böyle depoları kendisi kurabilsin ya da bulup kurabilsin."

## Akıl hocası kanalı
Sistem öz değerlendirmede çözemediği konuyu soru olarak bırakır (`mentis gelisim sorular`); Claude Code oturumu yanıtlar (`mentis gelisim yanitla`); yanıt sistemin bir sonraki öz değerlendirmesinin kanıtına girer. Yanıt bilgidir: yetki vermez, kural değiştirmez. İlk üç soru aynı gün yanıtlandı; biri gerçek bir kusura işaret etti (ritim koşularının gerçek durumu gösterilmiyordu) ve düzeltildi.

## Dış depo: `ruvnet/ruflo` — kurulmadı
Sistem depoyu kendi web araştırmasıyla değerlendirdi (rapor: `dokumente/arastirma/`). Rapora göre (model çıkarımı; bağlantılar bu oturumda tek tek açılmadı): MIT lisanslı, çok aktif, Claude Code üstüne ajan sürüsü katmanı; ancak kimlik doğrulaması gerektirmeyen en yüksek dereceli bir uzaktan kod çalıştırma açığı (CVE kaydıyla) bildirilmiş, bağımsız bir denetim araçların büyük kısmının içi boş olduğunu öne sürmüş, bazı performans iddiaları simülasyona dayanıyor.
- **Karar:** kurulmaz. I-15: üçüncü taraf depo, lisans, güvenlik ve test kabulünden geçmeden alınmaz; bildirilen açık tek başına ret nedenidir. Sistem zaten kendi görev motoruna, yetki katmanına ve hafızasına sahiptir (§1.1 "C yaklaşımı").
- **Alınan fikirler:** uzmanlaşmış roller; hafıza türüne göre saklama süresi; tehlikeli araçların varsayılan olarak kapalı olması; "kabul edilen sonuç başına maliyet" ölçümü.
- **Alınmayanlar:** ağa kimlik doğrulamasız açılma; denetimsiz kalıcı "öğrenen" hafıza; doğrulanmamış araç ve ölçüm iddiası.

## Rol dağılımı — ilk uygulama
Girişim gözden geçirmesi artık iki rollüdür: **kurucu** önerir; **eleştirmen** aynı kanıt ve ilkelerle önerileri çürütmeye çalışır, çürüttüğünü çıkarır ya da aşamasını düşürür, ayakta kalanın iyimser varsayımlarını daraltır. Kaydedilen, eleştirmenden geçen sürümdür. Sonraki roller (araştırmacı, satıcı, denetçi) aynı kalıpla eklenir; her rol bir model çağrısıdır ve maliyeti ölçülür.

## Depoları kendisinin kurması
Sistem bir depoyu bulup değerlendirebilir (yukarıdaki gibi). Kurmak, kabul hattını (lisans, güvenlik taraması, yalıtılmış deneme, test) gerektirir ve dış kodu çalıştırmak anlamına gelir; bu hat yalnızca kendi yazdığı kod için çalışıyor (ADR-089). Dış depo kabulü ayrı bir adımdır ve yalıtım olmadan açılmaz.

## Kapanma kanıtı
`tests/test_selfreview.py` (yanıt kanalı), `tests/test_portfolio.py` (iki rol), `tests/test_rhythm.py` (gerçek durum).
