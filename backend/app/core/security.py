"""Credential encryption and signed session cookies.

* Broker access tokens are encrypted with Fernet (AES-128-CBC + HMAC-SHA256) before they touch
  disk. The key is derived from ``STOCKMIND_SECRET_KEY`` with HKDF; without that key nothing is stored.
* Session cookies are HMAC-signed, carry an expiry and are set HttpOnly + SameSite=Lax, so page
  scripts can never read them and cross-site requests cannot use them for state changes.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF


class SecretKeyMissing(RuntimeError):
    pass


def _derive(secret: str, info: bytes) -> bytes:
    if not secret or len(secret) < 16:
        raise SecretKeyMissing(
            "STOCKMIND_SECRET_KEY must be set to a long random value (at least 16 characters) "
            "before broker credentials can be stored."
        )
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=b"stockmind-v1", info=info).derive(secret.encode())


class Cipher:
    def __init__(self, secret: str):
        self._f = Fernet(base64.urlsafe_b64encode(_derive(secret, b"credentials")))

    def encrypt(self, obj: dict) -> bytes:
        return self._f.encrypt(json.dumps(obj).encode())

    def decrypt(self, blob: bytes) -> dict | None:
        try:
            return json.loads(self._f.decrypt(blob))
        except (InvalidToken, ValueError):
            return None


class Signer:
    """Compact signed tokens: base64(payload).base64(hmac)."""

    def __init__(self, secret: str):
        self._key = _derive(secret, b"session-cookie")

    def sign(self, payload: dict, ttl_s: float) -> str:
        body = dict(payload, exp=int(time.time() + ttl_s))
        raw = base64.urlsafe_b64encode(json.dumps(body, separators=(",", ":")).encode()).rstrip(b"=")
        mac = base64.urlsafe_b64encode(hmac.new(self._key, raw, hashlib.sha256).digest()).rstrip(b"=")
        return f"{raw.decode()}.{mac.decode()}"

    def verify(self, token: str | None) -> dict | None:
        if not token or "." not in token:
            return None
        raw, mac = token.split(".", 1)
        expect = base64.urlsafe_b64encode(hmac.new(self._key, raw.encode(), hashlib.sha256).digest()).rstrip(b"=").decode()
        if not hmac.compare_digest(mac, expect):
            return None
        try:
            body = json.loads(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)))
        except ValueError:
            return None
        if body.get("exp", 0) < time.time():
            return None
        return body


def random_state() -> str:
    return secrets.token_urlsafe(24)
