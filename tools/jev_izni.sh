#!/bin/sh
# MENTIS'e Jev karar modelini (TypeSafe) kullanma yetkisi verir. Yeni sağlayıcı ve yeni yetki olduğu için SEN çalıştırırsın:
#   ! ~/Mentis/mentis/tools/jev_izni.sh
# Ne yapar:
#  1. Jev sağlayıcısını kaydeder: yalnız PUBLIC veri (herkese açık ilan, sayfa, altyazı). Kişisel arşivin ve iç verin bu yoldan GİDEMEZ.
#  2. VENTURES alanına izin verir: günde en çok 5.000 karar çağrısı, 30 günde en çok CHF 5 (liste fiyatı: milyon belirteç başına ~4 sent).
# Anahtar macOS anahtar zincirinde durur (servis MENTIS, hesap jev-api-key); dosyada ya da Git'te yoktur.
# Geri almak için: bin/mentis permission revoke PERM-VENTURES-MODEL-JEV   ·   Her şeyi durdurmak için: bin/mentis stop
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
/usr/bin/security find-generic-password -s MENTIS -a jev-api-key -w >/dev/null 2>&1 || { echo "Jev anahtarı anahtar zincirinde yok."; exit 1; }
"$ROOT/bin/mentis" model register-jev || echo "(atlandı: sağlayıcı zaten kayıtlı olabilir)"
"$ROOT/bin/mentis" permission grant "$ROOT/ops/jev/PERM-VENTURES-MODEL-JEV.yaml"
launchctl kickstart -k "gui/$(id -u)/ch.mentis.cekirdek" 2>/dev/null || true
"$ROOT/bin/mentis" model providers
