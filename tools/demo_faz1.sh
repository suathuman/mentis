#!/bin/sh
# Faz 1 gösterimi — GERÇEK kimlik doğrulamayla (Touch ID / oturum parolası). Adım adım: docs/faz-1-gosterim.md
# Kullanım: tools/demo_faz1.sh [ev-dizini] [proje-klasörü]
#   ev-dizini verilmezse ~/Library/Application Support/MENTIS kullanılır.
set -eu
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
M="$ROOT/bin/mentis"
if [ "${1:-}" != "" ]; then export MENTIS_HOME="$1"; fi
HOME_DIR="${MENTIS_HOME:-$HOME/Library/Application Support/MENTIS}"
PROJECT="${2:-$HOME/mentis-demo-proje}"
pause() { printf '\n>>> %s\n    (devam için Enter) ' "$1"; read -r _; }

if [ ! -f "$HOME_DIR/control.db" ]; then
  pause "1/7 Kurulum. KURTARMA ANAHTARI bir kez gösterilecek; kâğıda yazmaya hazır ol."
  "$M" init
  pause "Kurtarma anahtarını yazdın mı? Bu pencereyi sonra temizle (Cmd+K)."
fi
mkdir -p "$PROJECT"
pause "2/7 Proje kökü kaydı ($PROJECT). Kimlik doğrulama istenecek."
"$M" goal add "$ROOT/demo/goal.yaml"
"$M" project add PRJ-DEMO "$PROJECT"
FROM="$(date -u -v-1M +%Y-%m-%dT%H:%M:%SZ)"; UNTIL="$(date -u -v+7d +%Y-%m-%dT%H:%M:%SZ)"
PERM="$(mktemp -t mentis-perm).yaml"
sed -e "s/__FROM__/$FROM/" -e "s/__UNTIL__/$UNTIL/" "$ROOT/demo/permission.template.yaml" > "$PERM"
pause "3/7 İzin: yalnızca PRJ-DEMO/notlar/ altına dosya yazma, 7 gün. Kimlik doğrulama istenecek."
"$M" permission grant "$PERM"
pause "4/7 Görev oluşturulacak ve kontrol süreci ile işçi başlatılacak."
"$M" task create "$ROOT/demo/task.yaml"
"$M" daemon > "$HOME_DIR/mentisd.log" 2>&1 &
DPID=$!
sleep 2
"$M" worker > "$HOME_DIR/worker.log" 2>&1 &
WPID=$!
trap 'kill $DPID $WPID 2>/dev/null || true' EXIT
sleep 3
"$M" ui || true
pause "5/7 Ekranda 'Onay bekleyenler' altında dosya yazma eylemini gör. İçeriği oku, 'Onayla'ya bas, kimliğini doğrula."
sleep 2
echo "6/7 Sonuç:"
"$M" status
echo "--- yazılan dosya:"; cat "$PROJECT/notlar/faz1.md" 2>/dev/null || echo "(dosya yok: onay verilmedi ya da görev tamamlanmadı)"
echo "--- gerçekleşen yazmalar (tam bir satır olmalı):"; cat "$HOME_DIR/effects.log" 2>/dev/null || true
pause "7/7 İsteğe bağlı çökme denemesi: başka bir pencerede 'kill -9 $DPID' ve 'kill -9 $WPID' ile öldür, sonra '$M daemon' ve '$M worker' ile yeniden başlat. Bitince Enter."
"$M" audit verify
