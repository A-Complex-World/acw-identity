"""Private adapter to the EU reference verifier endpoint. Test PID only.

The backend implements the cryptography, trust policy, status checks and
OpenID4VP protocol. This adapter cannot accept a presentation from a browser.
See VERIFIER.md for the required verifier and trust configuration.
"""
from __future__ import annotations

import base64
import hashlib
import http.client
import json
import os
import re
import secrets
import time
from dataclasses import dataclass, field
from datetime import date
from urllib.parse import urlencode, urlsplit

_ID = re.compile(r"[A-Za-z0-9_-]{16,256}")
_BANK_PATHS = {
    "street_address": ["address", "street_address"],
    "postal_code": ["address", "postal_code"],
    "locality": ["address", "locality"],
    "country": ["address", "country"],
    "nationalities": ["nationalities"],
    "birth_place": ["place_of_birth", "locality"],
}
BANK_CLAIMS = ("given_name", "family_name", "birth_date", *_BANK_PATHS)
_AGE_PATHS = {f"age_over_{n}":["age_equal_or_over", str(n)] for n in (12,13,14,16,18,21,65)}
_OVERVIEW_FIELDS = ("birth_name", "title", "issuing_authority", "issuing_country",
                    "source_document_type", "raw_eid_birth_date")
OVERVIEW_CLAIMS = (*BANK_CLAIMS, "region", *_OVERVIEW_FIELDS, *_AGE_PATHS)
_PATHS = {
    **_BANK_PATHS,
    "given_name": ["given_name"],
    "family_name": ["family_name"],
    "birth_date": ["birthdate"],
    "region": ["address", "region"],
    **{name:[name] for name in _OVERVIEW_FIELDS},
    **_AGE_PATHS,
}
_MAX_BYTES = 256 * 1024
_TRUST_STEPS = frozenset({
    "issuer_format", "issuer_certificate", "issuer_signature", "issuer_validity", "issuer_profile",
    "issuer_time_format", "issuer_expired", "issuer_not_yet_valid", "issuer_issued_at",
    "status_reference", "status_origin", "status_download", "status_format", "status_certificate",
    "status_signature", "status_validity", "status_subject", "status_freshness", "status_list",
    "status_time_format", "status_expired", "status_not_yet_valid", "status_issued_at",
    "status_index", "status_not_valid",
})


_FAILURE_STEPS = _TRUST_STEPS.union(_PATHS, {
    "presentation_format", "issuer_header", "issuer_encoding", "issuer_pin", "trust_service",
    "trust_rejected", "credential_metadata", "age_threshold", "birthdate", "name", "response_code",
    "wallet_error", "presentation_query", "presentation_count", "credential_validation",
    "verifier_response", "response_timeout", "claim_set", "nationalities_empty",
})


def failure_step(step):
    """Only locally defined failure categories may appear in diagnostic logs."""
    return step if isinstance(step,str) and step in _FAILURE_STEPS else "unknown"


class VerifierError(Exception):
    """Configuration or upstream failure. Never include request or response data."""


@dataclass(frozen=True, repr=False)
class Transaction:
    transaction_id: str
    wallet_url: str
    nonce: str


@dataclass(frozen=True)
class Outcome:
    status: str
    claims: dict[str, str | bool | list[str]] = field(default_factory=dict, repr=False)
    # Internal check label only. Never return this to the holder or workspace.
    step: str | None = field(default=None, compare=False, repr=False)


def _unique(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("Duplicate key")
        result[key] = value
    return result


def _object(raw: bytes) -> dict:
    obj = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    if type(obj) is not dict:
        raise ValueError("JSON object required")
    return obj


def _origin(value: str, *, public: bool) -> str:
    # Only deployment configuration supplies an origin. Never follow a redirect
    # or open the request_uri that is destined for the wallet.
    try:
        parts = urlsplit(value)
        if (re.fullmatch(r"https?://[a-zA-Z0-9.-]+(?::[0-9]{1,5})?/?", value)
                and parts.hostname and parts.port != 0
                and (parts.scheme == "https" or (not public and (
                    parts.hostname == "127.0.0.1" or
                    re.fullmatch(r"[a-z][a-z0-9-]*", parts.hostname)
                )))):
            return value.rstrip("/")
    except ValueError:
        pass
    raise VerifierError("Invalid verifier origin")


def _check_claims(claims, bank_enabled, overview_enabled):
    if not isinstance(claims, (list, tuple)) or not claims:
        raise VerifierError("Unsupported PID query")
    if overview_enabled and tuple(claims) == OVERVIEW_CLAIMS:
        return
    if bank_enabled and tuple(claims) == BANK_CLAIMS:
        return
    if tuple(claims) == ("age_over_18",):
        return
    if (any(k not in ("given_name","family_name","birth_date") for k in claims)
            or len(set(claims)) != len(claims)):
        raise VerifierError("Unsupported PID query")


def _dcql_claims(claims):
    if "nationalities" not in claims:
        return {"claims": [{"path": _PATHS[name]} for name in claims]}
    # German PID has one actual nationality. d-you iOS can drop an array
    # wildcard when building the response. Prefer an explicit numeric index,
    # retaining the wildcard for wallets that cannot match that index.
    common = [name for name in claims if name != "nationalities"]
    fields = [{"id": name, "path": _PATHS[name]} for name in common]
    fields.extend([{"id": "nationality", "path": ["nationalities", 0]},
                   {"id": "nationalities", "path": ["nationalities", None]}])
    return {"claims": fields, "claim_sets": [common + ["nationality"], common + ["nationalities"]]}


def _issuer_failure(compact: str, pins: set[str], *, dyou=False) -> str | None:
    # Additional narrowing of the backend's trusted issuers, never a substitute
    # for verifying the SD-JWT. Only the exact signing leaf may match the pin.
    if not isinstance(compact, str) or not compact.isascii():
        return "presentation_format"
    try:
        issuer, _, key_binding = compact.partition("~")
        if issuer.count(".") != 2 or key_binding.rsplit("~", 1)[-1].count(".") != 2:
            return "presentation_format"
        head = issuer.split(".", 1)[0]
        if len(head) > 65536 or not re.fullmatch(r"[A-Za-z0-9_-]+", head):
            return "issuer_header"
        header = _object(base64.urlsafe_b64decode(head + "=" * (-len(head) % 4)))
        chain = header.get("x5c")
        if (header.get("alg") != "ES256" or not isinstance(chain, list) or not chain
                or not isinstance(chain[0], str) or not chain[0]
                or any(k in header for k in ("jwk", "jku", "x5u"))):
            return "issuer_header"
        if not dyou:
            leaf = base64.b64decode(chain[0], validate=True)
            return None if hashlib.sha256(leaf).hexdigest() in pins else "issuer_pin"
        if len(chain) != 1 or header.get("typ") != "dc+sd-jwt":
            return "issuer_header"
        # Match the trust service's Base64 handling for an unpadded x5c.
        # Forward the original, signed bytes without rewriting the header.
        base64.b64decode(chain[0] + "=" * (-len(chain[0]) % 4), validate=True)
    except (ValueError, RecursionError):
        return "issuer_encoding"

    # Never forward the disclosures or holder binding to the private validator.
    connection = http.client.HTTPConnection("trust", 8080, timeout=20)
    try:
        connection.request("POST", "/pid", json.dumps({"issuer_jwt": issuer}),
                           {"Content-Type":"application/json"})
        with connection.getresponse() as reply:
            if reply.status != 200 or reply.headers.get_content_type() != "application/json":
                return "trust_service"
            raw = reply.read(1025)
            if len(raw) > 1024:
                return "trust_service"
            result = _object(raw)
            if result == {"trusted": True} and result["trusted"] is True:
                return None
            step = result.get("step")
            return step if isinstance(step, str) and step in _TRUST_STEPS else "trust_rejected"
    except (ValueError, RecursionError, OSError, http.client.HTTPException):
        return "trust_service"
    finally:
        connection.close()


def _filter(payload: dict, claims, vct: str) -> Outcome:
    # Accept only validated output of /utilities/validations/sdJwtVc.
    # No claims are taken directly from the encoded JWT or its disclosures.
    now = time.time()
    if (payload.get("vct") != vct or "error" in payload or "errors" in payload
            or not isinstance(payload.get("iss"), str) or not payload["iss"].strip()
            or type(payload.get("exp")) is not int or now >= payload["exp"]
            or type(payload.get("nbf", 0)) is not int or now < payload.get("nbf", 0)):
        return Outcome("failed", step="credential_metadata")
    selected = {}
    overview = tuple(claims) == OVERVIEW_CLAIMS
    for name in claims:
        value = payload
        for component in _PATHS[name]:
            value = value.get(component) if isinstance(value, dict) else None
        if name in _AGE_PATHS:
            # A negative threshold is a valid display value, never a successful age proof.
            if type(value) is not bool or (not overview and not value):
                return Outcome("failed", step="age_threshold")
        elif name == "raw_eid_birth_date":
            if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}",value):
                return Outcome("failed", step="raw_eid_birth_date")
            # Unknown month/day components can be 00. Validate known components
            # without changing the original eID string returned to the user.
            year, month, day = map(int,value.split("-"))
            try:
                date(year,month or 1,day or 1)
            except ValueError:
                return Outcome("failed", step="raw_eid_birth_date")
        elif overview and name in ("title","birth_name","street_address","postal_code","locality",
                                    "region","country","birth_place") and value == "":
            # Keep issuer-supplied empty strings distinct from undisclosed claims.
            selected[name] = ""
            continue
        elif name == "nationalities":
            # Only the two display demos can show a verified PID with an
            # explicitly empty list. Validate every remaining field first.
            if value == [] and tuple(claims) in (BANK_CLAIMS, OVERVIEW_CLAIMS):
                selected[name] = []
                continue
            if (not isinstance(value, list) or not 1 <= len(value) <= 16
                    or not all(isinstance(v, str) and re.fullmatch("[A-Z]{2}", v) for v in value)):
                return Outcome("failed", step="nationalities")
        elif name in ("country", "issuing_country"):
            if not isinstance(value, str) or not re.fullmatch("[A-Z]{2}", value):
                return Outcome("failed", step=name)
        elif name == "birth_date":
            try:
                if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value:
                    return Outcome("failed", step="birthdate")
                if date.fromisoformat(value) > date.today():
                    return Outcome("failed", step="birthdate")
            except ValueError:
                return Outcome("failed", step="birthdate")
        elif (not isinstance(value, str) or not value.strip() or len(value) > 256
              or not value.isprintable()):
            return Outcome("failed", step=name if name in _PATHS else "name")
        selected[name] = value
    if selected.get("nationalities") == []:
        return Outcome("partial", selected, step="nationalities_empty")
    return Outcome("verified", selected)


class Verifier:
    """Blocking client for one configured RP. Call in a worker, not an event loop."""

    @classmethod
    def from_env(cls):
        return cls(os.environ)

    def __init__(self, env):
        self._backend = urlsplit(_origin(env.get("EUDI_VERIFIER_URL", ""), public=False))
        self._wallet = _origin(env.get("EUDI_WALLET_ORIGIN", ""), public=True)
        self._app_url = env.get("ACW_BASE_URL", "")
        self._client = env.get("EUDI_CLIENT_ID", "")
        self._use = env.get("EUDI_INTENDED_USE_ID", "")
        self._age_use = env.get("EUDI_AGE_INTENDED_USE_ID") or self._use
        self._vct = env.get("EUDI_PID_VCT") or "urn:eudi:pid:de:1"
        mode = env.get("EUDI_TRUST_MODE", "leaf")
        if mode not in ("leaf", "dyou"):
            raise VerifierError("Invalid EUDI_TRUST_MODE")
        self._dyou = mode == "dyou"
        self._bank_use = env.get("EUDI_BANK_INTENDED_USE_ID", "")
        if self._bank_use and (not self._dyou or self._bank_use != "acw_bank" or self._bank_use == self._use):
            raise VerifierError("Use a separate bank registration on the d-you stack")
        self.bank_enabled = bool(self._bank_use)
        self._overview_use = env.get("EUDI_OVERVIEW_INTENDED_USE_ID", "")
        if self._overview_use and (not self._dyou or self._overview_use != "acw_overview"
                                   or self._overview_use in (self._use, self._age_use)):
            raise VerifierError("Use a separate overview registration on the d-you stack")
        self.overview_enabled = bool(self._overview_use)
        pins = env.get("EUDI_ISSUER_CERT_SHA256", "")
        self._pins = {x.strip().lower() for x in pins.split(",")} if pins else set()
        self._token = env.get("EUDI_VERIFIER_TOKEN", "")
        if not re.fullmatch(r"x509_hash:[A-Za-z0-9_-]{43}", self._client):
            raise VerifierError("Invalid EUDI_CLIENT_ID")
        if not all(re.fullmatch(r"[A-Za-z0-9:_.-]{1,160}", x) for x in (self._use, self._age_use, self._vct)):
            raise VerifierError("Missing or invalid intended use or PID type")
        if self._dyou:
            if (self._pins or self._vct != "urn:eudi:pid:de:1" or env.get("EUDI_PROFILE") != "identity"
                    or self._backend.geturl() != "http://verifier:8080"):
                raise VerifierError("Use the dedicated d-you sandbox stack with the identity profile")
        elif not self._pins or not all(re.fullmatch(r"[0-9a-f]{64}", x) for x in self._pins):
            raise VerifierError("Missing or invalid issuer signing certificate pin")
        if self._token and not re.fullmatch(r"[A-Za-z0-9_~./+=-]{1,4096}", self._token):
            raise VerifierError("Invalid verifier token")

    def _request(self, method, path, *, body=None, form=False):
        headers = {"Accept": "application/json", "Cache-Control": "no-store"}
        if self._token:
            headers["Authorization"] = "Bearer " + self._token
        data = None
        if body is not None:
            if form:
                data = urlencode(body).encode()
                headers["Content-Type"] = "application/x-www-form-urlencoded"
            else:
                data = json.dumps(body).encode()
                headers["Content-Type"] = "application/json"
        connection = (http.client.HTTPSConnection if self._backend.scheme == "https"
                      else http.client.HTTPConnection)
        try:
            # No redirects or environment proxy. HTTPSConnection verifies CA and hostname.
            conn = connection(self._backend.hostname, self._backend.port, timeout=5)
            try:
                conn.request(method, path, data, headers)
                with conn.getresponse() as res:
                    if res.status not in (200, 400, 404):
                        raise VerifierError("Unexpected verifier HTTP status")
                    raw = res.read(_MAX_BYTES + 1)
                    if len(raw) > _MAX_BYTES:
                        raise VerifierError("Oversized verifier reply")
                    if res.status == 404 or (res.status == 400 and not raw):
                        return res.status, {}
                    if res.headers.get_content_type() != "application/json":
                        raise VerifierError("Expected verifier JSON")
                    return res.status, _object(raw)
            finally:
                conn.close()
        except (OSError, ValueError, RecursionError, http.client.HTTPException):
            raise VerifierError("Verifier inaccessible or invalid reply") from None

    def start(self, claims, redirect_uri_template: str | None = None) -> Transaction:
        _check_claims(claims, self.bank_enabled, self.overview_enabled)
        use = self._age_use if "age_over_18" in claims else self._use
        if tuple(claims) == OVERVIEW_CLAIMS:
            use = self._overview_use
        elif tuple(claims) == BANK_CLAIMS:
            use = self._bank_use
        nonce = secrets.token_urlsafe(32)
        request = {
            "profile": "haip",
            "nonce": nonce,
            "response_mode": "direct_post.jwt",
            "jar_mode": "by_reference",
            "request_uri_method": "post",
            "intended_use_id": use,
            "dcql_query": {"credentials": [{
                "id": "pid",
                "format": "dc+sd-jwt",
                "meta": {"vct_values": [self._vct]},
                "require_cryptographic_holder_binding": True,
                **_dcql_claims(claims),
            }]},
        }
        if redirect_uri_template is not None:
            origin = _origin(self._app_url, public=True)
            template = re.escape(origin) + r"/return#[A-Za-z0-9._-]{16,512}\.\{RESPONSE_CODE\}"
            if not isinstance(redirect_uri_template, str) or not re.fullmatch(template, redirect_uri_template):
                raise VerifierError("Invalid browser return template")
            request["wallet_response_redirect_uri_template"] = redirect_uri_template
        status, reply = self._request("POST", "/ui/presentations", body=request)
        tx_id = reply.get("transaction_id")
        uri = reply.get("request_uri")
        if (status != 200 or "error" in reply or reply.get("client_id") != self._client
                or reply.get("request_uri_method") != "post"
                or not isinstance(tx_id, str) or not _ID.fullmatch(tx_id)
                or not isinstance(uri, str)
                or not re.fullmatch(re.escape(self._wallet) + r"/wallet/request\.jwt/[A-Za-z0-9_-]{16,256}", uri)):
            raise VerifierError("Verifier declined or returned an unexpected request")
        # The d-you iOS sandbox registers OpenID4VP and HAIP presentation links.
        # The callback template still selects the same-device, code-bound flow.
        scheme = "openid4vp" if self._dyou or redirect_uri_template is None else "eu-eaap"
        link = scheme + "://?" + urlencode({
            "client_id": self._client, "request_uri": uri, "request_uri_method": "post",
        })
        return Transaction(tx_id, link, nonce)

    def poll(self, transaction_id: str, nonce: str, claims, response_code: str | None = None) -> Outcome:
        _check_claims(claims, self.bank_enabled, self.overview_enabled)
        if (not isinstance(transaction_id, str) or not _ID.fullmatch(transaction_id)
                or not isinstance(nonce, str) or not _ID.fullmatch(nonce)):
            raise VerifierError("Invalid saved transaction")
        path = "/ui/presentations/" + transaction_id
        if response_code is not None:
            if not isinstance(response_code, str) or not _ID.fullmatch(response_code):
                raise VerifierError("Invalid wallet return code")
            path += "?" + urlencode({"response_code": response_code})
        status, reply = self._request("GET", path)
        if status == 404:
            return Outcome("expired")
        if status == 400:
            # Previous versions use an empty 400 while waiting. The caller
            # enforces a local expiry even if a transaction never completes.
            waiting = not reply or reply == {"error": "PresentationNotSubmitted"}
            return Outcome("pending") if waiting else Outcome("failed", step="response_code")
        if reply.get("error") is not None or reply.get("error_description") is not None:
            denied = reply.get("error") == "access_denied" and reply.get("vp_token") is None
            return Outcome("declined") if denied else Outcome("failed", step="wallet_error")
        tokens = reply.get("vp_token")
        if not isinstance(tokens, dict) or set(tokens) != {"pid"}:
            return Outcome("failed", step="presentation_query")
        items = tokens["pid"]
        if not isinstance(items, list) or len(items) != 1:
            return Outcome("failed", step="presentation_count")
        failure = _issuer_failure(items[0], self._pins, dyou=self._dyou)
        if failure is not None:
            return Outcome("failed", step=failure)
        # Use the validation endpoint (not the process-only utility) with the
        # original server nonce. Audience defaults to this backend's client_id.
        try:
            status, payload = self._request("POST", "/utilities/validations/sdJwtVc",
                                            body={"sd_jwt_vc": items[0], "nonce": nonce}, form=True)
        except VerifierError:
            return Outcome("failed", step="credential_validation")
        if status != 200:
            return Outcome("failed", step="credential_validation")
        return _filter(payload, claims, self._vct)
