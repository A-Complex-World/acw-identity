"""Append-only test case reviews. External matching always requires a separate operator action."""
from __future__ import annotations

import json
import os
import time
from typing import Literal

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from storage import iso
from contracts import Review


class Revision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    revision: int = Field(ge=0)


class ScreenRequest(Revision):
    send_test_data: bool


Check = Literal["pending", "complete", "flagged"]


class Decision(Revision):
    sanctions: Check
    pep: Check
    ownership: Check
    purpose: Check
    risk: Literal["unrated", "standard", "elevated"]
    decision: Literal["needs_review", "approved", "rejected"]


def install(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS reviews (
            sid TEXT REFERENCES sessions(id) ON DELETE CASCADE NOT NULL,
            seq INTEGER NOT NULL,
            event TEXT NOT NULL,
            PRIMARY KEY (sid,seq)
        );
        CREATE TRIGGER IF NOT EXISTS reviews_no_edit BEFORE UPDATE ON reviews
            BEGIN SELECT RAISE(ABORT, 'Review entries cannot be edited'); END;
        CREATE TRIGGER IF NOT EXISTS reviews_no_delete BEFORE DELETE ON reviews
            WHEN EXISTS (SELECT 1 FROM sessions WHERE id = OLD.sid)
            BEGIN SELECT RAISE(ABORT, 'Review entries expire with the session'); END;
    """)
    # One process owns the database. A pending provider call at boot was
    # interrupted. Record the failure without sending the test data twice.
    for sid, seq, raw in db.execute(
        "SELECT r.sid,r.seq,r.event FROM reviews r WHERE seq=(SELECT max(seq) FROM reviews WHERE sid=r.sid)"
    ).fetchall():
        if json.loads(raw).get("screening") == "running":
            _append(db, sid, seq, screening="error")


def _unique(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Ambiguous provider response")
    return fields


def _screen(claims, key):
    """Match synthetic test attributes. Never return names, provider payloads or candidate IDs."""
    properties = {"firstName": [claims["given_name"]], "lastName": [claims["family_name"]],
                  "birthDate": [claims["birth_date"]]}
    body = {"queries": {"subject": {"schema": "Person", "properties": properties}}}
    try:
        # Fixed origin only. Reject non-JSON, oversized or incomplete responses.
        with httpx.stream("POST", "https://api.opensanctions.org/match/default",
                          headers={"Authorization": "ApiKey " + key, "Accept": "application/json"},
                          params={"topics": ["sanction", "sanction.linked", "role.pep", "role.rca"],
                                  "threshold": "0.7", "limit": 5},
                          json=body, timeout=6.0, follow_redirects=False, trust_env=False) as response:
            if (response.status_code != 200 or
                    response.headers.get("content-type", "").split(";")[0].strip() != "application/json"):
                return "error"
            raw = bytearray()
            for chunk in response.iter_bytes(chunk_size=16384):
                raw.extend(chunk)
                if len(raw) > 1024 * 1024:
                    return "error"
        envelope = json.loads(raw, object_pairs_hook=_unique)
        query = envelope["responses"]["subject"]
        parsed = query["query"]
        results = query["results"]
        total = query["total"]
        if (query["status"] != 200 or any(k in envelope or k in query for k in ("error", "errors"))
                or parsed["schema"] != "Person"
                or any(parsed["properties"][k] != v for k, v in properties.items())
                or type(results) is not list or type(total["value"]) is not int
                or total["value"] < len(results) or total["relation"] not in ("eq", "gte")
                or (not results and (total["value"] or total["relation"] != "eq"))):
            return "error"
        for item in results:
            score = item["score"]
            if (type(score) not in (int, float) or not 0 <= score <= 1
                    or type(item["match"]) is not bool):
                return "error"
            if item["match"] or score >= 0.7:
                return "candidate"
        return "no_hit"
    except (httpx.HTTPError, ValueError, TypeError, KeyError, RecursionError):
        return "error"


def _append(db, sid, revision, **values):
    event = {"at": iso(int(time.time())), **values}
    db.execute("INSERT INTO reviews (sid,seq,event) VALUES (?,?,?)",
               (sid, revision + 1, json.dumps(event)))


def _case(store, db, ws, sid, enabled):
    row = db.execute("SELECT * FROM sessions WHERE id=? AND ws=?", (sid, ws)).fetchone()
    if not row:
        raise HTTPException(404, "Session not found.")
    if row["kind"] != "identity" or row["status"] not in {"simulated", "sandbox_verified"}:
        raise HTTPException(409, "Review requires a completed identity test.")
    claims = store.metadata(row, detail=True)["result"]["claims"]
    history = [json.loads(e[0]) for e in db.execute(
        "SELECT event FROM reviews WHERE sid=? ORDER BY seq", (sid,))]
    latest, screening, flagged = None, "not_run", False
    for event in history:
        if "screening" in event:
            screening = event["screening"]
            flagged |= screening == "candidate"
        else:
            latest = event
            flagged |= event["risk"] == "elevated" or "flagged" in event.values()
    return {
        "test_only": True, "revision": len(history), "history": history, "latest": latest,
        "decision": latest["decision"] if latest else "needs_review",
        "screening": screening, "screening_enabled": enabled,
        "evidence_available": bool(claims), "flagged": flagged,
    }, claims


def _editable(case, rev):
    if case["revision"] != rev:
        raise HTTPException(409, "Case changed. Reopen this session for the latest review.")
    if case["decision"] != "needs_review":
        raise HTTPException(409, "This test decision is final.")
    if case["screening"] == "running":
        raise HTTPException(409, "Screening is in progress.")
    if rev >= 100:
        raise HTTPException(409, "Review limit reached. Start another test.")


def router(store, auth):
    api = APIRouter(prefix="/v1/verifications/{sid}/review", tags=["Test case review"])
    key = os.getenv("ACW_OPENSANCTIONS_TEST_KEY", "")
    if key and (not key.isascii() or not key.isprintable() or " " in key):
        raise ValueError("Check ACW_OPENSANCTIONS_TEST_KEY for whitespace and invalid characters.")

    def operator(request: Request, ws: str = Depends(auth)):
        if ("authorization" in request.headers or not request.headers.get("x-workspace-id")
                or request.headers.get("origin") != store.base_url):
            raise HTTPException(403, "Use the signed-in operator console for this action.")
        return ws

    @api.get("", response_model=Review)
    def review(sid: str, ws: str = Depends(auth)):
        with store.write() as db:
            return _case(store, db, ws, sid, bool(key))[0]

    @api.post("", response_model=Review)
    def decide(sid: str, body: Decision, ws: str = Depends(operator)):
        with store.write() as db:
            case, claims = _case(store, db, ws, sid, bool(key))
            _editable(case, body.revision)
            if body.decision == "approved":
                if not claims:
                    raise HTTPException(409, "Test attributes expired. Start another session.")
                if (case["flagged"] or body.risk != "standard" or
                        {body.pep, body.sanctions, body.ownership, body.purpose} != {"complete"}):
                    raise HTTPException(409, "Review every check and resolve any risk before test approval.")
                if (key or case["screening"] != "not_run") and case["screening"] != "no_hit":
                    raise HTTPException(409, "External screening is incomplete or requires review.")
            _append(db, sid, body.revision, **body.model_dump(exclude={"revision"}))
            return _case(store, db, ws, sid, bool(key))[0]

    @api.post("/screen", response_model=Review)
    def screen(sid: str, body: ScreenRequest, ws: str = Depends(operator)):
        if not key or not body.send_test_data:
            raise HTTPException(403, "External screening requires configuration and confirmation.")
        with store.write() as db:
            case, claims = _case(store, db, ws, sid, True)
            _editable(case, body.revision)
            if not claims or case["screening"] != "not_run":
                raise HTTPException(409, "Start a new session to run screening again.")
            _append(db, sid, body.revision, screening="running")
        # No DB transaction while waiting. The running event blocks concurrent decisions.
        outcome = _screen(claims, key)
        with store.write() as db:
            case, _ = _case(store, db, ws, sid, True)
            if case["revision"] != body.revision + 1 or case["screening"] != "running":
                raise HTTPException(409, "Screening state changed. Start another session.")
            _append(db, sid, case["revision"], screening=outcome)
            return _case(store, db, ws, sid, True)[0]

    return api
