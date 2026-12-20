#!/bin/bash
# Apify için kullanıcı imzası (ADR-144). Dosyalar bu commit'teki SHA-256 ile eşleşmezse hiçbir şey kaydetmez.
set -euo pipefail
# MBS-010 §5: yeni kısıtlı anahtar Anahtar Zinciri'ne yazılmadan ve canlı kod v17 olmadan izin etkinleştirilmez.
grep -q "ACCEPTED = " "$HOME/Mentis/mentis/kernel/capability_factory/apify.py" || { echo "canlı kod v17 değil: Apify izni imzalanmadı"; exit 1; }
cd "$HOME/Mentis/mentis"
H="$HOME/Library/Application Support/MENTIS"
shasum -a 256 -c <<'SUMS'
fefe05e2719cafed6ed7bcc0b2daeb327c25ae7f277e8eab1dff2710cc9da87a  kernel/capability_factory/manifests/apify.run_actor.yaml
b67e7ceeb26de612d0c220f409df7060d55d5df0ae997a5280d97fdc931fc4bb  ops/apify/PERM-VENTURES-APIFY.yaml
SUMS
bin/mentis --home "$H" tool register kernel/capability_factory/manifests/apify.run_actor.yaml
bin/mentis --home "$H" permission grant ops/apify/PERM-VENTURES-APIFY.yaml
bin/mentis --home "$H" permission list | grep -i apify || true
