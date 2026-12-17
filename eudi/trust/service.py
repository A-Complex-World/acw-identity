"""Private d-you test PID trust checks. No simulator, production or generic PKI mode."""
import base64
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import math
import re
import threading
import time
import zlib

import httpx
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, utils
from fastapi import FastAPI, Request, Response
from starlette.concurrency import run_in_threadpool

# A new signed list requires explicit review before updating these sandbox pins.
LIST_URL = "https://trustlists-sandbox.eudihub.de/pid-provider.jwt"
LIST_HASH = "6375f6606ec814bf97bd1f71dd6ece7ab670c990aca553cd9cb67de61d6905fe"
LIST_SIGNER = "56a70ff70cc47b4e91216b8da7b93ffacad34883cded5d881dea8e73d1982f56"
ROOT_URL = "https://www1.d-trust.net/cgi-bin/Deutschland_PID-Provider_Root_Test_CA_1_2026.crt"
ROOT_HASH = "1020e9d2f8480bdae650727405d43ca291185404e6d629924192e5dad98ed304"
SERVICES = {
    "PID": ("Issuance", "5faca6171fd9cdbadf3afed724576b523b8e76f7c22f4c786e72f8e503b7cbab"),
    "PIDStatus": ("Revocation", "172182e25aee26ad1dd2a680f7a8573b14f41aec47ada3383a13cdd8a026e576"),
}
CRL_URL = re.compile(r"https?://(?:crl\.d-trust\.net|crl\.pid-provider\.bundesdruckerei\.de)/crl/[A-Za-z0-9._-]+\.crl", re.I)
STATUS_URL = re.compile(r"https://(?:[a-z0-9-]+\.)*pid-provider\.bundesdruckerei\.de/[A-Za-z0-9._~/?=&%-]+")
MAX_BYTES = 2 * 1024 * 1024

class CheckError(ValueError):
    """Only a static step name may cross the private /pid interface."""
    def __init__(self, step):
        super().__init__(step)
        self.step = step

@contextmanager
def checking(step):
    try:
        yield
    except Exception as exc:
        raise CheckError(step) from exc

def require(condition):
    if not condition:
        raise ValueError("Invalid sandbox evidence")

def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs))
    return obj

def b64(s):
    return base64.b64decode(s + "=" * (-len(s) % 4), validate=True)

def url64(s):
    require(re.fullmatch(r"[a-zA-Z0-9_-]+", s))
    return b64(s.replace("-", "+").replace("_", "/"))

def parse(token, typ):
    first, second, signature = token.split(".")
    header = json.loads(url64(first).decode(), object_pairs_hook=unique)
    require(header["typ"] == typ and not {"crit","jwk","jku","x5u","b64"}.intersection(header))
    return header, second, (first+"."+second).encode("ascii"), url64(signature)

def signed(parts, signer, algorithm="ES256"):
    header, encoded, data, raw = parts
    digest, curve = {"ES256": (hashes.SHA256(), ec.SECP256R1), "ES384": (hashes.SHA384(), ec.SECP384R1),
                     "ES512": (hashes.SHA512(), ec.SECP521R1)}[algorithm]
    key = signer.public_key()
    require(header["alg"] == algorithm and isinstance(key, ec.EllipticCurvePublicKey) and isinstance(key.curve, curve))
    n = (key.key_size + 7) // 8
    require(len(raw) == 2*n)
    sig = utils.encode_dss_signature(int.from_bytes(raw[:n], "big"), int.from_bytes(raw[n:], "big"))
    key.verify(sig, data, ec.ECDSA(digest))
    return json.loads(url64(encoded).decode(), object_pairs_hook=unique)

def download(url, accept="*/*"):
    headers = {"Accept":accept, "Accept-Encoding":"identity"}
    if accept == "application/statuslist+jwt":
        headers["Cache-Control"] = "no-cache, no-store"
    with httpx.stream("GET", url, headers=headers,
                      timeout=5, follow_redirects=False, trust_env=False) as response:
        require(response.status_code == 200 and response.headers.get("content-encoding","identity") == "identity")
        data = bytearray()
        for block in response.iter_raw():
            require(len(data)+len(block) <= MAX_BYTES)
            data.extend(block)
        return bytes(data)

def current(cert):
    now = datetime.now(timezone.utc)
    require(cert.not_valid_before_utc <= now < cert.not_valid_after_utc)
    require(not any(ext.critical and isinstance(ext.value, x509.UnrecognizedExtension) for ext in cert.extensions))

def pinned(cert, pin):
    current(cert)
    require(cert.fingerprint(hashes.SHA256()).hex() == pin)

def extension(cert, cls):
    return cert.extensions.get_extension_for_class(cls).value

def check_crl(cert, issuer):
    # Only follow fixed-host distribution points of an already authenticated certificate.
    require(extension(issuer, x509.KeyUsage).crl_sign)
    for dp in extension(cert, x509.CRLDistributionPoints):
        for name in dp.full_name or []:
            if not isinstance(name, x509.UniformResourceIdentifier) or not CRL_URL.fullmatch(name.value):
                continue
            try:
                raw = download(name.value.replace("http://", "https://", 1))
            except httpx.HTTPError:
                continue
            crl = x509.load_der_x509_crl(raw)
            now = datetime.now(timezone.utc)
            require(crl.issuer == issuer.subject and crl.is_signature_valid(issuer.public_key()))
            require(crl.last_update_utc <= now < crl.next_update_utc)
            require(not any(ext.critical for ext in crl.extensions))
            require(crl.get_revoked_certificate_by_serial_number(cert.serial_number) is None)
            return crl.next_update_utc.timestamp()
    raise ValueError("No current CRL")

def load_anchors():
    token = download(LIST_URL).strip()
    require(hashlib.sha256(token).hexdigest() == LIST_HASH)
    parts = parse(token.decode("ascii"), "trustlist+jwt")
    signer = x509.load_der_x509_certificate(b64(parts[0]["x5c"][0]))
    pinned(signer, LIST_SIGNER)
    listing = signed(parts, signer)["LoTE"]
    info = listing["ListAndSchemeInformation"]
    require(info["LoTESequenceNumber"] == 6 and info["SchemeTerritory"] == "DE"
            and info["LoTEType"] == "http://uri.etsi.org/19602/LoTEType/EUPIDProvidersList")
    deadline = datetime.fromisoformat(info["NextUpdate"]).timestamp()
    require(datetime.fromisoformat(info["ListIssueDateTime"]).timestamp() <= time.time() < deadline)
    root = x509.load_der_x509_certificate(download(ROOT_URL))
    pinned(root, ROOT_HASH)
    provider, = listing["TrustedEntitiesList"]
    services = [item["ServiceInformation"] for item in provider["TrustedEntityServices"]]
    anchors = {}
    for kind, (role, pin) in SERVICES.items():
        service, = [s for s in services if s["ServiceTypeIdentifier"] == "http://uri.etsi.org/19602/SvcType/PID/"+role]
        entry, = service["ServiceDigitalIdentity"]["X509Certificates"]
        ca = x509.load_der_x509_certificate(b64(entry["val"]))
        pinned(ca, pin)
        ca.verify_directly_issued_by(root)
        require(extension(ca, x509.BasicConstraints).ca and extension(ca, x509.KeyUsage).key_cert_sign)
        deadline = min(deadline, check_crl(ca, root), ca.not_valid_after_utc.timestamp())
        anchors[kind] = ca
    return anchors, min(deadline, time.time()+3600, signer.not_valid_after_utc.timestamp(), root.not_valid_after_utc.timestamp())

_lock = threading.Lock()
_snapshot = None

def anchors():
    global _snapshot
    with _lock:
        if _snapshot is None or time.time() >= _snapshot[1]:
            _snapshot = load_anchors()
        require(time.time() < _snapshot[1])
        return _snapshot[0]

def trusted_leaf(chain, kind):
    require(kind in SERVICES and type(chain) is list and len(chain) == 1)
    ca = anchors()[kind]
    cert = x509.load_der_x509_certificate(b64(chain[0]))
    current(cert)
    cert.verify_directly_issued_by(ca)
    usage = extension(cert, x509.KeyUsage)
    require(usage.digital_signature and not usage.key_cert_sign and not usage.crl_sign)
    try:
        require(not extension(cert, x509.BasicConstraints).ca)
    except x509.ExtensionNotFound:
        pass
    check_crl(cert, ca)
    return cert, ca

def verified_claims(token, typ, role):
    prefix = "status" if role == "PIDStatus" else "issuer"
    with checking(prefix + "_format"):
        parts = parse(token, typ)
    with checking(prefix + "_certificate"):
        cert, _ = trusted_leaf(parts[0]["x5c"], role)
    with checking(prefix + "_signature"):
        claims = signed(parts, cert, parts[0]["alg"] if role == "PIDStatus" else "ES256")
    # German SD-JWT PIDs can have nbf/exp without iat. The provider rounds
    # nbf to Berlin midnight, so it cannot stand in for the signing instant.
    # Older PIDs and status lists with iat still require a valid issuance time.
    with checking(prefix + "_time_format"):
        require(type(claims.get("exp")) is int)
        if "nbf" in claims:
            require(type(claims["nbf"]) is int)
        if "iat" in claims:
            require(type(claims["iat"]) is int)
        else:
            require(role == "PID" and "nbf" in claims)
    now = time.time()
    with checking(prefix + "_expired"):
        require(now < claims["exp"])
    if "nbf" in claims:
        with checking(prefix + "_not_yet_valid"):
            require(claims["nbf"] <= now)
    if "iat" in claims:
        with checking(prefix + "_issued_at"):
            require(cert.not_valid_before_utc.timestamp() <= claims["iat"] <= now)
    return claims

def check_status(status, uri, index, *, fetched_at):
    with checking("status_subject"):
        require(status["sub"] == uri)
    with checking("status_freshness"):
        # Token Status List §13.7 measures cache lifetime from retrieval.
        # The signed exp checked in verified_claims is the absolute deadline.
        if "ttl" in status:
            ttl = status["ttl"]
            require(type(ttl) in (int, float) and 0 < ttl < math.inf)
            require(0 <= time.monotonic() - fetched_at < ttl)
    with checking("status_list"):
        listing = status["status_list"]
        bits = listing["bits"]
        require(type(bits) is int and bits in (1, 2, 4, 8))
        decoder = zlib.decompressobj()
        raw = decoder.decompress(url64(listing["lst"]), MAX_BYTES + 1)
        require(decoder.eof and not decoder.unused_data and len(raw) <= MAX_BYTES)
    with checking("status_index"):
        require(type(index) is int and index >= 0)
        byte, shift = divmod(index * bits, 8)
        require(byte < len(raw))
    with checking("status_not_valid"):
        require((raw[byte] >> shift) & ((1 << bits) - 1) == 0)

def verify_pid(jwt):
    pid = verified_claims(jwt, "dc+sd-jwt", "PID")
    with checking("issuer_profile"):
        require(pid["vct"] == "urn:eudi:pid:de:1" and pid["iss"].rstrip("/") == "https://preprod.pid-provider.bundesdruckerei.de")
    with checking("status_reference"):
        ref = pid["status"]["status_list"]
        uri, index = ref["uri"], ref["idx"]
    with checking("status_origin"):
        require(STATUS_URL.fullmatch(uri))
    with checking("status_download"):
        token = download(uri, "application/statuslist+jwt").strip().decode("ascii")
        fetched_at = time.monotonic()
    status = verified_claims(token, "statuslist+jwt", "PIDStatus")
    check_status(status, uri, index, fetched_at=fetched_at)

def evaluate(body, path):
    if path == "/pid":
        verify_pid(body["issuer_jwt"])
        return {"trusted": True}
    require(body.get("useCase") is None)
    _, ca = trusted_leaf(body["chain"], body["verificationContext"])
    return {"trusted":True, "trustAnchor":base64.b64encode(ca.public_bytes(serialization.Encoding.DER)).decode().rstrip("=")}

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

@app.get("/ready")
def ready():
    try:
        anchors()
        return {"ready": True}
    except Exception:
        return Response(status_code=503)

@app.post("/trust")
@app.post("/pid")
async def validate(request: Request):
    try:
        require(0 < int(request.headers["content-length"]) <= 131072 and "transfer-encoding" not in request.headers)
        body = json.loads((await request.body()).decode(), object_pairs_hook=unique)
        return await run_in_threadpool(evaluate, body, request.url.path)
    except CheckError as error:
        return {"trusted": False, "step": error.step}
    except Exception:
        # Never log JWTs, certificate contents, status URLs, or parser errors.
        return {"trusted": False}
