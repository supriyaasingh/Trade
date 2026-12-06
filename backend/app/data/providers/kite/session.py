"""Encrypted storage of the Kite session (access token), with expiry handling.

Kite access tokens are valid until about 6 AM IST the next day. We record that expiry and treat
the session as gone afterwards; a TokenException from the API clears it immediately.
"""

from __future__ import annotations

import threading
from datetime import datetime, time, timedelta, timezone

from app.core.db import Database
from app.core.security import Cipher

IST = timezone(timedelta(hours=5, minutes=30))


def next_expiry(login_at: datetime) -> datetime:
    local = login_at.astimezone(IST)
    expiry = datetime.combine(local.date(), time(6, 0), IST)
    if local >= expiry:
        expiry += timedelta(days=1)
    return expiry


class SessionStore:
    KEY = "kite"

    def __init__(self, db: Database, cipher: Cipher | None):
        self.db = db
        self.cipher = cipher
        self._lock = threading.Lock()
        self._cache: dict | None = None
        self._loaded = False

    def save(self, session: dict) -> dict:
        if self.cipher is None:
            raise RuntimeError("STOCKMIND_SECRET_KEY is not set: refusing to store broker credentials.")
        login = datetime.now(timezone.utc)
        rec = {
            "user_id": session.get("user_id"), "user_name": session.get("user_name") or session.get("user_shortname"),
            "access_token": session["access_token"], "login_at": login.isoformat(),
            "expires_at": next_expiry(login).isoformat(),
        }
        blob = self.cipher.encrypt(rec)
        with self._lock:
            self.db.execute("INSERT OR REPLACE INTO credentials (provider, payload, updated_at) VALUES (?, ?, datetime('now'))",
                            (self.KEY, blob))
            self._cache, self._loaded = rec, True
        return rec

    def load(self) -> dict | None:
        with self._lock:
            if not self._loaded:
                self._loaded = True
                rows = self.db.query("SELECT payload FROM credentials WHERE provider = ?", (self.KEY,))
                self._cache = self.cipher.decrypt(rows[0]["payload"]) if rows and self.cipher else None
            rec = self._cache
        if rec and datetime.fromisoformat(rec["expires_at"]) <= datetime.now(timezone.utc):
            self.clear()
            return None
        return rec

    def access_token(self) -> str | None:
        rec = self.load()
        return rec["access_token"] if rec else None

    def public(self) -> dict | None:
        """What the API may reveal: never the token itself."""
        rec = self.load()
        if not rec:
            return None
        return {k: rec[k] for k in ("user_id", "user_name", "login_at", "expires_at")}

    def clear(self) -> None:
        with self._lock:
            self.db.execute("DELETE FROM credentials WHERE provider = ?", (self.KEY,))
            self._cache, self._loaded = None, True
