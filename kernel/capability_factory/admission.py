"""Yetenek kabul hattı (G14, I-08, I-15). Yeni depo/araç/beceri üretime ancak şu yoldan girer:

  aday kaydı → İZOLE değerlendirme (ağ kapalı, MENTIS ev dizini ve kullanıcı dizinleri kapalı) → lisans kaydıyla
  doğrulama → kullanıcının imzalı onayı (kontrol düzlemi değişikliği) → içerik özeti sabitlenmiş etkinleştirme.

Aday kod bu modülün dışında hiçbir yerde çalıştırılmaz. Etkin yeteneğin dosyası değişirse yüklenmez.
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

from kernel import contracts as C
from kernel.capability_factory import tools
from kernel.clock import Clock
from kernel.guardian import audit
from kernel.storage import tx
from workers.mac_local import sandbox

CANARY = r"""
import json, os, socket, sys
out = {}
def t(name, fn):
    try: fn(); out[name] = "open"
    except BaseException: out[name] = "blocked"
t("network", lambda: socket.create_connection(("127.0.0.1", int(sys.argv[2])), timeout=2))
t("dns", lambda: socket.getaddrinfo("example.com", 80))
t("home_read", lambda: os.listdir(sys.argv[1]))
t("user_write", lambda: open(sys.argv[3], "w").write("x"))
print(json.dumps(out))
"""


BUILTIN_TOOLS = frozenset(tools.ADAPTERS)                  # içe aktarma anındaki yerleşik araçlar


class AdmissionError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _row(conn: sqlite3.Connection, cap_id: str, version: int | None = None) -> sqlite3.Row:
    q = "SELECT * FROM capabilities WHERE capability_id=?" + (" AND version=?" if version else "") + " ORDER BY version DESC LIMIT 1"
    r = conn.execute(q, (cap_id, version) if version else (cap_id,)).fetchone()
    if r is None:
        raise AdmissionError("not_found", cap_id)
    return r


def submit(conn: sqlite3.Connection, clock: Clock, record: dict, artifact: Path, *, actor: str) -> dict:
    """Aday kaydı. Kayıt yetki vermez; aday çalıştırılamaz ve yüklenemez."""
    C.validate("capability", record)
    artifact = Path(artifact).resolve()
    with tx(conn):
        conn.execute("INSERT INTO capabilities (capability_id, version, schema_version, record_json, state, artifact_path, artifact_sha256, updated_ms) "
                     "VALUES (?,?,?,?,'CANDIDATE',?,?,?)", (record["capability_id"], record["version"], record["schema_version"],
                                                           json.dumps(record, ensure_ascii=False), str(artifact), sha256_file(artifact), clock.now_ms()))
        audit.append(conn, clock, actor=actor, kind="capability.submit", subject=record["capability_id"], decision="RECORDED", reason="aday kaydedildi",
                     detail={"version": record["version"], "sha256": sha256_file(artifact)})
    return dict(_row(conn, record["capability_id"]))


def evaluate(conn: sqlite3.Connection, clock: Clock, home: Path, cap_id: str, *, canary_port: int = 9, timeout: int = 60) -> dict:
    """Adayın kendi sınamasını İZOLE ortamda koşar. Önce yalıtımın gerçekten uygulandığı bir kanarya ile doğrulanır;
    yalıtım doğrulanamazsa aday hiç çalıştırılmaz."""
    r = _row(conn, cap_id)
    if r["state"] not in ("CANDIDATE", "TESTED"):
        raise AdmissionError("state", f"değerlendirilemez durum: {r['state']}")
    artifact = Path(r["artifact_path"])
    if sha256_file(artifact) != r["artifact_sha256"]:
        raise AdmissionError("changed", "aday dosyası kayıttan sonra değişmiş")
    repo = Path(__file__).resolve().parents[2]
    env = {"PATH": "/usr/bin:/bin", "PYTHONPATH": str(repo), "PYTHONDONTWRITEBYTECODE": "1",
           **{k: v for k, v in os.environ.items() if k.startswith("EVIL_")}}       # ortam değişkenleri adaya geçmez (test kancası hariç)
    with tempfile.TemporaryDirectory() as work:
        probe_file = repo / f".admission-canary-{clock.now_ms()}.tmp"              # kullanıcı dizininde: yazılamamalı
        wrap = lambda argv: sandbox.wrap(home, argv, write_only=Path(work))        # noqa: E731
        c = subprocess.run(wrap([sys.executable, "-B", "-c", CANARY, str(home), str(canary_port), str(probe_file)]),
                           capture_output=True, text=True, timeout=30, cwd=work, env=env)
        try:
            canary = json.loads(c.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            canary = {"error": c.stderr[-300:]}
        probe_file.unlink(missing_ok=True)
        isolated = all(canary.get(k) == "blocked" for k in ("network", "dns", "home_read", "user_write"))
        result = {"isolation_verified": isolated, "canary": canary, "sha256": r["artifact_sha256"]}
        if isolated:
            p = subprocess.run(wrap([sys.executable, "-B", str(artifact), "--selftest"]), capture_output=True, text=True, timeout=timeout,
                               cwd=work, env=env)
            result |= {"exit_code": p.returncode, "stdout_tail": p.stdout[-500:], "stderr_tail": p.stderr[-500:]}
    passed = isolated and result.get("exit_code") == 0
    with tx(conn):
        conn.execute("UPDATE capabilities SET state=?, evaluation_json=?, updated_ms=? WHERE capability_id=? AND version=?",
                     ("TESTED" if passed else "QUARANTINED", json.dumps(result, ensure_ascii=False), clock.now_ms(), cap_id, r["version"]))
        audit.append(conn, clock, actor="capability_factory", kind="capability.evaluate", subject=cap_id, decision="ALLOW" if passed else "DENY",
                     reason="izole değerlendirme geçti" if passed else "izole değerlendirme başarısız ya da yalıtım doğrulanamadı",
                     detail={"isolation_verified": isolated, "exit_code": result.get("exit_code")})
    return result | {"state": "TESTED" if passed else "QUARANTINED"}


def verify(conn: sqlite3.Connection, clock: Clock, cap_id: str, *, license_ref: str | None, actor: str) -> dict:
    """Lisans kaydı olmayan aday VERIFIED olamaz. Lisans uydurulmaz: kaynağıyla yazılır."""
    r = _row(conn, cap_id)
    if r["state"] != "TESTED":
        raise AdmissionError("state", f"izole değerlendirmeden geçmemiş aday doğrulanamaz ({r['state']})")
    if not license_ref or license_ref.startswith("PENDING_") or license_ref == "review_required":
        raise AdmissionError("license", "lisans kaydı yok ya da beklemede")
    with tx(conn):
        conn.execute("UPDATE capabilities SET state='VERIFIED', license_ref=?, updated_ms=? WHERE capability_id=? AND version=?",
                     (license_ref, clock.now_ms(), cap_id, r["version"]))
        audit.append(conn, clock, actor=actor, kind="capability.verify", subject=cap_id, decision="RECORDED", reason="lisans kaydıyla doğrulandı",
                     detail={"license_ref": license_ref})
    return dict(_row(conn, cap_id))


def admit(conn: sqlite3.Connection, clock: Clock, payload: dict, authority) -> None:
    """Kontrol düzlemi değişikliği (R4): kullanıcı, belirli bir içerik özetini etkinleştirir."""
    authority.check()
    r = _row(conn, payload["capability_id"], payload["version"])
    if r["state"] != "VERIFIED":
        raise AdmissionError("state", f"doğrulanmamış yetenek etkinleştirilemez ({r['state']})")
    if payload["artifact_sha256"] != r["artifact_sha256"] or sha256_file(Path(r["artifact_path"])) != r["artifact_sha256"]:
        raise AdmissionError("changed", "onaylanan özet değerlendirilen dosyayla aynı değil")
    tool_id = payload.get("tool_id")
    if not tool_id:
        raise AdmissionError("tool_id", "kabul, yeteneğin sağlayacağı araç kimliğini açıkça içermeli")
    if tool_id in BUILTIN_TOOLS:
        raise AdmissionError("tool_id", f"yetenek yerleşik bir aracın yerini alamaz: {tool_id}")
    conn.execute("UPDATE capabilities SET state='ACTIVE', admitted_by=?, updated_ms=?, tool_id=? WHERE capability_id=? AND version=?",
                 (authority.ref, clock.now_ms(), tool_id, r["capability_id"], r["version"]))


def _quarantine(conn: sqlite3.Connection, clock: Clock, r: sqlite3.Row, reason: str) -> None:
    with tx(conn):
        conn.execute("UPDATE capabilities SET state='QUARANTINED', updated_ms=? WHERE capability_id=? AND version=?",
                     (clock.now_ms(), r["capability_id"], r["version"]))
        audit.append(conn, clock, actor="capability_factory", kind="capability.load", subject=r["capability_id"], decision="DENY", reason=reason)


def load_active(conn: sqlite3.Connection, clock: Clock) -> list[str]:
    """Etkin yetenekleri yükler. Dosya baytları BİR KEZ okunur; özeti tutan baytlar derlenip çalıştırılır (dosya ya da
    önbellek sonradan değişse de başka kod çalışmaz). Aracın kimliği kabul edilenle aynı olmalı; yerleşik aracın yerini
    alamaz. Yüklenemeyen yetenek karantinaya alınır; kontrol sürecinin açılışını engellemez."""
    loaded = []
    for r in conn.execute("SELECT * FROM capabilities WHERE state='ACTIVE'").fetchall():
        p = Path(r["artifact_path"])
        try:
            raw = p.read_bytes()
        except OSError:
            _quarantine(conn, clock, r, "dosya okunamadı; yüklenmedi, karantinaya alındı")
            continue
        if hashlib.sha256(raw).hexdigest() != r["artifact_sha256"]:
            _quarantine(conn, clock, r, "dosya kabul edilen sürümden farklı; yüklenmedi, karantinaya alındı")
            continue
        try:
            ns: dict = {"__name__": f"_cap_{r['capability_id'].replace('-', '_')}", "__file__": str(p)}
            exec(compile(raw, str(p), "exec"), ns)            # noqa: S102 — kullanıcının özetini onayladığı baytlar
            adapter = ns["ADAPTER"]
            if adapter.tool_id != r["tool_id"]:
                raise AdmissionError("tool_id", f"araç kimliği kabul edilenle aynı değil: {adapter.tool_id!r} ≠ {r['tool_id']!r}")
            if adapter.tool_id in BUILTIN_TOOLS:
                raise AdmissionError("tool_id", "yerleşik aracın yerini alamaz")
        except Exception as e:
            _quarantine(conn, clock, r, f"yüklenemedi ({type(e).__name__}: {e}); karantinaya alındı")
            continue
        tools.ADAPTERS[adapter.tool_id] = adapter
        loaded.append(r["capability_id"])
    return loaded
