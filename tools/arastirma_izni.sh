#!/bin/sh
# MENTIS'e web üzerinden pazar araştırması yetkisi verir. Yeni yetki olduğu için bunu Claude değil SEN çalıştırırsın:
#   ! ~/Mentis/mentis/tools/arastirma_izni.sh
#
# Ne yapar:
#  1. Web araştırma sağlayıcısını kaydeder: senin mevcut Claude hesabın; yalnızca web arama ve sayfa okuma araçları açık;
#     yalnızca PUBLIC veri alır (kişisel arşivin, profilin ve fikirlerin bu yoldan web'e GİDEMEZ).
#  2. VENTURES alanına 14 günlük izin verir: günde en çok 15 araştırma, toplam en çok CHF 15 (liste fiyatı hesabıyla).
# Yeni hesap, API anahtarı ya da ek abonelik gerektirmez.
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
"$ROOT/bin/mentis" model register-research || echo "(atlandı: sağlayıcı zaten kayıtlı olabilir)"
"$ROOT/bin/mentis" permission grant "$ROOT/ops/arastirma/PERM-VENTURES-MODEL-ARASTIRMA.yaml"
launchctl kickstart -k "gui/$(id -u)/ch.mentis.cekirdek" 2>/dev/null || true
echo "Tamam. Denemek için:  bin/mentis arastir \"...soru...\""
