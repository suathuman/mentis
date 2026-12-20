#!/bin/bash
# Göç 43'ten 42'ye geri dönüş (ADR-139). Yeni sürümün yazdığı kayıtlar SESSİZCE kaybolmasın diye önce dışa aktarılır ve doğrulanır,
# sonra MBS-003A4-geri-donus-0043.sql uygulanır. Servis DURMUŞ olmalı. Kullanım: MBS-004-geri-donus-0043.sh <control.db> <disa-aktarim-dizini>
set -euo pipefail
DB="$1"; OUT="$2"; H="$(cd "$(dirname "$0")" && pwd)"
dur() { echo "DUR: $*" >&2; exit 1; }
[ -f "$DB" ] || dur "veritabanı yok"
[ ! -e "$OUT" ] || dur "dışa aktarım dizini zaten var (üzerine yazılmaz): $OUT"
[ "$(sqlite3 "$DB" 'SELECT MAX(version) FROM schema_migrations')" = 43 ] || dur "şema 43 değil"
if [ -z "${GERI_TEST:-}" ] && pgrep -f "apps[.]cli[.]main|workers[.]mac_local|local_controller" >/dev/null; then dur "MENTIS servisi çalışıyor: önce durdur"; fi
mkdir -p "$OUT"; chmod 700 "$OUT"
sqlite3 "$DB" ".dump experiment_usage" > "$OUT/experiment_usage.sql"
sqlite3 -header -csv "$DB" "SELECT call_id, reserved_input_tokens, dispatched_ms FROM model_calls WHERE reserved_input_tokens IS NOT NULL OR dispatched_ms IS NOT NULL" > "$OUT/model_calls_rezervasyon.csv"
n_exp=$(sqlite3 "$DB" "SELECT COUNT(*) FROM experiment_usage"); n_mc=$(sqlite3 "$DB" "SELECT COUNT(*) FROM model_calls WHERE reserved_input_tokens IS NOT NULL OR dispatched_ms IS NOT NULL")
[ "$(grep -c '^INSERT INTO' "$OUT/experiment_usage.sql" || true)" = "$n_exp" ] || dur "deney kayıtları eksik aktarıldı"
[ "$(($(wc -l < "$OUT/model_calls_rezervasyon.csv") - $( [ "$n_mc" -gt 0 ] && echo 1 || echo 0 )))" = "$n_mc" ] || dur "rezervasyon kayıtları eksik aktarıldı"
shasum -a 256 "$OUT"/* > "$OUT/SHA256SUMS"
echo "dışa aktarıldı: $n_exp deney kaydı, $n_mc rezervasyonlu çağrı → $OUT"
sqlite3 "$DB" < "$H/MBS-003A4-geri-donus-0043.sql"
[ "$(sqlite3 "$DB" 'SELECT MAX(version) FROM schema_migrations')" = 42 ] || dur "geri dönüş sonrası şema 42 değil"
[ "$(sqlite3 "$DB" 'PRAGMA integrity_check')" = ok ] || dur "bütünlük denetimi"
echo "GERİ DÖNÜLDÜ: şema 42. Dışa aktarılan kayıtlar yeniden göçte elle geri yüklenebilir (experiment_usage.sql)."
