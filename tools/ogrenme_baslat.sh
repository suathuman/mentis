#!/bin/sh
# Temel haftası (ADR-079): MENTIS her gün müfredattan en çok üç soruyu web'de araştırıp öğrenme raporu yazar.
# Kalıcı kural eklediği için SEN çalıştırırsın:   ! ~/Mentis/mentis/tools/ogrenme_baslat.sh
# Maliyet: araştırma başına yaklaşık CHF 0,07 (liste fiyatı); günde en çok CHF 0,90 tavan. Mevcut araştırma izninin içinde çalışır.
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
for r in RTM-OGRENME-GUNLUK RTM-OGRENME-ISLE; do "$ROOT/bin/mentis" rhythm add "$ROOT/ops/ritim/$r.yaml" || echo "(atlandı: $r)"; done
launchctl kickstart -k "gui/$(id -u)/ch.mentis.cekirdek" 2>/dev/null || true
"$ROOT/bin/mentis" rhythm list | grep -A2 OGRENME
