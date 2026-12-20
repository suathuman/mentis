#!/bin/bash
# O-2 imzası (MBS-009 §2). YALNIZ v16 canlıdayken çalıştır: v16 öncesi Gateway izin amacını ("yalniz:patch_propose") denetlemez ve izin
# CORE'un başka Codex çağrılarını da kapsardı. Betik bunu denetler; dosya bu commit'teki SHA ile eşleşmezse hiçbir şey kaydetmez.
set -euo pipefail
cd "$HOME/Mentis/mentis"
H="$HOME/Library/Application Support/MENTIS"
grep -q 'STRICT_PURPOSE = "yalniz:"' kernel/guardian/pdp.py || { echo "canlı kod v16 değil: O-2 imzalanmadı"; exit 1; }
shasum -a 256 -c <<'SUMS'
9c8bdff6afdca4d9af3ff95b1d2069c224a41e347e881a0ed8f37caa669986b9  ops/izin/PERM-CORE-MODEL-CODEX-YAMA.yaml
SUMS
bin/mentis --home "$H" permission grant ops/izin/PERM-CORE-MODEL-CODEX-YAMA.yaml
bin/mentis --home "$H" permission list | grep -i CODEX-YAMA || true
