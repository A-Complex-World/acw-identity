"""Default-workspace status notifications. No session claims or user callbacks."""

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
from dataclasses import dataclass, field
from time import time
from urllib.parse import urlsplit

import httpx


_RETRY_SECONDS = (5, 30, 120, 600, 1200)
_TTL_SECONDS = 3600
_LEASE_SECONDS = 45
_FIELDS = ("id", "provider", "status", "updated_at", "type")


@dataclass(frozen=True, slots=True)
class Webhooks:
    url: str = field(default="", repr=False)
    secret: bytes = field(default=b"", repr=False)

    @classmethod
    def from_env(cls):
        url = os.getenv("ACW_WEBHOOK_URL", "")
        secret = os.getenv("ACW_WEBHOOK_SECRET", "")
        if not url and not secret:
            return cls()
        try:
            parsed = urlsplit(url)
            valid = (
                parsed.scheme == "https" and parsed.hostname
                and parsed.username is None and parsed.port != 0
                and all(32 < ord(c) < 127 and c not in "?#\\" for c in url)
                and httpx.URL(url).host == parsed.hostname
            )
        except (ValueError, httpx.InvalidURL):
            valid = False
        if not valid or len(secret) < 32 or not all(32 < ord(c) < 127 for c in secret):
            raise ValueError("Set an HTTPS ACW_WEBHOOK_URL without credentials, query or fragment "
                             "and a random ACW_WEBHOOK_SECRET of at least 32 printable ASCII characters.")
        return cls(url, secret.encode("ascii"))

    @property
    def enabled(self) -> bool:
        return bool(self.url and self.secret)

    @property
    def _target(self) -> str:
        # A new URL or signing key must never inherit notifications from another target.
        return hmac.digest(self.secret, b"target\0" + self.url.encode(), hashlib.sha256).hex()

    def install(self, db: sqlite3.Connection) -> None:
        db.execute("""CREATE TABLE IF NOT EXISTS acw_webhook_outbox (
            verification_id TEXT PRIMARY KEY, event_id TEXT UNIQUE NOT NULL,
            target TEXT NOT NULL, body BLOB NOT NULL, created INTEGER NOT NULL,
            due INTEGER NOT NULL, attempts INTEGER NOT NULL DEFAULT 0
        )""")
        db.execute("DELETE FROM acw_webhook_outbox WHERE target != ?", (self._target,))

    def enqueue(self, db: sqlite3.Connection, payload: dict, *, workspace_id="ws_default") -> None:
        """Call inside the transaction that updates the verification."""
        if (not self.enabled or workspace_id != "ws_default"
                or payload.get("workspace_id", workspace_id) != workspace_id):
            return
        data = {k: payload[k] for k in _FIELDS}
        if not all(isinstance(v, str) for v in data.values()):
            raise ValueError("Invalid webhook status fields")
        event_id = "evt_" + secrets.token_urlsafe(18)
        body = json.dumps({"event_id": event_id, "event": "verification.updated", "data": data},
                          separators=(",", ":")).encode()
        now = int(time())
        # One pending notification per verification. A newer state supersedes an old retry.
        db.execute("""INSERT OR REPLACE INTO acw_webhook_outbox
                      (verification_id, event_id, target, body, created, due)
                      VALUES (?, ?, ?, ?, ?, ?)""",
                   (data["id"], event_id, self._target, body, now, now))

    def dispatch(self, db: sqlite3.Connection) -> None:
        """Deliver at most one event. The worker must use its own autocommit connection."""
        if not self.enabled:
            return
        if db.in_transaction or db.isolation_level is not None:
            raise RuntimeError("Webhook worker requires SQLite autocommit")
        now = int(time())
        db.execute("""DELETE FROM acw_webhook_outbox
                      WHERE created <= ? OR target != ? OR attempts > ?""",
                   (now - _TTL_SECONDS, self._target, len(_RETRY_SECONDS)))
        # Commit a short lease before the network call. Recover automatically after a crash.
        row = db.execute("""UPDATE acw_webhook_outbox SET due = ?, attempts = attempts + 1
            WHERE event_id = (SELECT event_id FROM acw_webhook_outbox
                              WHERE due <= ? AND target = ? ORDER BY due, created LIMIT 1)
            RETURNING event_id, body, attempts""", (now + _LEASE_SECONDS, now, self._target)).fetchone()
        if row is None:
            return
        event_id, body, attempt = row
        stamp = str(now)
        signature = hmac.digest(self.secret, stamp.encode() + b"." + body, "sha256").hex()
        headers = {"Content-Type": "application/json", "X-ACW-Timestamp": stamp,
                   "X-ACW-Signature": f"v1={signature}"}
        try:
            # Ignore the response body and never forward a signed payload to a redirect.
            with httpx.stream("POST", self.url, content=body, headers=headers,
                              follow_redirects=False, trust_env=False, timeout=4.0) as response:
                delivered = response.is_success
        except httpx.HTTPError:
            delivered = False
        # Match the event, not the verification, in case the status changed in flight.
        if delivered or attempt > len(_RETRY_SECONDS):
            db.execute("DELETE FROM acw_webhook_outbox WHERE event_id = ?", (event_id,))
        else:
            db.execute("UPDATE acw_webhook_outbox SET due = ? WHERE event_id = ?",
                       (int(time()) + _RETRY_SECONDS[attempt - 1], event_id))
