"""Single-node test service. Only an opaque reference and workflow metadata go into SQLite."""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock

PROFILES = {
    "pid_name": ["given_name", "family_name"],
    "identity": ["given_name", "family_name", "birth_date"],
    "age_over_18": ["age_over_18"],
}
DEFAULT_WS = "ws_default"
SESSION_TTL = 600
RESULT_TTL = 300
RETENTION = 7 * 86400
MAX_PENDING = 100
MAX_DAILY = 5000

def iso(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")

def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()

def uid(prefix):
    return prefix + "_" + secrets.token_urlsafe(18)

SCHEMA = """
CREATE TABLE IF NOT EXISTS workspaces (
 id TEXT PRIMARY KEY, name TEXT UNIQUE COLLATE NOCASE NOT NULL,
 key_hash TEXT UNIQUE, key_hint TEXT, created INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
 id TEXT PRIMARY KEY,
 ws TEXT NOT NULL REFERENCES workspaces(id),
 reference TEXT NOT NULL,
 kind TEXT NOT NULL,
 provider TEXT NOT NULL,
 status TEXT NOT NULL,
 created INTEGER NOT NULL, updated INTEGER NOT NULL,
 expires INTEGER NOT NULL, request_hash TEXT,
 UNIQUE(ws, request_hash)
);
CREATE INDEX IF NOT EXISTS by_workspace ON sessions(ws, created DESC);
CREATE INDEX IF NOT EXISTS by_status ON sessions(status, expires);
"""

class Store:
    def __init__(self, path, base_url, password, provider, hooks):
        self.home = Path(path).resolve()
        self.home.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.path = self.home / "console.sqlite3"
        self.secret = hmac.digest(password.encode(), b"ACW-session-capabilities-v1", "sha256")
        self.base_url = base_url
        self.provider = provider
        self.checks = ("identity", "age_over_18", "pid_name")
        if provider == "eudi_sandbox":
            profile = os.environ.get("EUDI_PROFILE", "legacy")
            if profile not in ("legacy", "identity", "age_over_18", "pid_name"):
                raise ValueError("Invalid EUDI_PROFILE")
            self.checks = ("identity", "age_over_18") if profile == "legacy" else (profile,)
        self.hooks = hooks
        self.lock = RLock()
        # The claims and backend wallet handles don't survive a restart.
        self.claims = {}
        self.transactions = {}
        with self.db() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript(SCHEMA)
            self.hooks.install(db)
            db.execute("INSERT OR IGNORE INTO workspaces(id,name,created) VALUES(?,?,?)",
                       (DEFAULT_WS, "ACW Sandbox", int(time.time())))
        os.chmod(self.path, 0o600)
        with self.write() as db:
            for row in db.execute("SELECT * FROM sessions WHERE status='pending'").fetchall():
                if row["provider"] != provider or provider == "eudi_sandbox":
                    self.finish(db, row, "cancelled")

    @contextmanager
    def db(self):
        db = sqlite3.connect(self.path, timeout=5, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            yield db
        finally:
            db.close()

    @contextmanager
    def write(self):
        with self.lock, self.db() as db, db:
            db.execute("BEGIN IMMEDIATE")
            yield db

    def ticket(self, sid):
        mac = hmac.digest(self.secret, sid.encode(), "sha256").hex()
        return sid + "." + mac

    def verify_ticket(self, ticket):
        sid = ticket.partition(".")[0]
        if hmac.compare_digest(self.ticket(sid).encode(), ticket.encode()):
            return sid
        return None

    def notify(self, db, row):
        if row["ws"] == DEFAULT_WS:
            self.hooks.enqueue(db, {
                "id":row["id"], "provider":row["provider"], "type":row["kind"],
                "status":row["status"], "updated_at":iso(row["updated"]),
            })

    def metadata(self, row, detail=False):
        status, sid = row["status"], row["id"]
        events = [{"status":"pending","at":iso(row["created"])}]
        if status != "pending":
            events.append({"status":status,"at":iso(row["updated"])})
        item = {
            "id":sid, "reference":row["reference"], "provider":row["provider"],
            "type":row["kind"], "status":status,
            "created_at":iso(row["created"]), "updated_at":iso(row["updated"]),
            "expires_at":iso(row["expires"]), "events":events,
            "required_claims":PROFILES[row["kind"]], "test_only":True,
            "verification_url":self.base_url + "/verify#" + self.ticket(sid) if status == "pending" else None,
            "result":None,
        }
        if detail and status in ("simulated","sandbox_verified"):
            expiry, data = self.claims.get(sid, (row["updated"]+RESULT_TTL, None))
            item["result"] = {
                "claims":data if time.time() < expiry else None,
                "available_until":iso(expiry),
                "source":row["provider"],
                "test_only":True,
            }
        return item

    def finish(self, db, row, state, claims=None):
        """One irreversible transition per session. A late wallet response cannot revive it."""
        now = int(time.time())
        if row["expires"] <= now:
            state, claims = "expired", None
        elif state in ("simulated", "sandbox_verified"):
            expected = "simulated" if row["provider"] == "simulator" else "sandbox_verified"
            if state != expected or not isinstance(claims, dict) or set(claims) != set(PROFILES[row["kind"]]):
                state, claims = "failed", None
        elif state not in ("failed","expired","cancelled","declined"):
            raise ValueError("Invalid transition")
        sid = row["id"]
        count = db.execute("UPDATE sessions SET status=?,updated=? WHERE id=? AND status='pending'",
                           (state, now, sid)).rowcount
        final = db.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone()
        if count:
            self.notify(db, final)
            self.transactions.pop(sid, None)
            if claims and state in ("simulated","sandbox_verified"):
                self.claims[sid] = (now+RESULT_TTL, claims)
        return final

    def expire(self, db):
        now = int(time.time())
        for row in db.execute("SELECT * FROM sessions WHERE status='pending' AND expires<=?",(now,)).fetchall():
            self.finish(db, row, "expired")
        for sid,(deadline,_) in list(self.claims.items()):
            if deadline <= now:
                self.claims.pop(sid, None)
        db.execute("DELETE FROM sessions WHERE created<?",(now-RETENTION,))
