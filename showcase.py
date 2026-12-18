"""Short-lived d-you demos. No workspace credentials, details, reviews or webhooks."""
import hmac
import logging
import secrets
import time
from collections import deque
from datetime import date, datetime, timezone
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import Field

from access import Strict
from flow import qr_data, requested_claims, wallet_status
from storage import SESSION_TTL, digest, iso, uid
from verifier import VerifierError, failure_step

DEMO_TTL = 2 * 3600
DIRECT_TTL = 180
PREFILL_TTL = 60
PREFILL_SCENARIOS = ("prefill", "prefill_full", "overview")
DISPLAY_STATUSES = ("sandbox_verified", "sandbox_partial")
COOKIE = "__Host-acw-demo"


class PasswordAction(Strict):
    action: Literal["issue", "revoke"]


class Unlock(Strict):
    password: str = Field(min_length=1, max_length=64)


class Start(Strict):
    scenario: Literal["bank", "prefill", "prefill_full", "shop", "supplier", "overview"]
    nonce: str = Field(pattern=r"^[a-f0-9-]{36}$")
    method: Literal["camera", "direct"] = "camera"


class Session(Strict):
    id: str = Field(pattern=r"^vrf_[a-zA-Z0-9_-]{24}$")


class Prefill(Session):
    nonce: str = Field(pattern=r"^[a-f0-9-]{36}$")


def adult(birth_date, today):
    born = date.fromisoformat(birth_date)
    if born > today or born.isoformat() != birth_date:
        raise ValueError("Invalid date")
    return (today.year - born.year, today.month, today.day) >= (18, born.month, born.day)


def summary(row):
    info = {key:row[key] for key in ("id", "status", "scenario", "provider", "method")}
    info.update(type="identity", expires_at=iso(row["expires"]))
    if "age_ok" in row:
        info["age_ok"] = row["age_ok"]
    return info


class Showcase:
    """All changes use the same lock as the hosted flow, including cancellation."""
    def __init__(self, store, access, enabled):
        self.store = store
        self.access = access
        self.enabled = enabled
        self.rows = {}
        self.password_hash = None
        self.deadline = 0
        self.guests = set()
        self.failures = deque()
        self.starts = deque()

    def finish(self, row, status, claims=None):
        if row["status"] != "pending":
            return row
        if row["expires"] <= time.time():
            status = "expired"
        elif status in DISPLAY_STATUSES:
            if not isinstance(claims, dict) or set(claims) != set(requested_claims(row)):
                status = "failed"
            elif (status == "sandbox_partial") != (claims.get("nationalities") == []):
                status = "failed"
            elif row["scenario"] in PREFILL_SCENARIOS:
                # Only these explicit demos can transfer PID values to the initiating
                # tab. Never put them into a status response or workspace record.
                row["prefill"] = {name:claims[name] for name in requested_claims(row)}
                row["clear_at"] = time.time() + PREFILL_TTL
            elif row["scenario"] == "shop":
                try:
                    row["age_ok"] = adult(claims["birth_date"], datetime.now(timezone.utc).date())
                except (TypeError, ValueError):
                    status = "failed"
        elif status not in ("expired", "failed", "cancelled", "declined"):
            status = "failed"
        row["status"] = status
        row.pop("tx", None)
        row.pop("qr", None)
        self.store.transactions.pop(row["id"], None)
        return row

    def revoke(self):
        for row in self.rows.values():
            if row["owner"] in self.guests:
                self.finish(row, "cancelled")
                row.pop("prefill", None)
        self.guests.clear()
        self.password_hash = None
        self.deadline = 0

    def expire(self):
        now = time.time()
        if self.password_hash and now >= self.deadline:
            self.revoke()
        for sid, row in list(self.rows.items()):
            if "prefill" in row and now >= row["clear_at"]:
                row.pop("prefill")
            if now >= row["expires"]:
                self.finish(row, "expired")
                if now >= row["expires"] + 60:
                    del self.rows[sid]

    def owner(self, request):
        if not self.enabled:
            raise HTTPException(409, "d-you sandbox unavailable.")
        self.expire()
        guest = digest(request.cookies.get(COOKIE, ""))
        try:
            return self.access.operator(request)
        except HTTPException as error:
            if error.status_code != 401 or guest not in self.guests:
                raise
            return guest

    def owned(self, request, sid):
        owner = self.owner(request)
        row = self.rows.get(sid)
        if not row or row["owner"] != owner:
            raise HTTPException(404, "Demo unavailable.")
        return row

    def router(self, verifier):
        api = APIRouter(include_in_schema=False)
        store = self.store

        @api.get("/showcase/access")
        def access(request: Request):
            with store.lock:
                unlocked = False
                if self.enabled:
                    try:
                        self.owner(request)
                        unlocked = True
                    except HTTPException as error:
                        if error.status_code != 401:
                            raise
                info = {"dyou":self.enabled, "unlocked":unlocked}
                if self.enabled and verifier.bank_enabled:
                    info["bank_full"] = True
                if self.enabled and verifier.overview_enabled:
                    info["overview"] = True
                return info

        @api.get("/admin/demo-password")
        def current(request: Request):
            self.access.operator(request)
            with store.lock:
                self.expire()
                return {"enabled":self.enabled, "expires_at":iso(self.deadline) if self.deadline else None}

        @api.post("/admin/demo-password")
        def manage(request: Request, body: PasswordAction):
            self.access.operator(request)
            with store.lock:
                if not self.enabled:
                    raise HTTPException(409, "d-you sandbox unavailable.")
                self.revoke()
                if body.action == "revoke":
                    return {"expires_at":None}
                alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
                password = "-".join("".join(secrets.choice(alphabet) for _ in range(4)) for _ in range(3))
                self.password_hash = digest(password)
                self.deadline = int(time.time()) + DEMO_TTL
                self.failures.clear()
                return {"password":password, "expires_at":iso(self.deadline)}

        @api.post("/showcase/unlock")
        def unlock(body: Unlock, response: Response):
            with store.lock:
                self.expire()
                now = time.time()
                while self.failures and self.failures[0] <= now - 60:
                    self.failures.popleft()
                if len(self.failures) >= 10 or len(self.guests) >= 64:
                    raise HTTPException(429, "Too many attempts.")
                if not self.password_hash or not hmac.compare_digest(
                        digest(body.password.strip().upper()), self.password_hash):
                    self.failures.append(now)
                    raise HTTPException(401, "Invalid or expired demo password.")
                token = secrets.token_urlsafe(32)
                self.guests.add(digest(token))
                response.set_cookie(COOKIE, token, secure=True, httponly=True, samesite="strict",
                                    path="/", max_age=max(1, int(self.deadline - now)))
                return {"unlocked":True}

        @api.post("/showcase/start")
        def start(request: Request, body: Start):
            with store.lock:
                owner = self.owner(request)
                if body.scenario == "prefill_full" and not verifier.bank_enabled:
                    raise HTTPException(409, "Extended bank registration unavailable.")
                if body.scenario == "overview" and not verifier.overview_enabled:
                    raise HTTPException(409, "Overview registration unavailable.")
                now = int(time.time())
                row = next((r for r in self.rows.values() if r["owner"] == owner and r["nonce"] == body.nonce), None)
                if row and (row["scenario"] != body.scenario or row["method"] != body.method):
                    raise HTTPException(409, "Different demo request.")
                if row and row["status"] == "pending" and body.method == "direct" and "tx" not in row:
                    raise HTTPException(409, "Scanner request is starting.")
                if not row:
                    while self.starts and self.starts[0] <= now - 60:
                        self.starts.popleft()
                    pending = [r for r in self.rows.values() if r["status"] == "pending"]
                    if len(self.starts) >= 20 or len(pending) >= 40 or sum(r["owner"] == owner for r in pending) >= 5:
                        raise HTTPException(429, "Demo limit reached.")
                    self.starts.append(now)
                    expiry = now + (DIRECT_TTL if body.method == "direct" else SESSION_TTL)
                    if owner in self.guests:
                        expiry = min(expiry, self.deadline)
                    row = dict(id=uid("vrf"), owner=owner, scenario=body.scenario, nonce=body.nonce, method=body.method,
                               status="pending", provider="eudi_sandbox", kind="identity", expires=expiry)
                    self.rows[row["id"]] = row
                result = summary(row)
                if row["status"] != "pending":
                    return result
                if body.method == "camera":
                    result["verification_url"] = store.base_url + "/verify#" + store.ticket(row["id"])
                    return result
                if "qr" in row:
                    return {**result, "qr":row["qr"]}

            # Only isolated demos may omit the same-device browser callback.
            # Never keep the store lock during network calls or QR rendering.
            try:
                tx = verifier.start(requested_claims(row))
                qr = qr_data(tx.wallet_url)
            except VerifierError:
                with store.lock:
                    self.finish(row, "failed")
                raise HTTPException(502, "Cannot start scanner request.") from None
            with store.lock:
                row = self.owned(request, row["id"])
                if row["status"] != "pending":
                    return summary(row)
                row.update(tx=tx, qr=qr)
                return {**summary(row), "qr":qr}

        @api.post("/showcase/status")
        def status(request: Request, body: Session):
            with store.lock:
                row = self.owned(request, body.id)
                tx = row.get("tx")
                if not tx or row.get("polling") or time.monotonic() < row.get("next_poll", 0):
                    return summary(row)
                row["polling"] = True
            try:
                # The verifier validates the original nonce, holder, issuer and status.
                # The desktop supplies neither the verifier transaction id nor its nonce.
                outcome = verifier.poll(tx.transaction_id, tx.nonce, requested_claims(row))
                status = wallet_status(row, outcome)
                claims, step = outcome.claims, outcome.step
            except VerifierError:
                status, claims, step = "failed", None, "verifier_response"
            with store.lock:
                row["polling"] = False
                row["next_poll"] = time.monotonic() + 1
                # Re-check the owner and expiry after I/O. Cancellation wins a race
                # with a late wallet response, including during a method switch.
                row = self.owned(request, body.id)
                if status != "pending" and row["status"] == "pending":
                    self.finish(row, status, claims)
                    if row["status"] == "failed":
                        # Like the browser callback, record only a verifier-defined code.
                        logging.getLogger(__name__).warning("EUDI verification failed at %s", failure_step(step or "claim_set"))
                return summary(row)

        @api.post("/showcase/prefill")
        def prefill(request: Request, body: Prefill):
            with store.lock:
                row = self.owned(request, body.id)
                if (row["scenario"] not in PREFILL_SCENARIOS or row["status"] not in DISPLAY_STATUSES
                        or not hmac.compare_digest(row["nonce"], body.nonce) or "prefill" not in row):
                    raise HTTPException(404, "Application details unavailable.")
                return row.pop("prefill")

        @api.post("/showcase/cancel")
        def cancel(request: Request, body: Session):
            with store.lock:
                row = self.owned(request, body.id)
                return summary(self.finish(row, "cancelled"))

        return api
