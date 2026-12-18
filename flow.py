"""Public hosted check. Only the server can obtain a sandbox outcome."""
from __future__ import annotations

import base64
import hmac
import logging
import secrets
import time
from dataclasses import dataclass
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import Field
from reportlab.graphics.barcode import qrencoder

from access import Strict
from storage import PROFILES, SESSION_TTL, digest, iso
from verifier import BANK_CLAIMS, OVERVIEW_CLAIMS, VerifierError, failure_step

SYNTHETIC = {"given_name":"Erika", "family_name":"Mustermann", "birth_date":"1983-08-12",
             "age_over_18":True}


class Ticket(Strict):
    ticket: str = Field(pattern=r"^vrf_[a-zA-Z0-9_-]{24}\.[a-f0-9]{64}$")


class LocalizedTicket(Ticket):
    language: Literal["de", "en"] = "en"


class Choose(LocalizedTicket):
    action: Literal["simulate","decline","wallet"]


class Pickup(Strict):
    state: str = Field(pattern=r"^vrf_[A-Za-z0-9_-]{24}_[A-Za-z0-9_-]{32}$")
    code: str = Field(pattern=r"^[A-Za-z0-9_-]{16,256}$")


@dataclass(repr=False)
class Binding:
    state: str
    browser_hash: str
    language: str = "en"
    tx: object = None
    busy: bool = True
    attempts: int = 0


def qr_data(url):
    # Draw QR modules only. No user-controlled text is embedded in the SVG.
    qr = qrencoder.QRCode(None, qrencoder.QRErrorCorrectLevel.M)
    qr.addData(url)
    qr.make()
    n = qr.getModuleCount()
    marks = "".join(f"M{col+4},{row+4}h1v1h-1z" for row in range(n)
                    for col in range(n) if qr.isDark(row,col))
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n+8} {n+8}" shape-rendering="crispEdges">'
           f'<rect width="100%" height="100%" fill="white"/><path d="{marks}" fill="#101932"/></svg>')
    return "data:image/svg+xml;base64,"+base64.b64encode(svg.encode()).decode()


def requested_claims(row):
    if "scenario" in row.keys() and row["scenario"] == "overview":
        return OVERVIEW_CLAIMS
    if "scenario" in row.keys() and row["scenario"] == "prefill_full":
        return BANK_CLAIMS
    return PROFILES[row["kind"]]


def wallet_status(row, outcome):
    # An incomplete display must never turn into a workspace or age decision.
    if (outcome.status == "partial" and outcome.step == "nationalities_empty"
            and "scenario" in row.keys() and row["scenario"] in ("overview", "prefill_full")):
        return "sandbox_partial"
    return {"verified":"sandbox_verified", "pending":"pending", "declined":"declined",
            "expired":"expired"}.get(outcome.status, "failed")


def public_view(row):
    # Never include reference, workspace key, wallet response, or submitted claims here.
    info = {"provider":row["provider"], "type":row["kind"], "status":row["status"],
            "required_claims":requested_claims(row), "expires_at":iso(row["expires"])}
    if "scenario" in row.keys():
        info["scenario"] = row["scenario"]
    if row["provider"] == "simulator" and row["status"] == "pending":
        info["example"] = {k:SYNTHETIC[k] for k in info["required_claims"]}
    return info


def router(store, verifier, demos):
    api = APIRouter(prefix="/flow", include_in_schema=False)

    def finish(db, row, status, claims=None):
        if "scenario" in row.keys():
            return demos.finish(row, status, claims)
        return store.finish(db, row, status, claims)

    def lookup(db, sid, pending=True):
        # A scanner transaction has no hosted link or phone return cookie.
        row = demos.rows.get(sid)
        if row and row["method"] != "camera":
            raise HTTPException(404, "Invalid or unavailable link.")
        if not row:
            row = db.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone()
        if not row:
            raise HTTPException(404, "Invalid or unavailable link.")
        if row["status"] == "pending" and row["expires"] <= time.time():
            if pending:
                raise HTTPException(410, "This link has expired.")
            row = finish(db, row, "expired")
        if pending and row["status"] != "pending":
            raise HTTPException(409, "This link has already closed.")
        return row

    @api.post("/view")
    def view(body: Ticket):
        with store.write() as db:
            row = lookup(db, store.verify_ticket(body.ticket), pending=False)
            return public_view(row)

    @api.post("/qr")
    def qr(body: LocalizedTicket):
        with store.write() as db:
            row = lookup(db, store.verify_ticket(body.ticket))
            if row["provider"] != "eudi_sandbox":
                raise HTTPException(409, "This link uses the simulator.")
        # Transfer the hosted page; the phone starts a new same-device request.
        path = "/verify?lang=de#" if body.language == "de" else "/verify#"
        return {"qr":qr_data(store.base_url + path + body.ticket)}

    @api.post("/choose")
    def choose(body: Choose, response: Response):
        sid = store.verify_ticket(body.ticket)
        with store.write() as db:
            row = lookup(db, sid)
            if body.action == "decline":
                return public_view(finish(db, row, "declined"))
            if body.action == "simulate" and row["provider"] == "simulator":
                return public_view(store.finish(db, row, "simulated", public_view(row)["example"]))
            if body.action != "wallet" or row["provider"] != "eudi_sandbox" or not verifier:
                raise HTTPException(409, "Unavailable for this session.")
            if sid in store.transactions:
                raise HTTPException(409, "Wallet already opened. Return in the original browser or start a new session.")
            state = sid+"_"+secrets.token_urlsafe(24)
            browser = secrets.token_urlsafe(32)
            binding = Binding(state, digest(browser), language=body.language)
            store.transactions[sid] = binding
        try:
            tx = verifier.start(requested_claims(row), store.base_url + "/return#" + state + ".{RESPONSE_CODE}")
        except VerifierError:
            with store.write() as db:
                if store.transactions.get(sid) is binding:
                    finish(db, row, "failed")
            raise HTTPException(502, "Could not start the wallet request. Ask the operator to check the verifier.") from None
        with store.write() as db:
            lookup(db, sid)
            binding.tx, binding.busy = tx, False
        response.set_cookie("__Host-return-"+sid, browser, httponly=True, secure=True,
                            samesite="lax", max_age=SESSION_TTL, path="/")
        return {"wallet_url":tx.wallet_url}

    @api.post("/pickup")
    def pickup(body: Pickup, request: Request, response: Response):
        sid = body.state[:28]
        cookie = "__Host-return-"+sid
        with store.write() as db:
            row = lookup(db, sid)
            binding = store.transactions.get(sid)
            if (not verifier or row["provider"] != "eudi_sandbox" or not binding
                    or not hmac.compare_digest(binding.state, body.state)
                    or not hmac.compare_digest(binding.browser_hash, digest(request.cookies.get(cookie,"")))):
                raise HTTPException(403, "Use the same browser that opened the wallet.")
            if binding.busy:
                raise HTTPException(409, "Wallet request in progress.")
            binding.busy = True
            binding.attempts += 1
        try:
            tx = binding.tx
            outcome = verifier.poll(tx.transaction_id, tx.nonce, requested_claims(row), body.code)
            status = wallet_status(row, outcome)
            claims = outcome.claims
            step = outcome.step
        except VerifierError:
            status, claims = "failed", None
            step = "verifier_response"
        with store.write() as db:
            row = lookup(db, sid)
            if status == "pending" and binding.attempts < 5:
                binding.busy = False
                return {**public_view(row), "language":binding.language}
            response.delete_cookie(cookie, secure=True, httponly=True, samesite="lax")
            if status == "pending":
                status = "failed"
                step = "response_timeout"
            if status == "failed":
                # Never log identifiers, callback data, verifier payloads or exceptions.
                logging.getLogger(__name__).warning("EUDI verification failed at %s", failure_step(step))
            return {**public_view(finish(db, row, status, claims)), "language":binding.language}

    return api
