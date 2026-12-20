#!/bin/sh
# Pazar radarının ilk kaynağını açar: Apify Store'un herkese açık araç listesi (resmî API, girişsiz).
# Yeni kaynak ve yeni çekme yetkisi olduğu için SEN çalıştırırsın:   ! ~/Mentis/mentis/tools/radar_izni.sh
# Ne yapar:
#  1. Kaynağı kaydeder: yalnız api.apify.com/v2/store; dakikada en çok 2 istek; veri yalnız iç değerlendirme için, yeniden yayımlanmaz.
#  2. VENTURES alanına çekme izni verir: günde en çok 12 istek, ücret yok.
# Sonuç: MENTIS günde bir kez mağazayı tarar; her araç için kullanıcı sayısı, fiyat modeli ve yorum sayısı girişim değerlendirmesine kanıt olur.
# Geri almak için: bin/mentis permission revoke PERM-VENTURES-FETCH-APIFY   ·   Her şeyi durdurmak için: bin/mentis stop
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
"$ROOT/bin/mentis" source register "$ROOT/ops/radar/SRC-APIFY-STORE.yaml" || echo "(atlandı: kaynak zaten kayıtlı olabilir)"
"$ROOT/bin/mentis" permission grant "$ROOT/ops/radar/PERM-VENTURES-FETCH-APIFY.yaml"
"$ROOT/bin/mentis" source list
