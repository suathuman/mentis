#!/bin/bash
# Talep hattı (MBS-015) iç hat kaydını KULLANICI yazar: VEN-TALEP-HATTI (origin USER, aşama IC_HAT, ticari doğrulama zincirine girmez).
# Bu betik kendiliğinden çalışmaz; hat bu kayıt olmadan hiçbir görev üretmez. Önkoşul: göç 0044 (talep_kartlari) uygulanmış olmalı.
# Hiçbir şey göndermez, yayımlamaz, satın almaz. Geri alma: kaydı silmeyin; `mentis ventures stop VEN-TALEP-HATTI "iç hat kapatıldı"` hattı durdurur.
set -euo pipefail
M="${MENTIS_REPO:-$HOME/Mentis/mentis}"; H="${MENTIS_HOME:-$HOME/Library/Application Support/MENTIS}"; cd "$M"
grep -q "talep_hatti" kernel/rhythm.py || { echo "canlı kodda talep hattı yok (v22.7 değil): kaydedilmedi"; exit 1; }
bin/mentis --home "$H" ventures talep-hatti-kaydet
bin/mentis --home "$H" talep liste || true
