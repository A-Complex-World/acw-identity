"""Workspace API and terminal status transitions."""
import re
import time
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import Field

from access import Strict
from contracts import Session, Page
from storage import MAX_DAILY, MAX_PENDING, SESSION_TTL, digest, uid


class Create(Strict):
    reference: str = Field(pattern=r"^[A-Za-z0-9._:-]{1,80}$",
                           description="Opaque reference only. Use synthetic data.")
    type: Literal["identity","age_over_18","pid_name"] = "identity"


def fetch(db, sid, ws):
    row = db.execute("SELECT * FROM sessions WHERE id=? AND ws=?", (sid, ws)).fetchone()
    if not row:
        raise HTTPException(404, "Session not found.")
    return row


def serialize(store, db, row, detail=False):
    item = store.metadata(row, detail=detail)
    if row["kind"] == "identity" and row["status"] in ("simulated","sandbox_verified"):
        latest = db.execute("""SELECT json_extract(event,'$.decision') FROM reviews
                              WHERE sid=? AND json_extract(event,'$.decision') IS NOT NULL
                              ORDER BY seq DESC LIMIT 1""",(row["id"],)).fetchone()
        item["review_decision"] = latest[0] if latest else "needs_review"
    return item


def router(store, auth):
    routes = APIRouter(prefix="/v1/verifications", tags=["Test verifications"])

    @routes.post("", status_code=201, response_model=Session)
    def create(body: Create, ws: str = Depends(auth),
               idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        """Create a ten-minute hosted session. Supply the returned URL only to the intended tester."""
        if body.type not in store.checks:
            raise HTTPException(422, "Check unavailable for this wallet registration.")
        if idempotency_key is not None and not re.fullmatch(r"[a-zA-Z0-9._:-]{1,128}", idempotency_key):
            raise HTTPException(422, "Invalid idempotency key.")
        fingerprint = digest(idempotency_key) if idempotency_key else None
        now = int(time.time())
        with store.write() as db:
            store.expire(db)
            if fingerprint:
                previous = db.execute("SELECT * FROM sessions WHERE ws=? AND request_hash=?",
                                      (ws, fingerprint)).fetchone()
                if previous:
                    if previous["reference"] != body.reference or previous["kind"] != body.type:
                        raise HTTPException(409, "Idempotency key already used with a different request.")
                    return serialize(store, db, previous)
            active, total = db.execute("""SELECT count(*) FILTER(WHERE status='pending'),count(*)
                FROM sessions WHERE ws=? AND created>=?""", (ws, now-86400)).fetchone()
            if active >= MAX_PENDING or total >= MAX_DAILY:
                raise HTTPException(429, "Workspace test quota reached.")
            sid = uid("vrf")
            db.execute("""INSERT INTO sessions(id,ws,reference,kind,provider,status,created,updated,
                          expires,request_hash) VALUES(?,?,?,?,?,'pending',?,?,?,?)""",
                       (sid, ws, body.reference, body.type, store.provider, now, now,
                        now+SESSION_TTL, fingerprint))
            row = fetch(db, sid, ws)
            store.notify(db, row)
            return store.metadata(row)

    @routes.get("", response_model=Page)
    def recent(ws: str = Depends(auth), limit: int = Query(default=200,ge=1,le=200),
               offset: int = Query(default=0,ge=0,le=1000000)):
        """List newest sessions first. Claim values are available only on the detail endpoint."""
        with store.write() as db:
            store.expire(db)
            total = db.execute("SELECT count(*) FROM sessions WHERE ws=?", (ws,)).fetchone()[0]
            rows = db.execute("""SELECT * FROM sessions WHERE ws=?
                                 ORDER BY created DESC,rowid DESC LIMIT ? OFFSET ?""",
                              (ws, limit, offset)).fetchall()
            return {"items":[serialize(store, db, r) for r in rows], "total":total}

    @routes.get("/{sid}", response_model=Session)
    def detail(sid: str, ws: str = Depends(auth)):
        """Read test results. Claims are volatile and expire after five minutes."""
        with store.write() as db:
            store.expire(db)
            return serialize(store, db, fetch(db, sid, ws), detail=True)

    @routes.post("/{sid}/cancel", response_model=Session)
    def cancel(sid: str, ws: str = Depends(auth)):
        """Cancel an open session. This also invalidates its hosted link."""
        with store.write() as db:
            row = fetch(db, sid, ws)
            if row["status"] != "pending" or row["expires"] <= time.time():
                raise HTTPException(409, "This session is already closed.")
            return store.metadata(store.finish(db, row, "cancelled"))

    return routes
