"""Run from eudi/ with python3 -m unittest -v test_prepare.py."""
import base64
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import tempfile
import time
from types import SimpleNamespace
import unittest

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
    r, s = utils.decode_dss_signature(key.sign(data, ec.ECDSA(hashes.SHA256())))
    return (data + b"." + b64(r.to_bytes(32) + s.to_bytes(32))).decode()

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
        self.reg = signed(ca, {"alg":"ES256"}, {"exp":int(time.time())+600})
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

    def test_signed_request(self):
        def verify(key):
            prepare.verify_jar(signed(key, self.header, self.payload), self.access, self.reg, self.wallet)
        verify(self.key)
        with self.assertRaises(InvalidSignature):
            verify(self.pid_key)
        self.payload["response_uri"] = "https://wrong.example.org/wallet/direct_post"
        with self.assertRaisesRegex(ValueError,"response URI"):
            verify(self.key)

    def test_rejects_extra_leaf(self):
        self.header["x5c"] *= 2
        with self.assertRaisesRegex(ValueError, "x5c"):
            prepare.verify_jar(signed(self.key, self.header, self.payload), self.access, self.reg, self.wallet)

if __name__ == "__main__":
    unittest.main()
