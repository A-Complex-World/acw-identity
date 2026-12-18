"""One operator per test installation. Server-side API keys are workspace scoped."""
import hmac
import re
import secrets
import sqlite3
import time
from collections import deque
from threading import RLock
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from storage import digest, iso, uid


def origin(value):
    value = value.rstrip("/")
    parts = urlsplit(value)
    if (not re.fullmatch(r"https?://[a-z0-9.-]+(?::[0-9]{1,5})?", value)
            or not parts.hostname or parts.port == 0
            or (parts.scheme != "https" and parts.hostname not in ("127.0.0.1","localhost"))):
        raise ValueError("ACW_BASE_URL must be an HTTPS origin or HTTP on localhost/127.0.0.1.")
    return value


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Login(Strict):
    password: str = Field(min_length=1, max_length=512)


class Workspace(Strict):
    name: str = Field(min_length=1, max_length=60)


def workspace_info(row):
    return {"id":row["id"], "name":row["name"], "key_hint":row["key_hint"],
            "created_at":iso(row["created"])}


class Access:
    def __init__(self, store, password):
        self.store = store
        self.password = digest(password)
        self.secure = store.base_url.startswith("https:")
        self.cookie = "__Host-acw" if self.secure else "local_acw"
        self.lock = RLock()
        self.sessions = {}
        self.failed = deque()

    def operator(self, request: Request):
        token = digest(request.cookies.get(self.cookie, ""))
        with self.lock:
            if time.monotonic() >= self.sessions.get(token, 0):
                self.sessions.pop(token, None)
                raise HTTPException(401, "Please sign in.")
        return token

    def auth(self, request: Request) -> str:
        # Never allow a broken API credential to fall back to operator privileges.
        with self.store.db() as db:
            if "authorization" in request.headers:
                kind, _, key = request.headers["authorization"].partition(" ")
                if kind.lower() != "bearer" or not key or "x-workspace-id" in request.headers:
                    raise HTTPException(401, "Use only a workspace bearer key.")
                found = db.execute("SELECT id FROM workspaces WHERE key_hash=?", (digest(key),)).fetchone()
                if not found:
                    raise HTTPException(401, "Invalid workspace key.")
                return found["id"]
            self.operator(request)
            ws = request.headers.get("x-workspace-id")
            if not ws or not db.execute("SELECT 1 FROM workspaces WHERE id=?", (ws,)).fetchone():
                raise HTTPException(400, "Select a workspace.")
            return ws

    def router(self, *, demo_passwords=False):
        router = APIRouter(prefix="/admin", include_in_schema=False)

        @router.post("/login")
        def login(body: Login, response: Response):
            now = time.monotonic()
            with self.lock:
                while self.failed and self.failed[0] <= now - 60:
                    self.failed.popleft()
                if len(self.failed) >= 12:
                    raise HTTPException(429, "Too many attempts. Try again in one minute.")
                if not hmac.compare_digest(self.password, digest(body.password)):
                    self.failed.append(now)
                    raise HTTPException(401, "Incorrect operator password.")
                self.sessions = {k:v for k,v in self.sessions.items() if v > now}
                if len(self.sessions) >= 32:
                    self.sessions.pop(next(iter(self.sessions)))
                raw = secrets.token_urlsafe(32)
                self.sessions[digest(raw)] = now + 28800
                response.set_cookie(self.cookie, raw, max_age=28800, path="/", httponly=True,
                                    samesite="strict", secure=self.secure)
            return {"ok":True}

        @router.post("/logout")
        def logout(request: Request, response: Response):
            with self.lock:
                self.sessions.pop(digest(request.cookies.get(self.cookie, "")), None)
            response.delete_cookie(self.cookie, secure=self.secure, httponly=True, samesite="strict")
            return {"ok":True}

        @router.get("/me")
        def me(request: Request):
            self.operator(request)
            with self.store.db() as db:
                rows = db.execute("SELECT * FROM workspaces ORDER BY created,rowid").fetchall()
            return {"workspaces":[workspace_info(r) for r in rows],
                    "base_url":self.store.base_url, "provider":self.store.provider,
                    "checks":self.store.checks, "webhooks_enabled":self.store.hooks.enabled,
                    "demo_passwords":demo_passwords}

        def issue(db, ws):
            key = "acw_test_" + secrets.token_urlsafe(32)
            found = db.execute("UPDATE workspaces SET key_hash=?,key_hint=? WHERE id=?",
                               (digest(key), "acw_test_…"+key[-6:], ws)).rowcount
            if not found:
                raise HTTPException(404, "Workspace not found.")
            row = db.execute("SELECT * FROM workspaces WHERE id=?", (ws,)).fetchone()
            return {"workspace":workspace_info(row), "api_key":key}

        @router.post("/workspaces", status_code=201)
        def create(body: Workspace, request: Request):
            self.operator(request)
            name = body.name.strip()
            if not name or not name.isprintable():
                raise HTTPException(422, "Choose a workspace name.")
            ws = uid("ws")
            try:
                with self.store.write() as db:
                    db.execute("INSERT INTO workspaces(id,name,created) VALUES(?,?,?)",
                               (ws, name, int(time.time())))
                    return issue(db, ws)
            except sqlite3.IntegrityError:
                raise HTTPException(409, "That workspace name is already in use.") from None

        @router.post("/workspaces/{workspace}/rotate")
        def rotate(workspace: str, request: Request):
            self.operator(request)
            with self.store.write() as db:
                return issue(db, workspace)

        return router
