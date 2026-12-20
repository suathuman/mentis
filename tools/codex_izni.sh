#!/bin/sh
# MENTIS'e ikinci yazan modeli açar: OpenAI Codex CLI, senin ChatGPT aboneliğinle (giriş zaten yapılmış). Yeni ücret DOĞURMAZ: API anahtarı kullanılmaz,
# kullanım aboneliğinin Codex kotasından düşer. Yeni sağlayıcı ve yeni yetki olduğu için SEN çalıştırırsın:
#   ! ~/Mentis/mentis/tools/codex_izni.sh
# Ne yapar:
#  1. Codex sağlayıcısını kaydeder: MENTIS ona yalnız PUBLIC ve INTERNAL veri gönderir (kişisel arşiv, profil, müşteri verisi gönderilmez). Codex bir macOS
#     kafesinde çalışır: ev klasörünü ve SSD'yi okuyamaz, komut çalıştıramaz (13.11.2026'da zararsız bir işaret dosyasıyla denendi).
#  2. VENTURES alanına izin verir: günde en çok 300 çağrı; kanal notları ve ara sentezler Claude yerine önce Codex'e gider.
#  3. Bu, ChatGPT aboneliğinin Codex kotasından düşer. MENTIS'in günlük payı temkinli başlar: 1 milyon giriş belirteci (bir gün gözledikten sonra artırılabilir).
#  4. Kuyrukta bekleyen ve hiç başlamamış Claude not görevlerini Codex'e yönlendirir.
# Geri almak için: bin/mentis permission revoke PERM-VENTURES-MODEL-CODEX   ·   Her şeyi durdurmak için: bin/mentis stop --global
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
codex login status 2>&1 | grep -q "ChatGPT" || { echo "Codex ChatGPT girişi bulunamadı: önce 'codex login'"; exit 1; }
"$ROOT/bin/mentis" model register-codex || echo "(atlandı: sağlayıcı zaten kayıtlı olabilir)"
"$ROOT/bin/mentis" permission grant "$ROOT/ops/codex/PERM-VENTURES-MODEL-CODEX.yaml"
launchctl kickstart -k "gui/$(id -u)/ch.mentis.cekirdek" 2>/dev/null || true
sleep 3
"$ROOT/bin/mentis" calis yonlendir || true
"$ROOT/bin/mentis" model providers
