"""Offline tooling for the test stack. Requires cryptography, outside the app.

Verify sandbox Hub signatures against pinned issuing CAs. Operators still
check revocation, the registered purpose, PID provider and verifier separately.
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
# German sandbox WRPAC and WRPRC issuance services, sequence 4 (Dec 2026).
# Compare replacements with the independently authenticated lists before rotating.
HUB_PINS = {
    "access": "b47eb52699c19fae3a85efc01ec1ee3e589b2c11d77899c4c8ce60c9af4b62f7",
    "registration": "d6b1cf5f36f9a1ea2052167da647d490de73f188c3a9e5596e16a82863b90f3a",
}
LEGAL_RP = x509.ObjectIdentifier("0.4.0.194118.1.2")
ORG_ID = x509.ObjectIdentifier("2.5.4.97")

def check(condition, reason):
    if not condition:
        raise ValueError(reason)

def certificate(path):
    raw = path.read_bytes()
    if b"-----BEGIN CERTIFICATE-----" in raw:
        certs = x509.load_pem_x509_certificates(raw)
        check(len(certs) == 1, "Use a single certificate per file.")
        cert = certs[0]
    else:
        cert = x509.load_der_x509_certificate(raw)
    return cert

def current(cert):
    now = datetime.now(timezone.utc)
    check(cert.not_valid_before_utc <= now < cert.not_valid_after_utc, "Certificate is outside its validity period.")

def check_leaf(cert, curve):
    current(cert)
    check(cert.issuer != cert.subject, "A self-issued certificate cannot be a leaf here.")
    pub = cert.public_key()
    check(isinstance(pub, ec.EllipticCurvePublicKey) and isinstance(pub.curve, curve),
          "Unexpected certificate signing curve.")
    try:
        check(not cert.extensions.get_extension_for_class(x509.BasicConstraints).value.ca,
              "Supply a signing leaf rather than a CA certificate.")
    except x509.ExtensionNotFound:
        pass

def leaf(path):
    cert = certificate(path)
    check_leaf(cert, ec.SECP256R1)
    try:
        check(cert.extensions.get_extension_for_class(x509.KeyUsage).value.digital_signature,
              "Certificate does not permit digital signatures.")
    except x509.ExtensionNotFound:
        pass
    return cert

def fingerprint(access):
    return base64.urlsafe_b64encode(access.fingerprint(hashes.SHA256())).decode().rstrip("=")

def decode(value):
    data = base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
    check(base64.urlsafe_b64encode(data).rstrip(b"=").decode() == value, "Invalid base64url.")
    return data

def unique(pairs):
    values = dict(pairs)
    check(len(values) == len(pairs), "Duplicate JSON field.")
    return values

def objects(compact):
    check(TOKEN.fullmatch(compact), "Expected one compact JWS.")
    header, payload, _ = compact.split(".")
    first, second = (json.loads(decode(part).decode("utf-8"), object_pairs_hook=unique)
                     for part in (header, payload))
    check(type(first) is dict and type(second) is dict, "Expected JSON objects.")
    return first, second

def registration(path):
    raw = path.read_text().strip()
    if TOKEN.fullmatch(raw):
        token = raw
    else:
        data = json.loads(raw, object_pairs_hook=unique)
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

PROFILES = {
    "pid_name": [["family_name"], ["given_name"]],
    "identity": [["birthdate"], ["family_name"], ["given_name"]],
    "bank": [["address", "country"], ["address", "locality"], ["address", "postal_code"],
             ["address", "street_address"], ["birthdate"], ["family_name"], ["given_name"],
             ["nationalities"], ["place_of_birth", "locality"]],
    "overview": sorted(
        [[name] for name in ("given_name","family_name","birth_name","title","nationalities",
                             "birthdate","issuing_authority","issuing_country","source_document_type",
                             "raw_eid_birth_date")]
        + [["address",name] for name in ("street_address","postal_code","locality","region","country")]
        + [["place_of_birth","locality"]]
        + [["age_equal_or_over",str(n)] for n in (12,13,14,16,18,21,65)]),
    "age_over_18": [["age_equal_or_over", "18"]],
}

def registered_profile(jws):
    """Match the German sandbox registration structure after authenticating the input."""
    credentials = objects(jws)[1].get("credentials")
    check(isinstance(credentials, list) and len(credentials) == 1
          and credentials[0].get("format") == "dc+sd-jwt"
          and credentials[0].get("meta", {}).get("vct_values") == ["urn:eudi:pid:de:1"],
          "Expected one registered German PID credential.")
    paths = sorted(entry["path"] for entry in credentials[0]["claim"])
    for profile, expected in PROFILES.items():
        if paths == expected:
            return profile
    raise ValueError("Unsupported registered PID fields.")

def verify_hub_leaf(cert, role, ca_dir):
    ca = certificate(ca_dir / (role + ".pem"))
    check(ca.fingerprint(hashes.SHA256()).hex() == HUB_PINS[role],
          "Unexpected EUDI Hub sandbox issuing CA.")
    current(ca)
    cert.verify_directly_issued_by(ca)
    check_leaf(cert, ec.SECP256R1 if role == "access" else ec.SECP384R1)
    if role == "registration":
        # The same CA also issues the separate status-list signer's certificate.
        names = cert.subject.get_attributes_for_oid(x509.NameOID.COMMON_NAME)
        check(len(names) == 1 and re.fullmatch(r"Common Codes EUDI Hub Sandbox Registration Certificates EE [0-9]+",
                                              names[0].value), "Unexpected Hub registration signer.")
    usage = cert.extensions.get_extension_for_class(x509.KeyUsage).value
    check((usage.digital_signature or usage.content_commitment)
          and not usage.key_cert_sign and not usage.crl_sign, "Invalid Hub signing key usage.")

def verify_hub(access, token, ca_dir):
    """Verify the two direct issuer signatures and the German Hub registration JWS."""
    verify_hub_leaf(access, "access", ca_dir)
    policies = access.extensions.get_extension_for_class(x509.CertificatePolicies).value
    check(any(p.policy_identifier == LEGAL_RP for p in policies), "Missing legal person WRPAC policy.")
    header, body = objects(token)
    chain = header.get("x5c")
    check(header.get("alg") == "ES384" and header.get("typ") == "rc-wrp+jwt"
          and not {"crit", "b64", "jwk", "jku", "x5u"}.intersection(header)
          and isinstance(chain, list) and len(chain) == 1, "Unexpected Hub registration header.")
    signer = x509.load_der_x509_certificate(base64.b64decode(chain[0], validate=True))
    verify_hub_leaf(signer, "registration", ca_dir)
    signed, sig = token.rsplit(".", 1)
    raw = decode(sig)
    check(len(raw) == 96, "Invalid registration signature length.")
    signature = utils.encode_dss_signature(int.from_bytes(raw[:48]), int.from_bytes(raw[48:]))
    signer.public_key().verify(signature, signed.encode("ascii"), ec.ECDSA(hashes.SHA384()))
    ids = access.subject.get_attributes_for_oid(ORG_ID)
    check(len(ids) == 1 and body.get("sub") == ids[0].value, "Registration organisation mismatch.")
    check(all(type(body.get(k)) is int for k in ("iat", "exp"))
          and type(body.get("nbf", 0)) is int
          and signer.not_valid_before_utc.timestamp() <= body["iat"] <= time.time()
          and body.get("nbf", 0) <= time.time() < body["exp"], "Invalid registration dates.")
    check(body.get("registry_uri") == "https://eudi-hub.gov.de"
          and re.fullmatch(r"[a-zA-Z0-9:_.-]{1,160}", body.get("intended_use_id", "")),
          "Unexpected registry or intended use.")
    return registered_profile(token)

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
    # v0.12.0 enforces the transaction lifetime server-side and omits JAR exp.
    now = time.time()
    issued = payload.get("iat")
    check(type(issued) is int and now - 600 < issued <= now + 5
          and ("exp" not in payload or (type(payload["exp"]) is int and payload["exp"] > max(now, issued))),
          "Missing or invalid request issuance or expiry.")
    check(payload.get("nonce") and payload.get("client_metadata", {}).get("jwks", {}).get("keys"),
          "Expected nonce and response encryption key.")
    credentials = payload.get("dcql_query", {}).get("credentials", [])
    check(len(credentials) == 1 and credentials[0].get("format") == "dc+sd-jwt"
          and credentials[0].get("meta", {}).get("vct_values") == ["urn:eudi:pid:de:1"],
          "Unexpected PID query.")
    registered = PROFILES[registered_profile(registration_jws)]
    verify_claim_sets(credentials[0], registered)

def verify_claim_sets(credential, registered):
    """Every alternative must request exactly the registered fields."""
    claims = credential["claims"]
    error = "PID query differs from registered fields."
    if ["nationalities"] not in registered:
        check("claim_sets" not in credential and sorted(c["path"] for c in claims) == registered, error)
        return
    # The Hub registers the array. Check both DCQL selectors, rejecting
    # duplicate IDs, unused paths and alternatives that omit any other field.
    ids = [c.get("id") for c in claims]
    check(all(isinstance(i, str) and i for i in ids) and len(ids) == len(set(ids)) == len(registered)+1, error)
    paths = {c["id"]: c["path"] for c in claims}
    options = credential.get("claim_sets")
    check(isinstance(options, list) and len(options) == 2, error)
    for option, selector in zip(options, (0, None)):
        check(isinstance(option, list) and len(option) == len(registered)
              and all(isinstance(i, str) and i in paths for i in option), error)
        # Compare as JSON so false and 0 cannot stand in for one another.
        expected = [["nationalities", selector] if p == ["nationalities"] else p for p in registered]
        check(sorted(json.dumps(paths[i]) for i in option) == sorted(map(json.dumps, expected)), error)
    check(set(options[0] + options[1]) == set(ids), error)

def matching_key(path, access):
    data = path.read_bytes()
    try:
        key = serialization.load_pem_private_key(data, password=None)
    except TypeError:
        key = serialization.load_pem_private_key(data, password=getpass("PEM passphrase: ").encode())
    check(key.public_key() == access.public_key(), "The private key does not match the RP certificate.")
    return key

def prepare(args, access, jws):
    bundled = getattr(args, "dyou", False)
    check(registered_profile(jws) not in ("bank","overview"), "Add demo registrations to the identity bundle separately.")
    check(re.fullmatch(ORIGIN, args.app), "Use an HTTPS app origin.")
    if bundled:
        check(args.hub_ca_dir and args.wallet != args.app and not args.trust and not args.issuer_leaf,
              "Use separate origins and pinned Hub CAs for the bundled d-you stack.")
        check(registered_profile(jws) == "identity", "Expected an identity registration.")
    else:
        check(args.app != args.wallet, "Use separate HTTPS origins.")
        check(args.issuer_leaf and re.fullmatch(ORIGIN + "/trust", args.trust or ""),
              "Provide a PID leaf and an HTTPS trust service ending in /trust.")
    pins = [leaf(path).fingerprint(hashes.SHA256()).hex() for path in args.issuer_leaf or []]
    check(access.fingerprint(hashes.SHA256()).hex() not in pins, "Do not use the RP leaf as a PID pin.")
    key = matching_key(args.key, access)
    password = secrets.token_hex(32)
    keystore = pkcs12.serialize_key_and_certificates(
        b"acw", key, access, None, serialization.BestAvailableEncryption(password.encode()))
    target = args.out.resolve()
    check(not target.is_relative_to(Path(__file__).resolve().parents[1]),
          "Keep the output outside the project.")
    check(re.fullmatch(r"/[A-Za-z0-9_./ -]+", str(target)), "Use a simple filesystem path.")
    settings = {
        "ACW_BASE_URL": args.app,
        "EUDI_PROFILE": registered_profile(jws),
        "EUDI_WALLET_ORIGIN": args.wallet,
        "ACW_ADMIN_PASSWORD": secrets.token_hex(32),
        "ACW_ACCESS_HASH": fingerprint(access),
        "EUDI_ISSUER_CERT_SHA256": ",".join(pins),
        "ACW_TRUST_URL": "http://trust:8080/trust" if bundled else args.trust,
        "ACW_P12_FILE": "'" + str(target / "access.p12") + "'",
        "ACW_P12_PASSWORD": password,
        "ACW_REGISTRATION_JWS": jws,
    }
    old_mask = os.umask(0o077)
    try:
        target.mkdir(mode=0o700, parents=True, exist_ok=False)
        (target / "access.p12").write_bytes(keystore)
        (target / "sandbox.env").write_text("".join(f"{key}={value}\n" for key,value in settings.items()))
    finally:
        os.umask(old_mask)
    print("Created access.p12 and sandbox.env in the requested private directory. Protect both files.")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--access", type=Path, required=True)
    parser.add_argument("--registration", type=Path, required=True)
    parser.add_argument("--wallet", help="Public HTTPS wallet origin for prepare or check-jar")
    parser.add_argument("--hub-ca-dir", type=Path, help="Directory with pinned access.pem and registration.pem")
    command = parser.add_subparsers(dest="command", required=True)
    audit = command.add_parser("check-registration", help="Verify sandbox Hub signatures without writing files")
    audit.add_argument("--expect-profile", required=True, choices=PROFILES)
    audit.add_argument("--key", type=Path, help="Also confirm the local RP private key matches")
    build = command.add_parser("prepare")
    build.add_argument("--expect-profile", choices=PROFILES, help="Reject an unintended registration")
    build.add_argument("--dyou", action="store_true", help="Use the dedicated German sandbox Compose stack")
    build.add_argument("--issuer-leaf", type=Path, action="append")
    build.add_argument("--key", type=Path, required=True, help="RP private key in PEM")
    build.add_argument("--trust", help="Operator-managed trust-validator endpoint")
    build.add_argument("--app", required=True, help="Public HTTPS app origin")
    build.add_argument("--out", type=Path, required=True, help="New directory outside the project")
    inspect = command.add_parser("check-jar")
    inspect.add_argument("request", type=Path, help="Freshly captured signed JAR from a disposable session")
    args = parser.parse_args()
    try:
        jws = registration(args.registration)
        if args.hub_ca_dir:
            access = certificate(args.access)
            profile = verify_hub(access, jws, args.hub_ca_dir)
        else:
            check(args.command != "check-registration" and objects(jws)[0].get("typ") != "rc-wrp+jwt",
                  "Provide --hub-ca-dir for EUDI Hub registrations.")
            access = leaf(args.access)
            profile = registered_profile(jws)
        if getattr(args, "expect_profile", None):
            check(profile == args.expect_profile, "Unexpected registration profile.")
        if args.command == "check-registration":
            if args.key:
                matching_key(args.key, access)
            print(f"Sandbox signatures and organisation match. EUDI_PROFILE={profile}. Check revocation separately.")
            return
        check(re.fullmatch(ORIGIN, args.wallet or ""), "Provide an HTTPS wallet origin without trailing slash.")
        if args.command == "prepare":
            prepare(args, access, jws)
        else:
            verify_jar(args.request.read_text().strip(), access, jws, args.wallet)
            print("Request signature and selected profile fields match. Wallet testing is still required.")
    except InvalidSignature:
        parser.error("Certificate or token signature verification failed.")
    except (OSError, KeyError, TypeError, AttributeError, IndexError, json.JSONDecodeError,
            x509.ExtensionNotFound, x509.DuplicateExtension):
        parser.error("Check file permissions, inputs, and syntax. Use a fresh output directory.")
    except ValueError as exc:
        # Avoid dumping token fragments, PEM contents or passphrases.
        if exc.args and re.fullmatch(r"[a-zA-Z0-9 ,._/-]{4,140}", str(exc)):
            parser.error(str(exc))
        parser.error("Check the certificate, private key, passphrase or JWS encoding.")

if __name__ == "__main__":
    main()
