"""Sahte sağlayıcı: AYRI süreçte çalışır, kendi etki günlüğünü tutar, dört arıza üretir.

Kipler (modes.json içinde yöntem başına FIFO kuyruk; boşsa "ok"):
  ok            işlemi yapar, yanıt verir
  do_then_drop  işlemi YAPAR, yanıt vermeden bağlantıyı kapatır   (yaptı — yanıt kayıp)
  drop          işlemi YAPMAZ, yanıt vermeden bağlantıyı kapatır  (yapmadı — yanıt kayıp)
  delay:<ms>    bekler, sonra yapar ve yanıt verir                (gecikme)
  reject        işlemi yapmaz, kesin "reddedildi" yanıtı verir
`down` dosyası varsa hiçbir isteğe yanıt vermez (ulaşılamaz).
"""
from __future__ import annotations

import hashlib
import json
import socketserver
import sys
import tempfile
import time
from pathlib import Path


def sock_for(d: Path | str) -> str:
    return str(Path(tempfile.gettempdir()) / ("fp-" + hashlib.sha256(str(Path(d).resolve()).encode()).hexdigest()[:16] + ".sock"))


def effects(d: Path | str) -> list[dict]:
    p = Path(d) / "effects.jsonl"
    return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []


def set_modes(d: Path | str, **queues) -> None:
    (Path(d) / "modes.json").write_text(json.dumps(queues))


def set_down(d: Path | str, down: bool) -> None:
    f = Path(d) / "down"
    if down:
        f.touch()
    else:
        f.unlink(missing_ok=True)


class State:
    def __init__(self, d: Path):
        self.d = d
        d.mkdir(parents=True, exist_ok=True)

    def next_mode(self, method: str) -> str:
        f = self.d / "modes.json"
        q = json.loads(f.read_text()) if f.exists() else {}
        lst = q.get(method) or []
        mode = lst.pop(0) if lst else "ok"
        q[method] = lst
        f.write_text(json.dumps(q))
        return mode

    def do(self, p: dict) -> dict:
        key = p.get("provider_key")
        if key:                                                # sağlayıcı anahtarı: aynı anahtar ikinci etki üretmez
            for e in effects(self.d):
                if e.get("provider_key") == key:
                    return {"status": "ok", "receipt_id": e["receipt_id"], "deduplicated": True}
        rid = f"RCPT-{len(effects(self.d)) + 1}"
        with open(self.d / "effects.jsonl", "a") as f:
            f.write(json.dumps({"receipt_id": rid, "action_id": p["action_id"], "provider_key": key, "tool": p["tool"],
                                "target": p.get("target"), "body_sha": hashlib.sha256(json.dumps(p.get("payload"), sort_keys=True).encode()).hexdigest()}) + "\n")
        return {"status": "ok", "receipt_id": rid}

    def handle(self, req: dict) -> dict | None:
        if (self.d / "down").exists():
            return None
        m, p = req["method"], req.get("params") or {}
        mode = self.next_mode(m)
        if m == "query":
            if mode in ("drop", "do_then_drop"):
                return None
            hit = [e for e in effects(self.d) if e["action_id"] == p["action_id"]]
            return {"ok": True, "result": {"found": bool(hit), "receipt_id": hit[0]["receipt_id"] if hit else None}}
        if mode == "drop":
            return None
        if mode == "reject":
            return {"ok": True, "result": {"status": "rejected"}}
        if mode.startswith("delay:"):
            time.sleep(int(mode.split(":")[1]) / 1000)
        res = self.do(p)
        if mode == "do_then_drop":
            return None
        return {"ok": True, "result": res}


def serve(d: Path) -> None:
    state = State(d)
    path = sock_for(d)
    Path(path).unlink(missing_ok=True)

    class H(socketserver.StreamRequestHandler):
        def handle(self):
            for line in self.rfile:
                resp = state.handle(json.loads(line))
                if resp is None:
                    return                                     # yanıtsız kapat
                self.wfile.write(json.dumps(resp).encode() + b"\n")
                self.wfile.flush()

    with socketserver.UnixStreamServer(path, H) as s:
        print("fake provider hazır", flush=True)
        s.serve_forever(poll_interval=0.05)


if __name__ == "__main__":
    serve(Path(sys.argv[1]))
