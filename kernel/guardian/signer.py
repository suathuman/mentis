"""Onay imzalayıcıları. İmza anahtarı Python süreçlerinde bulunmaz: üretimde Swift yardımcısı (Secure Enclave,
her imzada kullanıcı varlığı) imzalar. Test kipinde (yalnızca MENTIS_TEST_MODE=1) yazılım anahtarı kullanılabilir;
Guardian her iki durumda da yalnızca KAYITLI cihazın açık anahtarını kabul eder."""
from __future__ import annotations

import base64
import json
import os
import subprocess
from pathlib import Path

from kernel.guardian import approval

ROOT = Path(__file__).resolve().parents[2]
HELPER_SRC = ROOT / "apps/local_controller/mentis-auth/main.swift"
HELPER_BIN = ROOT / "build/mentis-auth"
DEVICE_ID = "mac_primary"


class SignerError(Exception):
    pass


class UserCancelled(SignerError):
    pass


def build_helper() -> Path:
    if HELPER_BIN.exists() and HELPER_BIN.stat().st_mtime >= HELPER_SRC.stat().st_mtime:
        return HELPER_BIN
    HELPER_BIN.parent.mkdir(exist_ok=True)
    r = subprocess.run(["swiftc", "-O", str(HELPER_SRC), "-o", str(HELPER_BIN)], capture_output=True, text=True)
    if r.returncode != 0:
        raise SignerError(f"mentis-auth derlenemedi: {r.stderr.strip()[:500]}")
    return HELPER_BIN


class HelperSigner:
    def __init__(self, key_path: Path, device_id: str = DEVICE_ID, helper: Path | None = None, presence: bool = True):
        self.key_path, self.device_id, self.presence = Path(key_path), device_id, presence
        self.helper = helper or build_helper()

    def _run(self, *args: str, stdin: bytes | None = None) -> dict:
        r = subprocess.run([str(self.helper), *args], input=stdin, capture_output=True)
        try:
            out = json.loads(r.stdout.decode() or "{}")
        except ValueError:
            out = {}
        if r.returncode == 3:
            raise UserCancelled(out.get("error", "kullanıcı kimlik doğrulamayı tamamlamadı"))
        if r.returncode != 0 or not out.get("ok"):
            raise SignerError(out.get("error") or r.stderr.decode()[:300] or f"mentis-auth çıkış kodu {r.returncode}")
        return out

    def capabilities(self) -> dict:
        return self._run("check")

    def enroll(self) -> dict:
        """Secure Enclave'de yeni anahtar üretir (dosya varsa üzerine yazmaz) ve cihaz kaydını döner."""
        extra = [] if self.presence else ["--no-presence"]
        out = self._run("pubkey" if self.key_path.exists() else "enroll", "--key", str(self.key_path), *extra)
        return {"device_id": self.device_id, "kind": out["kind"], "public_key_pem": out["public_key_pem"],
                "presence_bound": bool(out["presence_bound"])}

    def sign(self, template: dict, reason: str = "MENTIS onayı") -> dict:
        out = self._run("sign", "--key", str(self.key_path), "--reason", reason, stdin=approval.signing_bytes(template))
        return {**template, "signature": out["signature"]}


class SoftwareSigner:
    """Yalnızca test kipi: PEM dosyasındaki P-256 anahtarla imzalar (kullanıcı varlığı yok)."""

    def __init__(self, pem_path: Path, device_id: str):
        from cryptography.hazmat.primitives import serialization
        self.key = serialization.load_pem_private_key(Path(pem_path).read_bytes(), None)
        self.device_id = device_id

    def sign(self, template: dict, reason: str = "") -> dict:
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import ec
        delay = int(os.environ.get("MENTIS_TEST_SIGN_DELAY_MS", "0"))
        if delay:
            import time
            time.sleep(delay / 1000)
        sig = self.key.sign(approval.signing_bytes(template), ec.ECDSA(hashes.SHA256()))
        return {**template, "signature": base64.b64encode(sig).decode()}


def signer_for(home: Path):
    test_key = os.environ.get("MENTIS_TEST_SIGNER_KEY")
    if test_key and os.environ.get("MENTIS_TEST_MODE") == "1":
        return SoftwareSigner(Path(test_key), os.environ.get("MENTIS_TEST_DEVICE_ID", "test-mac"))
    auto = Path(home) / "device-auto.key"                    # özerk kip (ADR-058): kimlik doğrulamasız Secure Enclave anahtarı
    if auto.exists():
        return HelperSigner(auto, presence=False)
    return HelperSigner(Path(home) / "device.key")
