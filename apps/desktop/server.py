"""Asgari 2D ekranın yerel sunucusu (G31). Yalnızca 127.0.0.1'i dinler.

Koruma: rastgele oturum belirteci (her API çağrısında zorunlu), Host başlığı denetimi (DNS rebinding),
durum değiştiren çağrılarda Origin denetimi. Sayfa hiçbir durumu tarayıcıda saklamaz.
Onay: sunucu imzalayıcıyı çağırır (Touch ID / parola); yanıt ancak arka uç kaydı oluştuktan sonra döner.
"""
from __future__ import annotations

import hmac
import json
import os
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from kernel import observability
from kernel.gateways.action import GatewayError
from kernel.guardian import signer as signer_mod
from kernel.guardian import stop
from kernel.guardian.approval import ApprovalRejected

PAGE = Path(__file__).with_name("index.html")


def start(daemon) -> dict:
    token = secrets.token_urlsafe(32)

    class H(BaseHTTPRequestHandler):
        server_version = "mentis-ui"

        def log_message(self, *a):
            pass

        def _send(self, code: int, body: bytes, ctype: str = "application/json; charset=utf-8", extra: dict | None = None):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'unsafe-inline'; frame-ancestors 'none'")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code: int, obj: dict):
            self._send(code, json.dumps(obj, ensure_ascii=False).encode())

        def _host_ok(self) -> bool:
            port = self.server.server_address[1]
            return self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")

        def _authed(self) -> bool:
            got = self.headers.get("X-Mentis-Token") or ""
            cookie = self.headers.get("Cookie") or ""
            for part in cookie.split(";"):
                k, _, v = part.strip().partition("=")
                if k == "mentis_session":
                    got = got or v
            return hmac.compare_digest(got, token)

        def do_GET(self):
            if not self._host_ok():
                return self._json(403, {"error": "host"})
            path, _, query = self.path.partition("?")
            if path == "/":
                if query == f"t={token}":                      # ilk açılış: belirteci çereze al, adresten temizle
                    return self._send(303, b"", extra={"Location": "/", "Set-Cookie": f"mentis_session={token}; HttpOnly; SameSite=Strict; Path=/"})
                if not self._authed():
                    return self._send(401, "Oturum yok. Terminalde `mentis ui` ile aç.".encode(), "text/plain; charset=utf-8")
                return self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
            if not self._authed():
                return self._json(401, {"error": "auth"})
            if path == "/api/state":
                core = daemon.core()
                return self._json(200, observability.snapshot(core.conn, core.clock, core.keys))
            self._json(404, {"error": "not_found"})

        def do_POST(self):
            port = self.server.server_address[1]
            if not self._host_ok() or not self._authed():
                return self._json(403, {"error": "auth"})
            if self.headers.get("Origin") not in (f"http://127.0.0.1:{port}", f"http://localhost:{port}"):
                return self._json(403, {"error": "origin"})
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
            except ValueError:
                return self._json(400, {"error": "bad_json"})
            core = daemon.core()
            try:
                if self.path == "/api/approve":
                    aid = body["action_id"]
                    shown = [a for a in observability.snapshot(core.conn, core.clock, core.keys)["approvals"] if a["action_id"] == aid]
                    if not shown or shown[0]["payload_truncated"]:
                        return self._json(200, {"ok": False, "code": "not_fully_shown",
                                                "error": "İçeriğin tamamı ekranda gösterilemiyor; terminalde `mentis approve` ile tamamını görüp onayla."})
                    s = signer_mod.signer_for(core.home)
                    if aid.startswith("ACT-MODEL-"):           # model çağrısı onayı
                        out = core.model.approve(aid, s.sign(core.model.approval_template(aid, s.device_id), reason="MENTIS: model çağrısı"))
                        apr = core.conn.execute("SELECT approval_id FROM model_calls WHERE call_id=?", (aid,)).fetchone()["approval_id"]
                        return self._json(200, {"ok": True, "state": out["state"], "approval_id": apr})
                    v = core.gateway.view(aid)
                    signed = s.sign(core.gateway.approval_template(aid, s.device_id),
                                    reason=f"MENTIS: {v['tool']} → {v['target_ref']} ({v['risk']})")
                    out = core.gateway.approve(aid, signed)   # dönüş: arka uç kaydı oluştuktan SONRA
                    rec = core.gateway.get(aid)
                    return self._json(200, {"ok": True, "state": out["state"], "approval_id": rec["authorization"]["approval_id"]})
                if self.path == "/api/reject":
                    out = core.gateway.reject(body["action_id"], actor="user:screen")
                    return self._json(200, {"ok": True, "state": out["state"]})
                if self.path == "/api/stop":
                    sid = stop.stop(core.conn, core.clock, "GLOBAL", actor="user:screen", reason="ekrandan durduruldu")
                    return self._json(200, {"ok": True, "stop_id": sid})
            except signer_mod.UserCancelled as e:
                return self._json(200, {"ok": False, "code": "cancelled", "error": str(e)})
            except (ApprovalRejected, GatewayError) as e:
                return self._json(200, {"ok": False, "code": e.code, "error": str(e)})
            except (signer_mod.SignerError, KeyError) as e:
                return self._json(200, {"ok": False, "code": "error", "error": str(e)})
            self._json(404, {"error": "not_found"})

    srv = ThreadingHTTPServer(("127.0.0.1", int(os.environ.get("MENTIS_UI_PORT", "0"))), H)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
    info = {"port": srv.server_address[1], "token": token, "url": f"http://127.0.0.1:{srv.server_address[1]}/?t={token}", "pid": os.getpid()}
    f = Path(daemon.home) / "ui.json"
    fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as fh:
        json.dump(info, fh)
    daemon._ui = srv
    return info
