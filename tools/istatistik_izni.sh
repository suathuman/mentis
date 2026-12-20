#!/bin/sh
# Pazar YAPISI kaynaklarını açar (ödeme kanıtı DEĞİLDİR): Eurostat, World Bank, US Census. Yeni kaynak ve yeni çekme yetkisi olduğu için SEN çalıştırırsın:
#     ! ~/Mentis/mentis/tools/istatistik_izni.sh            (üçü)
#     ! ~/Mentis/mentis/tools/istatistik_izni.sh EUROSTAT   (yalnız biri: EUROSTAT | WORLDBANK | US-CENSUS)
# Her biri için ne yapar:
#  1. Kaynağı kaydeder (ops/radar/taslak/SRC-*.yaml): TEK host + TEK yol öneki, yalnız GET, girişsiz, dakikada en çok 2 istek, ücret 0.
#  2. VENTURES alanına çekme izni verir: günde en çok 12 istek, ücret 0, 30 GÜN geçerli (sonra yeniden onay gerekir), veri sınıfı PUBLIC.
# Koşullar (14.11.2026'da okundu): Eurostat ticari dahil yeniden kullanım, kaynak gösterilerek (AB/EFTA/aday dışı ülke verisi ve CH/LI dış ticaret HARİÇ);
#   World Bank yalnız CC BY 4.0 lisanslı kendi veri setleri (her göstergenin lisansı meta veride doğrulanır); US Census "endorsed değil" ibaresi zorunlu, yeniden tanımlama yasak.
# Geri almak için: bin/mentis permission revoke PERM-VENTURES-FETCH-<KAYNAK>   ·   Her şeyi durdurmak için: bin/mentis stop
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMP="$(mktemp -d)"
for S in ${1:-EUROSTAT WORLDBANK US-CENSUS}; do
  "$ROOT/.venv/bin/python" - "$ROOT/ops/radar/taslak" "$S" "$TMP" <<'PY'
import sys, pathlib, datetime, yaml
src, s, tmp = pathlib.Path(sys.argv[1]), sys.argv[2], pathlib.Path(sys.argv[3])
sr = yaml.safe_load((src / f"SRC-{s}.yaml").read_text()); sr["status"] = "APPROVED_FOR_SCOPE"; sr["last_verified_at"] = "2026-11-14T00:00:00Z"; sr["next_review_at"] = "2026-12-14T00:00:00Z"
pr = yaml.safe_load((src / f"PERM-VENTURES-FETCH-{s}.yaml").read_text())
now = datetime.datetime.now(datetime.UTC).replace(microsecond=0)
pr["validity"] = {"from": now.isoformat().replace("+00:00", "Z"), "until": (now + datetime.timedelta(days=30)).isoformat().replace("+00:00", "Z"), "revocable": True, "require_recheck": True}
(tmp / f"SRC-{s}.yaml").write_text(yaml.safe_dump(sr, allow_unicode=True, sort_keys=False)); (tmp / f"PERM-{s}.yaml").write_text(yaml.safe_dump(pr, allow_unicode=True, sort_keys=False))
PY
  "$ROOT/bin/mentis" source register "$TMP/SRC-$S.yaml" || echo "(atlandı: kaynak zaten kayıtlı olabilir)"
  "$ROOT/bin/mentis" permission grant "$TMP/PERM-$S.yaml"
done
"$ROOT/bin/mentis" source list
