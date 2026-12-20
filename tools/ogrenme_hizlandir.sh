#!/bin/sh
# Öğrenmeyi hızlandırır: araştırma izninin GÜNLÜK ÇAĞRI sınırını 80'den 400'e çıkarır (kanal çalışması + ölçüm + öğrenme aynı sınırı paylaşıyor).
# Yetki işlemi olduğu için SEN çalıştırırsın:   ! ~/Mentis/mentis/tools/ogrenme_hizlandir.sh
# Değişmeyenler: 30 günlük tutar sınırı (CHF 60), sağlayıcı, veri sınıfı (yalnız herkese açık), aylık toplam CHF 300 tavanı.
# Geri almak için aynı dosyada 400 yerine 80 yazıp yeniden çalıştır. Her şeyi durdurmak için: bin/mentis stop
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMP="$(mktemp -d)"
"$ROOT/.venv/bin/python" - "$TMP" <<'PY'
import datetime, json, sqlite3, sys, pathlib, yaml
home = pathlib.Path.home() / "Library/Application Support/MENTIS/control.db"
db = sqlite3.connect(f"file:{home}?mode=ro", uri=True)
pid = "PERM-VENTURES-MODEL-ARASTIRMA"
ver, rj = db.execute("SELECT version, record_json FROM permissions WHERE permission_id=? AND revoked_ms IS NULL ORDER BY version DESC LIMIT 1", (pid,)).fetchone()
r = json.loads(rj)
if r["limits"]["calls_per_day"] >= 400:
    print("Zaten 400 ya da üstü; değişiklik yok.")
    sys.exit(0)
now = datetime.datetime.now(datetime.UTC).replace(microsecond=0)
r["version"] = ver + 1
r["validity"]["from"] = (now - datetime.timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
r["limits"]["calls_per_day"] = 400
(pathlib.Path(sys.argv[1]) / f"{pid}.yaml").write_text(yaml.safe_dump(r, allow_unicode=True, sort_keys=False))
print("Araştırma izni: günde 80 → 400 çağrı (tutar sınırı CHF 60 / 30 gün aynı)")
PY
for f in "$TMP"/*.yaml; do [ -e "$f" ] || continue; "$ROOT/bin/mentis" permission grant "$f"; done
"$ROOT/bin/mentis" calis durum
