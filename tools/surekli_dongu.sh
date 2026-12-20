#!/bin/sh
# Sürekli döngü (ADR-085): MENTIS takvim beklemeden çalışır. Kalıcı kural değiştirdiği için SEN çalıştırırsın:
#   ! ~/Mentis/mentis/tools/surekli_dongu.sh
# Öğrenme her saat (koşuda 4 soru), öz değerlendirme 6 saatte bir, girişim gözden geçirmesi her gün. Tavan: senin aylık CHF 300 sınırın.
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
for r in RTM-OGRENME-GUNLUK RTM-OGRENME-ISLE RTM-OZ-DEGERLENDIRME RTM-OZ-ISLE RTM-GIRISIM-HAFTALIK RTM-GIRISIM-ISLE; do "$ROOT/bin/mentis" rhythm add "$ROOT/ops/ritim/$r.yaml" || echo "(atlandı: $r)"; done
launchctl kickstart -k "gui/$(id -u)/ch.mentis.cekirdek" 2>/dev/null || true
"$ROOT/bin/mentis" rhythm list | grep -E "^RTM" | cut -c1-80
