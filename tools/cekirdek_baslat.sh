#!/bin/sh
# MENTIS'i komut beklemeden çalışan bir çekirdek yapar. Kalıcı bir kural ve arka plan hizmeti kurduğu için bunu Claude değil SEN çalıştırırsın:
#   ! ~/Mentis/mentis/tools/cekirdek_baslat.sh
#
# Ne yapar:
#  1. Üç ritmi kaydeder (her biri imzalı kontrol değişikliği):
#     - Günlük keşif (07:00'den sonra): üç kayıtlı kaynaktan okuma. Model yok, harcama yok, kimseye ileti yok.
#     - Günlük puanlama: keşiften sonra fırsat adaylarını yeniden değerlendirir. Yerel hesap.
#     - Haftalık strateji (pazartesiden itibaren, 08:00'den sonra): bir model çağrısı; koşu başına en çok CHF 0,60.
#     - Haftalık öz değerlendirme: MENTIS kendi gelişim önerilerini yazar; bir model çağrısı, en çok CHF 0,60. Öneriler iş başlatmaz.
#     - Haftalık girişim gözden geçirmesi: para kazanma yollarını yeniden önerir; bir model çağrısı, en çok CHF 0,60.
#     Haftalık üç ritmin toplam tavanı: haftada CHF 1,80 (ayda yaklaşık CHF 8).
#  2. Çekirdeği oturum açılışında başlayan bir kullanıcı hizmeti olarak kurar ve başlatır (yönetici yetkisi istemez).
#
# Geri almak:  bin/mentis service uninstall      ·  hepsini durdurmak:  bin/mentis stop
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
M="$ROOT/bin/mentis"
for r in RTM-KESIF-GUNLUK RTM-PUANLAMA-GUNLUK RTM-STRATEJI-HAFTALIK RTM-OZ-DEGERLENDIRME RTM-OZ-ISLE RTM-GIRISIM-HAFTALIK RTM-GIRISIM-ISLE; do
  "$M" rhythm add "$ROOT/ops/ritim/$r.yaml" || echo "(atlandı: $r zaten kayıtlı olabilir)"
done
"$M" service install
sleep 3
"$M" service status
"$M" rhythm list
