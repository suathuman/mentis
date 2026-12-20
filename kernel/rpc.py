"""Kontrol süreci ↔ işçi arasındaki Unix soketi protokolü: satır başına bir JSON nesnesi."""
from __future__ import annotations

import hashlib
import json
import socket
import tempfile
from pathlib import Path


def sock_path(home: Path | str) -> Path:
    """Soket yolu. macOS'ta AF_UNIX yolu ~104 bayt ile sınırlıdır; uzun ev dizininde soket,
    kullanıcıya özel geçici dizinde (TMPDIR, 0700) ev dizininin özetiyle adlandırılır."""
    p = Path(home) / "mentisd.sock"
    if len(str(p).encode()) <= 100:
        return p
    h = hashlib.sha256(str(Path(home).resolve()).encode()).hexdigest()[:16]
    return Path(tempfile.gettempdir()) / f"mentisd-{h}.sock"


class RpcError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code, self.message = code, message


class Unreachable(RpcError):
    def __init__(self, message: str):
        super().__init__("unreachable", message)


class Client:
    def __init__(self, sock_path: Path | str, timeout: float = 30.0):
        self.sock_path, self.timeout = str(sock_path), timeout
        self._sock = None
        self._f = None

    def _connect(self):
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(self.timeout)
        s.connect(self.sock_path)
        self._sock, self._f = s, s.makefile("rwb")

    def close(self):
        for x in (self._f, self._sock):
            try:
                if x:
                    x.close()
            except OSError:
                pass
        self._sock = self._f = None

    def call(self, method: str, **params):
        try:
            if self._sock is None:
                self._connect()
            self._f.write(json.dumps({"method": method, "params": params}).encode() + b"\n")
            self._f.flush()
            line = self._f.readline()
        except OSError as e:
            self.close()
            raise Unreachable(str(e)) from e
        if not line:
            self.close()
            raise Unreachable("bağlantı kapandı")
        resp = json.loads(line)
        if not resp.get("ok"):
            if resp["error"]["code"] == "salt_okuma":           # ADR-153: çekirdek disk tabanı yüzünden salt okumada; geçici, kalıcı ret değil
                raise Unreachable(resp["error"]["message"])
            raise RpcError(resp["error"]["code"], resp["error"]["message"])
        return resp.get("result")
