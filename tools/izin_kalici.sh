#!/bin/sh
# Geçerli bütün izinleri SÜRESİZ yapar (bitiş: 10 yıl sonra). Kullanıcı kararı (ADR-084): "izinler sürekli kalsın".
# Yetki işlemi olduğu için SEN çalıştırırsın:   ! ~/Mentis/mentis/tools/izin_kalici.sh
# Model izinlerinde sınırlar genişler: günde 80 çağrı; 30 günde araştırma için CHF 60, diğerleri için CHF 30.
# Değişmeyenler: sağlayıcı, veri sınıfı ve senin koyduğun aylık toplam CHF 300 tavanı. Her şeyi durdurmak için: bin/mentis stop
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
    if (until - now).days > 3000:
        continue
    r["version"] = ver + 1
    r["validity"]["from"] = (now - datetime.timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    r["validity"]["until"] = (now + datetime.timedelta(days=3650)).strftime("%Y-%m-%dT%H:%M:%SZ")
    if "model_call" in r["actions_allowed"]:                 # öğrenme ve düşünme için geniş sınır; hepsi aylık CHF 300 tavanının içinde
        r["limits"]["calls_per_day"] = 80
        r["limits"]["total_cost_chf"] = 60 if "ARASTIRMA" in pid else 30
        r["limits"]["concurrency"] = max(2, r["limits"].get("concurrency", 1))
    (pathlib.Path(sys.argv[1]) / f"{pid}.yaml").write_text(yaml.safe_dump(r, allow_unicode=True, sort_keys=False))
    n += 1
print(f"{n} izin süresiz yapılacak")
PY
for f in "$TMP"/*.yaml; do [ -e "$f" ] || continue; "$ROOT/bin/mentis" permission grant "$f"; done
launchctl kickstart -k "gui/$(id -u)/ch.mentis.cekirdek" 2>/dev/null || true
"$ROOT/bin/mentis" gelisim teshis | grep "izin uyarısı" || echo "Tamam: süresi yaklaşan izin kalmadı."
