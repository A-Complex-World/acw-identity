"""Run from eudi/ with python3 -m unittest -v test_prepare.py."""
import base64
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, utils
from cryptography.hazmat.primitives.serialization import pkcs12

import prepare

def signed(key, header, body):
    def b64(data):
        return base64.urlsafe_b64encode(data).rstrip(b"=")
    data = b".".join(b64(json.dumps(obj).encode()) for obj in [header, body])
    digest = hashes.SHA384() if header.get("alg") == "ES384" else hashes.SHA256()
    r, s = utils.decode_dss_signature(key.sign(data, ec.ECDSA(digest)))
    size = digest.digest_size
    return (data + b"." + b64(r.to_bytes(size) + s.to_bytes(size))).decode()

class HubChecks(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)
        self.now = datetime.now(timezone.utc)
        pins = {}
        self.access, self.key = self.pair("access", "Example GmbH", pins)
        signer, self.signing_key = self.pair("registration",
            "Common Codes EUDI Hub Sandbox Registration Certificates EE 02", pins)
        self.enterContext(patch.dict(prepare.HUB_PINS, pins))
        self.header = {"alg":"ES384", "typ":"rc-wrp+jwt",
                       "x5c":[base64.b64encode(signer.public_bytes(serialization.Encoding.DER)).decode()]}
        self.body = {
            "sub":"Test-123", "iat":int(time.time()), "exp":int(time.time()) + 600,
            "registry_uri":"https://eudi-hub.gov.de", "intended_use_id":"test-kyc",
            "credentials":[{"format":"dc+sd-jwt", "meta":{"vct_values":["urn:eudi:pid:de:1"]},
                            "claim":[{"path":[k]} for k in ("given_name", "family_name", "birthdate")]}],
        }

    def pair(self, role, common, pins):
        def builder(name, key):
            return (x509.CertificateBuilder().subject_name(name).public_key(key.public_key())
                    .serial_number(x509.random_serial_number()).not_valid_before(self.now-timedelta(days=1))
                    .not_valid_after(self.now+timedelta(days=1)))
        ca_key = ec.generate_private_key(ec.SECP384R1())
        issuer = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, role + " CA")])
        ca = (builder(issuer, ca_key).issuer_name(issuer)
              .add_extension(x509.BasicConstraints(ca=True, path_length=0), True)
              .sign(ca_key, hashes.SHA384()))
        pins[role] = ca.fingerprint(hashes.SHA256()).hex()
        (self.path/(role+".pem")).write_bytes(ca.public_bytes(serialization.Encoding.PEM))
        key = ec.generate_private_key(ec.SECP256R1() if role == "access" else ec.SECP384R1())
        subject = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, common),
                             x509.NameAttribute(prepare.ORG_ID, "Test-123")])
        usage = x509.KeyUsage(False, True, False, False, False, False, False, False, False)
        leaf = builder(subject, key).issuer_name(issuer).add_extension(usage, True)
        if role == "access":
            policy = x509.CertificatePolicies([x509.PolicyInformation(prepare.LEGAL_RP, None)])
            leaf = leaf.add_extension(policy, False)
        return leaf.sign(ca_key, hashes.SHA384()), key

    def verify(self):
        token = signed(self.signing_key, self.header, self.body)
        return prepare.verify_hub(self.access, token, self.path)

    def test_sandbox_seal_is_only_for_access(self):
        self.assertEqual(self.verify(), "identity")
        path = self.path / "access.der"
        path.write_bytes(self.access.public_bytes(serialization.Encoding.DER))
        with self.assertRaisesRegex(ValueError, "digital signatures"):
            prepare.leaf(path)

    def test_separate_bank_scope_is_exact(self):
        claims = self.body["credentials"][0]["claim"]
        claims.extend({"path":p} for p in (["address","street_address"],["address","postal_code"],
            ["address","locality"],["address","country"],["nationalities"],["place_of_birth","locality"]))
        self.assertEqual(self.verify(),"bank")
        claims.append({"path":["email"]})
        with self.assertRaisesRegex(ValueError,"Unsupported"):
            self.verify()

    def test_overview_scope_includes_seven_explicit_age_thresholds(self):
        claims = [{"path":path} for path in reversed(prepare.PROFILES["overview"])]
        self.body["credentials"][0]["claim"] = claims
        self.assertEqual(self.verify(),"overview")
        self.assertEqual(len(claims),23)
        claims.remove({"path":["age_equal_or_over","13"]})
        with self.assertRaisesRegex(ValueError,"Unsupported"):
            self.verify()

    def test_wrong_organisation(self):
        self.body["sub"] = "Another-RP"
        with self.assertRaisesRegex(ValueError, "organisation"):
            self.verify()

    def test_untrusted_registration_ca(self):
        (self.path/"registration.pem").write_bytes((self.path/"access.pem").read_bytes())
        with self.assertRaisesRegex(ValueError, "issuing CA"):
            self.verify()

    def test_wrong_signature(self):
        self.signing_key = ec.generate_private_key(ec.SECP384R1())
        with self.assertRaises(InvalidSignature):
            self.verify()

    def test_extra_claim(self):
        self.body["credentials"][0]["claim"].append({"path":["address"]})
        with self.assertRaisesRegex(ValueError, "Unsupported registered"):
            self.verify()

    def test_expired_registration(self):
        self.body["exp"] = int(time.time()) - 1
        with self.assertRaisesRegex(ValueError, "dates"):
            self.verify()

def issue(common, issuer_key):
    key = ec.generate_private_key(ec.SECP256R1())
    name = lambda cn: x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, cn)])
    now = datetime.now(timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name(common)).issuer_name(name("Test CA"))
             .public_key(key.public_key()).serial_number(x509.random_serial_number())
             .not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=1))
             .sign(issuer_key, hashes.SHA256()))
    return cert, key

class OfflineChecks(unittest.TestCase):
    def setUp(self):
        ca = ec.generate_private_key(ec.SECP256R1())
        self.access, self.key = issue("RP leaf", ca)
        self.pid, self.pid_key = issue("PID signing leaf", ca)
        self.reg = signed(ca, {"alg":"ES256"}, {
            "exp":int(time.time())+600,
            "credentials":[{"format":"dc+sd-jwt", "meta":{"vct_values":["urn:eudi:pid:de:1"]},
                            "claim":[{"path":["age_equal_or_over","18"]}]}]})
        self.wallet = "https://wallet.example.org"
        self.header = {"alg":"ES256", "x5c":[base64.b64encode(
            self.access.public_bytes(serialization.Encoding.DER)).decode()]}
        self.payload = {
            "iat":int(time.time()),"exp":int(time.time())+300,
            "client_id":"x509_hash:" + prepare.fingerprint(self.access),
            "response_mode":"direct_post.jwt", "response_type":"vp_token",
            "nonce":"unused-in-tests", "response_uri":self.wallet + "/wallet/direct_post",
            "client_metadata":{"jwks":{"keys":[{}]}},
            "verifier_info":[{"format":"registration_cert", "data":self.reg}],
            "dcql_query":{"credentials":[{"format":"dc+sd-jwt",
                "meta":{"vct_values":["urn:eudi:pid:de:1"]},
                "claims":[{"path":["age_equal_or_over","18"]}]}]},
        }

    def test_setup(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            (path/"pid").write_bytes(self.pid.public_bytes(serialization.Encoding.DER))
            (path/"reg").write_text(json.dumps({"jwt":self.reg}))
            (path/"key").write_bytes(self.key.private_bytes(serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
            args = SimpleNamespace(out=path/"result", issuer_leaf=[path/"pid"], key=path/"key",
                app="https://app.example.org", wallet=self.wallet, trust="https://trust.example.org/trust")
            prepare.prepare(args, self.access, prepare.registration(path/"reg"))
            envfile = args.out / "sandbox.env"
            self.assertEqual(envfile.stat().st_mode & 0o777, 0o600)
            settings = dict(line.split("=", 1) for line in envfile.read_text().splitlines())
            self.assertEqual(settings["EUDI_ISSUER_CERT_SHA256"],self.pid.fingerprint(hashes.SHA256()).hex())
            self.assertEqual(settings["EUDI_PROFILE"], "age_over_18")
            store = pkcs12.load_pkcs12((args.out/"access.p12").read_bytes(),
                                      settings["ACW_P12_PASSWORD"].encode())
            self.assertEqual(store.cert.certificate, self.access)
            self.assertEqual(store.cert.friendly_name, b"acw")
            self.assertEqual(store.key.public_key(), self.access.public_key())
            self.assertFalse(store.additional_certs)
            with self.assertRaises(FileExistsError):
                prepare.prepare(args, self.access, self.reg)
            with self.assertRaisesRegex(ValueError, "RP leaf"):
                prepare.prepare(args, self.pid, self.reg)

    def test_wrong_registered_fields(self):
        self.payload["dcql_query"]["credentials"][0]["claims"] = [
            {"path":["given_name"]}, {"path":["family_name"]}]
        with self.assertRaisesRegex(ValueError, "registered fields"):
            prepare.verify_jar(signed(self.key, self.header, self.payload),
                               self.access, self.reg, self.wallet)

    def test_signed_query_selects_nationality_entries_within_registered_scope(self):
        credential = self.payload["dcql_query"]["credentials"][0]
        for profile in ("bank", "overview"):
            registered = prepare.PROFILES[profile]
            reg = signed(self.key, {"alg":"ES256"}, {"credentials":[{
                "format":credential["format"], "meta":credential["meta"],
                "claim":[{"path":p} for p in registered]}]})
            self.payload["verifier_info"][0]["data"] = reg
            others = [{"path":p, "id":str(i)} for i,p in enumerate(registered) if p != ["nationalities"]]
            ids = [c["id"] for c in others]
            choices = [ids+["one"], ids+["all"]]
            def verify(path, sets=choices):
                credential["claims"] = [{"id":"one","path":path}, *others,
                                        {"id":"all","path":["nationalities",None]}]
                credential["claim_sets"] = sets
                prepare.verify_jar(signed(self.key, self.header, self.payload),
                                   self.access, reg, self.wallet)
            verify(["nationalities",0])
            for path in (["nationalities"], ["nationalities","0"], ["nationalities",False],
                         ["nationalities",None], ["nationalities",1],
                         ["address",None], ["address","country"]):
                with self.subTest(profile=profile, path=path), self.assertRaisesRegex(ValueError, "registered fields"):
                    verify(path)
            for options in (None, choices[:1], choices[::-1], [choices[0], ids],
                            [choices[0],ids+["extra"]], [choices[0],ids+["one"]]):
                with self.subTest(profile=profile, options=options), self.assertRaisesRegex(ValueError, "registered fields"):
                    verify(["nationalities",0], options)

    def test_signed_request(self):
        def verify(key):
            prepare.verify_jar(signed(key, self.header, self.payload), self.access, self.reg, self.wallet)
        verify(self.key)
        with self.assertRaises(InvalidSignature):
            verify(self.pid_key)
        self.payload["response_uri"] = "https://wrong.example.org/wallet/direct_post"
        with self.assertRaisesRegex(ValueError,"response URI"):
            verify(self.key)

    def test_pinned_verifier_omits_exp_but_request_must_be_fresh(self):
        del self.payload["exp"]
        def verify():
            prepare.verify_jar(signed(self.key, self.header, self.payload), self.access, self.reg, self.wallet)
        verify()
        self.payload["iat"] -= 601
        with self.assertRaisesRegex(ValueError,"expiry"):
            verify()
        self.payload.update(iat=int(time.time()), exp=int(time.time())-1)
        with self.assertRaisesRegex(ValueError,"expiry"):
            verify()

    def test_rejects_extra_leaf(self):
        self.header["x5c"] *= 2
        with self.assertRaisesRegex(ValueError, "x5c"):
            prepare.verify_jar(signed(self.key, self.header, self.payload), self.access, self.reg, self.wallet)

if __name__ == "__main__":
    unittest.main()
