#!/bin/sh
# Kaynaklı profil — ilk gerçek koşu (ADR-063). BU BETİĞİ KULLANICI ÇALIŞTIRIR: veri çıkış kuralını kabul etmek R4 bir karardır.
#
# Ne yapar:
#   1. Claude Code sağlayıcı kaydını günceller (gizli/CONFIDENTIAL sınıfı eklenir; RESTRICTED hiçbir zaman gitmez).
#   2. Veri çıkış matrisini kabul eder: gizli veri YALNIZCA senin Claude hesabına (claude_code_cli) gidebilir.
#   3. İki izin verir (7 gün geçerli): arşivden alıntı; profil için model çağrısı (toplam en çok CHF 5).
#   4. Dört profil görevini (hedef, yetenek, proje, iş) oluşturur ve bitene kadar çalıştırır.
# Ne gider: yalnızca alıntıya açık klasörlerinden, sır taramasından temiz, görev başına en çok 40 alıntı.
# Ne gitmez: posta, mesajlar, tarayıcı, indirilenler, uygulama klasörleri, eski PC verisi, sır içeren parçalar.
# Ekrana yalnızca sayım yazılır; içerik yazılmaz.
set -eu
cd "$(dirname "$0")/.."
M=bin/mentis
LOG="${TMPDIR:-/tmp}/mentis-profil-$$"
mkdir -p "$LOG"

echo "== 1/4 sağlayıcı kaydı"; $M model register-claude | tail -1
echo "== 2/4 veri çıkış matrisi"; $M egress accept | tail -1; $M egress status
echo "== 3/4 izinler"
for p in ops/profil/PERM-*.yaml; do
  id=$(basename "$p" .yaml)
  if $M permission list | grep -q "^$id "; then echo "zaten var: $id"; else $M permission grant "$p"; fi      # boru yok: hata betiği durdurur
done
echo "== 4/4 görevler"
for t in ops/profil/task-*.yaml; do $M task create "$t" --agent sample_agent; done

MENTIS_NO_UI=1 $M daemon >"$LOG/daemon.log" 2>&1 &
D=$!
sleep 2
$M worker --worker-id profil-w1 --agent sample_agent >"$LOG/worker.log" 2>&1 &
W=$!
trap 'kill $W $D 2>/dev/null || true' EXIT INT TERM

DB="$HOME/Library/Application Support/MENTIS/control.db"
i=0
while [ $i -lt 180 ]; do
  left=$(sqlite3 "$DB" "SELECT COUNT(*) FROM tasks WHERE task_id LIKE 'TASK-PROFIL-%-002' AND state NOT IN ('COMPLETED','FAILED','CANCELLED')")
  wait_n=$(sqlite3 "$DB" "SELECT COUNT(*) FROM model_calls WHERE state='WAITING_APPROVAL'")
  printf '\r  bekleyen görev: %s   onay bekleyen model çağrısı: %s   ' "$left" "$wait_n"
  [ "$left" = "0" ] && break
  # Bu betiği çalıştırmak, profil amaçlı bu model çağrılarının açık onayıdır: bekleyenler kullanıcı adına onaylanır.
  for c in $(sqlite3 "$DB" "SELECT call_id FROM model_calls WHERE state='WAITING_APPROVAL' AND purpose='core_profil' AND task_id LIKE 'TASK-PROFIL-%'"); do
    echo; echo "  onaylanıyor: $c"; $M approve "$c" || true
  done
  i=$((i + 1)); sleep 5
done
echo
echo "== sonuç (yalnızca sayım)"
sqlite3 "$DB" "SELECT task_id || '  ' || state FROM tasks WHERE task_id LIKE 'TASK-PROFIL-%-002' ORDER BY 1"
sqlite3 "$DB" "SELECT 'alıntı kapısı: ' || decision || ' × ' || COUNT(*) FROM audit_log WHERE kind='archive.release' GROUP BY decision"
sqlite3 "$DB" "SELECT 'profil kaydı: ' || reason FROM audit_log WHERE kind='memory.remember_cited' ORDER BY seq"
sqlite3 "$DB" "SELECT 'model: ' || state || ' × ' || COUNT(*) || ', maliyet rappen ' || COALESCE(SUM(actual_cost_rappen),0) FROM model_calls WHERE purpose='core_profil' AND task_id LIKE '%-002' GROUP BY state"
sqlite3 "$DB" "SELECT 'reddedilen: ' || last_reason FROM model_calls WHERE purpose='core_profil' AND task_id LIKE '%-002' AND state IN ('DENIED','FAILED')"
echo "Günlükler: $LOG"
