#!/bin/bash
# Otonom mühendislik ritmini KULLANICI imzasıyla kaydeder. Yalnız v20b (oto_muhendislik üreteci) canlıdayken; dosya özeti tutmazsa hiçbir şey kaydedilmez.
set -euo pipefail
M="$HOME/Mentis/mentis"; H="$HOME/Library/Application Support/MENTIS"; cd "$M"
grep -q '"oto_muhendislik"' kernel/rhythm.py || { echo "canlı kodda oto_muhendislik üreteci yok: kaydedilmedi"; exit 1; }
F=ops/ritim/RTM-OTO-MUHENDISLIK.yaml
echo "$(cat ops/ritim/RTM-OTO-MUHENDISLIK.yaml.sha256)  $F" | shasum -a 256 -c
bin/mentis --home "$H" rhythm add "$F"
bin/mentis --home "$H" rhythm list 2>/dev/null | grep -A2 "RTM-OTO-MUHENDISLIK" || true
