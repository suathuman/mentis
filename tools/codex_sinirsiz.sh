#!/bin/sh
# Codex iznini günde 300 çağrıdan 3.000 çağrıya çıkarır (kullanıcı kararı, 13.11.2026: "Codex devamlı çalışabilir, limitinin bitmesi önemli değil").
# Yetki değişikliği olduğu için SEN çalıştırırsın:   ! ~/Mentis/mentis/tools/codex_sinirsiz.sh
# Değişmeyenler: yalnız PUBLIC veri, kafes, ücret yok (ChatGPT aboneliği). Geri almak için 3000 yerine 300 yazıp yeniden çalıştır.
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMP="$(mktemp -d)"
"$ROOT/.venv/bin/python" - "$TMP" <<'PY'
import datetime, json, sqlite3, sys, pathlib, yaml
db = sqlite3.connect(f"file:{pathlib.Path.home() / 'Library/Application Support/MENTIS/control.db'}?mode=ro", uri=True)
pid = "PERM-VENTURES-MODEL-CODEX"
ver, rj = db.execute("SELECT version, record_json FROM permissions WHERE permission_id=? AND revoked_ms IS NULL ORDER BY version DESC LIMIT 1", (pid,)).fetchone()
r = json.loads(rj)
if r["limits"]["calls_per_day"] >= 3000:
    print("Zaten 3000 ya da üstü."); sys.exit(0)
now = datetime.datetime.now(datetime.UTC).replace(microsecond=0)
r["version"], r["limits"]["calls_per_day"], r["limits"]["concurrency"] = ver + 1, 3000, 2
r["validity"]["from"] = (now - datetime.timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
(pathlib.Path(sys.argv[1]) / f"{pid}.yaml").write_text(yaml.safe_dump(r, allow_unicode=True, sort_keys=False))
print("Codex izni: günde 300 → 3000 çağrı")
PY
for f in "$TMP"/*.yaml; do [ -e "$f" ] || continue; "$ROOT/bin/mentis" permission grant "$f"; done
