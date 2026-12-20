"""Anahtar hiyerarşisi (ADR-039, G44).

Kök anahtar Mac anahtar deposundadır (veritabanında DEĞİL). Veri anahtarları amaç başına rastgeledir ve
iki kez sarılır: kök anahtarla (günlük kullanım) ve kurtarma anahtarıyla (Mac kaybı). Kurtarma anahtarı
kurulumda bir kez gösterilir; MENTIS onu hiçbir yere yazmaz.
"""
from __future__ import annotations

import base64
import hashlib
import os
import sqlite3
import subprocess
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from kernel.clock import Clock
from kernel.storage import tx

PURPOSES = ("control_payloads", "backup", "tombstones")


class KeyError_(Exception):
    pass


class WrongKey(KeyError_):
    pass


class KeyStore:
    """Kök anahtarın durduğu yer. Üretimde macOS Keychain; testte dosya."""

    def get(self) -> bytes | None:
        raise NotImplementedError

    def put(self, key: bytes) -> None:
        raise NotImplementedError

    def get_counter(self, name: str) -> int:
        """Veritabanından BAĞIMSIZ saklanan tekdüze sayaç (ör. görülen en yüksek yedek sıra numarası)."""
        raise NotImplementedError

    def put_counter(self, name: str, value: int) -> None:
        raise NotImplementedError


class FileKeyStore(KeyStore):
    """Yalnızca test ve temiz hesap tatbikatı için: kök anahtar 0600 bir dosyada."""

    def __init__(self, path: Path):
        self.path = Path(path)

    def get(self):
        return self.path.read_bytes() if self.path.exists() else None

    def put(self, key: bytes):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(key)

    def get_counter(self, name):
        p = self.path.with_name(f"{self.path.name}.{name}")
        return int(p.read_text()) if p.exists() else 0

    def put_counter(self, name, value):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.with_name(f"{self.path.name}.{name}").write_text(str(int(value)))


class MacKeychainStore(KeyStore):
    """macOS oturum anahtar zinciri (`security` aracı). Aynı kullanıcıdaki süreçler okuyabilir (O-46, O-47)."""

    def __init__(self, home: Path):
        self.account = "root-key:" + hashlib.sha256(str(Path(home).resolve()).encode()).hexdigest()[:16]

    def get(self):
        r = subprocess.run(["/usr/bin/security", "find-generic-password", "-s", "MENTIS", "-a", self.account, "-w"],
                           capture_output=True, text=True)
        return base64.b64decode(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip() else None

    def put(self, key: bytes):
        # -U: varsa günceller. Değer argümanla geçer; süreç listesinde kısa süre görünür (bilinen sınır, O-47).
        r = subprocess.run(["/usr/bin/security", "add-generic-password", "-U", "-s", "MENTIS", "-a", self.account,
                            "-w", base64.b64encode(key).decode()], capture_output=True, text=True)
        if r.returncode != 0:
            raise KeyError_(f"anahtar zincirine yazılamadı: {r.stderr.strip()}")

    def get_counter(self, name):
        r = subprocess.run(["/usr/bin/security", "find-generic-password", "-s", "MENTIS", "-a", f"{self.account}:{name}", "-w"],
                           capture_output=True, text=True)
        return int(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip().isdigit() else 0

    def put_counter(self, name, value):
        r = subprocess.run(["/usr/bin/security", "add-generic-password", "-U", "-s", "MENTIS", "-a", f"{self.account}:{name}",
                            "-w", str(int(value))], capture_output=True, text=True)
        if r.returncode != 0:
            raise KeyError_(f"anahtar zincirine yazılamadı: {r.stderr.strip()}")


def keystore_for(home: Path) -> KeyStore:
    f = os.environ.get("MENTIS_KEYSTORE_FILE")
    return FileKeyStore(Path(f)) if f else MacKeychainStore(home)


def format_recovery_key(key: bytes) -> str:
    s = base64.b32encode(key).decode().rstrip("=")
    return "-".join(s[i:i + 4] for i in range(0, len(s), 4))


def parse_recovery_key(text: str) -> bytes:
    s = "".join(ch for ch in text.upper() if ch.isalnum())
    try:
        key = base64.b32decode(s + "=" * (-len(s) % 8))
    except Exception as e:
        raise WrongKey("kurtarma anahtarı biçimi geçersiz") from e
    if len(key) != 32:
        raise WrongKey("kurtarma anahtarı uzunluğu geçersiz")
    return key


def _wrap(kek: bytes, purpose: str, generation: int, wrapped_by: str, dek: bytes) -> tuple[bytes, bytes]:
    nonce = os.urandom(12)
    return nonce, AESGCM(kek).encrypt(nonce, dek, f"{purpose}:{generation}:{wrapped_by}".encode())


def _unwrap(kek: bytes, row: sqlite3.Row) -> bytes:
    try:
        return AESGCM(kek).decrypt(row["nonce"], row["ciphertext"],
                                   f"{row['purpose']}:{row['generation']}:{row['wrapped_by']}".encode())
    except InvalidTag as e:
        raise WrongKey("anahtar bu kaydı açmıyor") from e


class Keys:
    def __init__(self, conn: sqlite3.Connection, clock: Clock, store: KeyStore):
        self.conn, self.clock, self.store = conn, clock, store
        self._cache: dict[tuple[str, int], bytes] = {}

    def initialized(self) -> bool:
        return self.conn.execute("SELECT 1 FROM wrapped_keys LIMIT 1").fetchone() is not None

    def setup(self) -> str:
        """Kök, veri ve kurtarma anahtarlarını üretir. Kurtarma anahtarını BİR KEZ döner; saklamaz."""
        if self.initialized():
            raise KeyError_("anahtarlar zaten kurulu")
        root, recovery = os.urandom(32), os.urandom(32)
        with tx(self.conn):
            for p in PURPOSES:
                self._new_generation(p, 1, root, recovery)
            self.store.put(root)
        return format_recovery_key(recovery)

    def _new_generation(self, purpose: str, gen: int, root: bytes, recovery: bytes | None, dek: bytes | None = None):
        dek = dek or os.urandom(32)
        for by, kek in (("ROOT", root), ("RECOVERY", recovery)):
            if kek is None:
                continue
            nonce, ct = _wrap(kek, purpose, gen, by, dek)
            self.conn.execute("INSERT OR REPLACE INTO wrapped_keys VALUES (?,?,?,?,?,?)",
                              (purpose, gen, by, nonce, ct, self.clock.now_ms()))

    def _root(self) -> bytes:
        root = self.store.get()
        if not root:
            raise KeyError_("kök anahtar anahtar deposunda yok")
        return root

    def current_generation(self, purpose: str) -> int:
        r = self.conn.execute("SELECT MAX(generation) FROM wrapped_keys WHERE purpose=? AND wrapped_by='ROOT'",
                              (purpose,)).fetchone()
        if r[0] is None:
            raise KeyError_(f"veri anahtarı yok: {purpose}")
        return r[0]

    def data_key(self, purpose: str, generation: int | None = None) -> tuple[int, bytes]:
        gen = generation or self.current_generation(purpose)
        if (purpose, gen) not in self._cache:
            row = self.conn.execute("SELECT * FROM wrapped_keys WHERE purpose=? AND generation=? AND wrapped_by='ROOT'",
                                    (purpose, gen)).fetchone()
            if row is None:
                raise KeyError_(f"veri anahtarı yok: {purpose} g{gen}")
            self._cache[(purpose, gen)] = _unwrap(self._root(), row)
        return gen, self._cache[(purpose, gen)]

    def data_key_with_recovery(self, recovery: bytes, purpose: str, generation: int) -> bytes:
        row = self.conn.execute("SELECT * FROM wrapped_keys WHERE purpose=? AND generation=? AND wrapped_by='RECOVERY'",
                                (purpose, generation)).fetchone()
        if row is None:
            raise KeyError_(f"kurtarma sarması yok: {purpose} g{generation}")
        return _unwrap(recovery, row)

    def recover(self, recovery_text: str) -> str:
        """Yeni cihazda: kurtarma anahtarıyla veri anahtarlarını açar, YENİ kök ve YENİ kurtarma anahtarı kurar.
        Eski kök anahtarın sardığı kayıtlar silinir: eski cihaz anahtarı artık hiçbir şeyi açmaz (G44-S4)."""
        recovery = parse_recovery_key(recovery_text)
        rows = self.conn.execute("SELECT * FROM wrapped_keys WHERE wrapped_by='RECOVERY'").fetchall()
        if not rows:
            raise KeyError_("kurtarma sarması yok")
        deks = {(r["purpose"], r["generation"]): _unwrap(recovery, r) for r in rows}   # yanlış anahtar → WrongKey
        new_root, new_recovery = os.urandom(32), os.urandom(32)
        with tx(self.conn):
            self.conn.execute("DELETE FROM wrapped_keys")
            for (p, g), dek in deks.items():
                self._new_generation(p, g, new_root, new_recovery, dek)
            for p in PURPOSES:                              # yeni yazmalar yeni nesil anahtarla
                self._new_generation(p, max(g for (pp, g) in deks if pp == p) + 1, new_root, new_recovery)
            self.conn.execute("UPDATE devices SET revoked_ms=? WHERE revoked_ms IS NULL", (self.clock.now_ms(),))
            self.store.put(new_root)
        self._cache.clear()
        return format_recovery_key(new_recovery)

    # ---- şifreli payload ----
    def seal(self, purpose: str, data: bytes, aad: str) -> tuple[int, bytes, bytes]:
        gen, key = self.data_key(purpose)
        nonce = os.urandom(12)
        return gen, nonce, AESGCM(key).encrypt(nonce, data, aad.encode())

    def open(self, purpose: str, generation: int, nonce: bytes, ct: bytes, aad: str) -> bytes:
        _, key = self.data_key(purpose, generation)
        try:
            return AESGCM(key).decrypt(nonce, ct, aad.encode())
        except InvalidTag as e:
            raise WrongKey("şifreli kayıt açılamadı (anahtar yanlış veya içerik değiştirilmiş)") from e
