#!/bin/sh
# Süresi 7 gün içinde dolacak (ya da dolmuş) izinleri AYNI sınırlarla 14 gün uzatır. Yetki işlemi olduğu için SEN çalıştırırsın:
#   ! ~/Mentis/mentis/tools/izin_yenile.sh
# Hiçbir sınır değişmez: aynı sağlayıcı, aynı veri sınıfı, aynı günlük çağrı ve tutar tavanı; yalnızca bitiş tarihi ilerler ve sürüm artar.
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMP="$(mktemp -d)"
"$ROOT/.venv/bin/python" - "$TMP" <<'PY'
import datetime, json, sqlite3, sys, pathlib, yaml
home = pathlib.Path.home() / "Library/Application Support/MENTIS/control.db"
db = sqlite3.connect(f"file:{home}?mode=ro", uri=True)
now = datetime.datetime.now(datetime.UTC).replace(microsecond=0)
n = 0
for pid, ver, rj in db.execute("SELECT permission_id, version, record_json FROM permissions WHERE revoked_ms IS NULL"):
    r = json.loads(rj)
    until = datetime.datetime.fromisoformat(r["validity"]["until"].replace("Z", "+00:00"))
    if (until - now).days >= 7:
        continue
    r["version"] = ver + 1
    r["validity"]["from"] = (now - datetime.timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    r["validity"]["until"] = (now + datetime.timedelta(days=14)).strftime("%Y-%m-%dT%H:%M:%SZ")
    (pathlib.Path(sys.argv[1]) / f"{pid}.yaml").write_text(yaml.safe_dump(r, allow_unicode=True, sort_keys=False))
    n += 1
print(f"{n} izin yenilenecek")
PY
for f in "$TMP"/*.yaml; do [ -e "$f" ] || continue; "$ROOT/bin/mentis" permission grant "$f"; done
"$ROOT/bin/mentis" gelisim teshis | grep "izin uyarısı" || echo "Süresi yaklaşan izin kalmadı."
