"""Offline tooling for the test stack. Requires cryptography, outside the app.

All inputs must have been obtained and authenticated independently. This helper
does not establish trust in a registration, PID provider, or verifier.
"""
from __future__ import annotations

import argparse
import base64
from datetime import datetime, timezone
from getpass import getpass
import json
import os
from pathlib import Path
import re
import secrets
import time

from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, utils
from cryptography.hazmat.primitives.serialization import pkcs12

TOKEN = re.compile(r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+")
ORIGIN = r"https://[a-z0-9.-]+(?::\d{1,5})?"

def check(condition, reason):
    if not condition:
        raise ValueError(reason)

def leaf(path):
    raw = path.read_bytes()
    if b"-----BEGIN CERTIFICATE-----" in raw:
        certs = x509.load_pem_x509_certificates(raw)
        check(len(certs) == 1, "Use a single certificate per file.")
        cert = certs[0]
    else:
        cert = x509.load_der_x509_certificate(raw)
    now = datetime.now(timezone.utc)
    check(cert.not_valid_before_utc <= now < cert.not_valid_after_utc, "Certificate is outside its validity period.")
    check(cert.issuer != cert.subject, "A self-issued certificate cannot be a leaf here.")
    pub = cert.public_key()
    check(isinstance(pub, ec.EllipticCurvePublicKey) and isinstance(pub.curve, ec.SECP256R1),
          "This test profile requires P-256 signing keys.")
    try:
        check(not cert.extensions.get_extension_for_class(x509.BasicConstraints).value.ca,
              "Supply a signing leaf rather than a CA certificate.")
    except x509.ExtensionNotFound:
        pass
    try:
        check(cert.extensions.get_extension_for_class(x509.KeyUsage).value.digital_signature,
              "Certificate does not permit digital signatures.")
    except x509.ExtensionNotFound:
        pass
    return cert

def fingerprint(access):
    return base64.urlsafe_b64encode(access.fingerprint(hashes.SHA256())).decode().rstrip("=")

def decode(value):
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))

def objects(compact):
    check(TOKEN.fullmatch(compact), "Expected one compact JWS.")
    header, payload, _ = compact.split(".")
    first, second = json.loads(decode(header)), json.loads(decode(payload))
    check(type(first) is dict and type(second) is dict, "Expected JSON objects.")
    return first, second

def registration(path):
    raw = path.read_text().strip()
    if TOKEN.fullmatch(raw):
        token = raw
    else:
        data = json.loads(raw)
        values = data.values() if isinstance(data, dict) else [data]
        candidates = [s for s in values if isinstance(s, str) and TOKEN.fullmatch(s)]
        check(len(candidates) == 1, "Extract one registration JWS into a separate file.")
        token = candidates[0]
    header, payload = objects(token)
    check(header.get("alg") in {"ES256","ES384","RS256","PS256","PS384","EdDSA","Ed25519"},
          "Missing or unexpected registration JWS algorithm.")
    check(payload.get("nbf", 0) <= time.time() < payload.get("exp", float("inf")),
          "Registration JWS is outside its validity period.")
    return token

def verify_jar(compact, access, registration_jws, wallet):
    """Check a disposable signed request captured against a known RP profile."""
    header, payload = objects(compact)
    signed, sig = compact.rsplit(".", 1)
    raw = decode(sig)
    check(header.get("alg") == "ES256" and len(raw) == 64, "Expected ES256 on the request object.")
    signature = utils.encode_dss_signature(int.from_bytes(raw[:32]), int.from_bytes(raw[32:]))
    access.public_key().verify(signature, signed.encode("ascii"), ec.ECDSA(hashes.SHA256()))
    check(header.get("x5c") == [base64.b64encode(access.public_bytes(serialization.Encoding.DER)).decode()],
          "Expected only the RP access leaf in x5c. Check the verifier version and keystore.")
    check(payload.get("client_id") == "x509_hash:" + fingerprint(access), "Wrong client_id.")
    check(payload.get("response_type") == "vp_token" and payload.get("response_mode") == "direct_post.jwt",
          "Expected an encrypted VP response.")
    check(re.fullmatch(re.escape(wallet) + r"/wallet/direct_post(?:/[A-Za-z0-9_-]{16,256})?",
                       payload.get("response_uri", "")), "Unexpected wallet response URI.")
    check(any(info.get("format") == "registration_cert" and info.get("data") == registration_jws
              for info in payload.get("verifier_info", []) if isinstance(info, dict)),
          "Expected registration_cert with the approved registration JWT.")
    check(payload.get("iat", float("inf")) <= time.time() + 5 and payload.get("exp", 0) > time.time(),
          "Missing or invalid request issuance or expiry.")
    check(payload.get("nonce") and payload.get("client_metadata", {}).get("jwks", {}).get("keys"),
          "Expected nonce and response encryption key.")
    credentials = payload.get("dcql_query", {}).get("credentials", [])
    check(len(credentials) == 1 and credentials[0].get("format") == "dc+sd-jwt"
          and credentials[0].get("meta", {}).get("vct_values") == ["urn:eudi:pid:de:1"],
          "Unexpected PID query.")
    paths = [claim["path"] for claim in credentials[0]["claims"]]
    check(sorted(paths) in ([["birthdate"], ["family_name"], ["given_name"]],
                            [["age_equal_or_over", "18"]]), "Unexpected claims in the PID query.")

def prepare(args, access, jws):
    check(re.fullmatch(ORIGIN, args.app) and args.app != args.wallet, "Use separate HTTPS origins.")
    check(re.fullmatch(ORIGIN + "/trust", args.trust), "Provide an HTTPS trust service ending in /trust.")
    pins = [leaf(path).fingerprint(hashes.SHA256()).hex() for path in args.issuer_leaf]
    check(access.fingerprint(hashes.SHA256()).hex() not in pins, "Do not use the RP leaf as a PID pin.")
    data = args.key.read_bytes()
    try:
        key = serialization.load_pem_private_key(data, password=None)
    except TypeError:
        key = serialization.load_pem_private_key(data, password=getpass("PEM passphrase: ").encode())
    check(key.public_key() == access.public_key(), "The private key does not match the RP certificate.")
    password = secrets.token_hex(32)
    keystore = pkcs12.serialize_key_and_certificates(
        b"acw", key, access, None, serialization.BestAvailableEncryption(password.encode()))
    target = args.out.resolve()
    check(not target.is_relative_to(Path(__file__).resolve().parents[1]),
          "Keep the output outside the project.")
    check(re.fullmatch(r"/[A-Za-z0-9_./ -]+", str(target)), "Use a simple filesystem path.")
    settings = {
        "ACW_BASE_URL": args.app,
        "EUDI_WALLET_ORIGIN": args.wallet,
        "ACW_ADMIN_PASSWORD": secrets.token_hex(32),
        "ACW_ACCESS_HASH": fingerprint(access),
        "EUDI_ISSUER_CERT_SHA256": ",".join(pins),
        "ACW_TRUST_URL": args.trust,
        "ACW_P12_FILE": "'" + str(target / "access.p12") + "'",
        "ACW_P12_PASSWORD": password,
        "ACW_REGISTRATION_JWS": jws,
    }
    old_mask = os.umask(0o077)
    try:
        target.mkdir(mode=0o700, exist_ok=False)
        (target / "access.p12").write_bytes(keystore)
        (target / "sandbox.env").write_text("".join(f"{key}={value}\n" for key,value in settings.items()))
    finally:
        os.umask(old_mask)
    print("Created access.p12 and sandbox.env in the requested private directory. Protect both files.")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--access", type=Path, required=True)
    parser.add_argument("--registration", type=Path, required=True)
    parser.add_argument("--wallet", required=True, help="Public HTTPS wallet origin")
    command = parser.add_subparsers(dest="command", required=True)
    build = command.add_parser("prepare")
    build.add_argument("--issuer-leaf", type=Path, required=True, action="append")
    build.add_argument("--key", type=Path, required=True, help="RP private key in PEM")
    build.add_argument("--trust", required=True, help="Operator-managed trust-validator endpoint")
    build.add_argument("--app", required=True, help="Public HTTPS app origin")
    build.add_argument("--out", type=Path, required=True, help="New directory outside the project")
    inspect = command.add_parser("check-jar")
    inspect.add_argument("request", type=Path, help="Freshly captured signed JAR from a disposable session")
    args = parser.parse_args()
    try:
        check(re.fullmatch(ORIGIN, args.wallet), "Provide an HTTPS wallet origin without trailing slash.")
        access, jws = leaf(args.access), registration(args.registration)
        if args.command == "prepare":
            prepare(args, access, jws)
        else:
            verify_jar(args.request.read_text().strip(), access, jws, args.wallet)
            print("Request signature and selected profile fields match. Wallet testing is still required.")
    except InvalidSignature:
        parser.error("Request signature failed against the access certificate.")
    except (OSError, KeyError, TypeError, AttributeError, IndexError, json.JSONDecodeError):
        parser.error("Check file permissions, inputs, and syntax. Use a fresh output directory.")
    except ValueError as exc:
        # Avoid dumping token fragments, PEM contents or passphrases.
        if exc.args and re.fullmatch(r"[a-zA-Z0-9 ,._/-]{4,140}", str(exc)):
            parser.error(str(exc))
        parser.error("Check the certificate, private key, passphrase or JWS encoding.")

if __name__ == "__main__":
    main()
