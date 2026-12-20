#!/bin/sh
# İki dar model izni: teslimat işleri (VENTURES) ve ölçüm koşuları (EVOLUTION).
# Her biri: yalnızca senin Claude hesabın, en çok INTERNAL veri, günde 20/30 çağrı, toplam CHF 2, 7 gün.
# Yeni yetki olduğu için bunu Claude değil SEN çalıştırırsın:  ! tools/izin_alanlar.sh
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
"$ROOT/bin/mentis" permission grant "$ROOT/ops/teslimat/PERM-VENTURES-MODEL-TESLIMAT.yaml"
"$ROOT/bin/mentis" permission grant "$ROOT/ops/evrim/PERM-EVOLUTION-MODEL-OLCUM.yaml"
echo "Tamam: iki izin verildi."
