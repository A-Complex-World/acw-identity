"""Ephemeral offline PKI. No network, private ACW data, or deployment settings."""
import base64
from datetime import datetime, timedelta, timezone
import json
import time
import unittest
from unittest.mock import patch
import zlib

from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, utils
from fastapi.testclient import TestClient

from trust import service

URI = "https://preprod.pid-provider.bundesdruckerei.de/status/test"


def encode(raw):
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def part(obj):
    return encode(json.dumps(obj, separators=(",",":")).encode())


def sign(key, header, claims):
    data = (part(header)+"."+part(claims)).encode()
    r,s = utils.decode_dss_signature(key.sign(data, ec.ECDSA(hashes.SHA256())))
    return data.decode()+"."+encode(r.to_bytes(32, "big")+s.to_bytes(32, "big"))


def der(item):
    return item.public_bytes(serialization.Encoding.DER)


class Authority:
    def __init__(self, kind):
        self.now = datetime.now(timezone.utc)
        self.ca_key = ec.generate_private_key(ec.SECP256R1())
        self.key = ec.generate_private_key(ec.SECP256R1())
        self.url = "https://crl.d-trust.net/crl/"+kind+".crl"
        def name(value):
            return x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, value)])
        def builder(label, key, ca):
            return (x509.CertificateBuilder().subject_name(name(label)).issuer_name(name(kind))
                    .public_key(key.public_key()).serial_number(x509.random_serial_number())
                    .not_valid_before(self.now-timedelta(hours=1)).not_valid_after(self.now+timedelta(days=1))
                    .add_extension(x509.BasicConstraints(ca, 0 if ca else None), True)
                    .add_extension(x509.KeyUsage(not ca,False,False,False,False,ca,ca,False,False), True))
        self.ca = builder(kind, self.ca_key, True).sign(self.ca_key, hashes.SHA256())
        dp = x509.DistributionPoint([x509.UniformResourceIdentifier(self.url)], None, None, None)
        self.leaf = (builder(kind+" signer", self.key, False)
                     .add_extension(x509.CRLDistributionPoints([dp]), False)
                     .sign(self.ca_key, hashes.SHA256()))
        self.chain = [base64.b64encode(der(self.leaf)).decode()]

    def crl(self, revoked=False, stale=False):
        crl = (x509.CertificateRevocationListBuilder().issuer_name(self.ca.subject)
               .last_update(self.now-timedelta(hours=2))
               .next_update(self.now+timedelta(hours=-1 if stale else 1)))
        if revoked:
            crl = crl.add_revoked_certificate(x509.RevokedCertificateBuilder()
                  .serial_number(self.leaf.serial_number).revocation_date(self.now).build())
        return der(crl.sign(self.ca_key, hashes.SHA256()))

    def token(self, typ, **claims):
        now = int(time.time())
        return sign(self.key, {"typ":typ,"alg":"ES256","x5c":self.chain},
                    {"iat":now,"exp":now+300,**claims})


class TrustTests(unittest.TestCase):
    def setUp(self):
        self.pid = Authority("PID")
        self.status = Authority("PIDStatus")
        self.files = {self.pid.url:self.pid.crl(), self.status.url:self.status.crl(),
                      URI:self.status_token()}
        self.enterContext(patch.object(service,"anchors",return_value={
            "PID":self.pid.ca, "PIDStatus":self.status.ca}))
        self.fetch = self.enterContext(patch.object(service,"download",side_effect=lambda url,*a:self.files[url]))
        self.client = TestClient(service.app)
        self.addCleanup(self.client.close)

    def status_token(self, **extra):
        data = {"status_list":{"bits":1,"lst":encode(zlib.compress(b"\x02"))}, "sub":URI, **extra}
        return self.status.token("statuslist+jwt", **data).encode()

    def issuer_token(self, index=0, uri=URI):
        return self.pid.token("dc+sd-jwt", iss="https://preprod.pid-provider.bundesdruckerei.de",
                              vct="urn:eudi:pid:de:1", status={"status_list":{"uri":uri,"idx":index}})

    def accept(self, token):
        return self.client.post("/pid",json={"issuer_jwt":token}).json()["trusted"]

    def test_trust_contract_and_valid_pid(self):
        for kind, signer in (("PID",self.pid),("PIDStatus",self.status)):
            r = self.client.post("/trust",json={"verificationContext":kind,"chain":signer.chain}).json()
            self.assertTrue(r["trusted"])
            self.assertEqual(service.b64(r["trustAnchor"]), der(signer.ca))
        self.assertTrue(self.accept(self.issuer_token()))

    def test_wrong_role_unrelated_and_appended_anchor(self):
        for kind,chain in (("PID",self.status.chain), ("EAA",self.pid.chain),
                           ("PID",self.pid.chain*2), ("PID",Authority("PID").chain)):
            r = self.client.post("/trust",json={"verificationContext":kind,"chain":chain})
            self.assertEqual(r.json(), {"trusted":False})
        self.fetch.assert_not_called()

    def test_missing_and_revoked_entries(self):
        for index in (1, -1, True, 8):
            self.assertFalse(self.accept(self.issuer_token(index)))

    def test_revoked_signers_and_expired_crl(self):
        for signer in (self.pid,self.status):
            for bad in (signer.crl(revoked=True), signer.crl(stale=True)):
                with patch.dict(self.files, {signer.url:bad}):
                    self.assertFalse(self.accept(self.issuer_token()))

    def test_status_signature_subject_and_freshness(self):
        for bad in (self.status_token(sub=URI+"2"), self.status_token(exp=1),
                    self.status_token(ttl=1,iat=int(time.time())-10),
                    self.status_token().rsplit(b".",1)[0]+b"."+encode(bytes(64)).encode()):
            self.files[URI] = bad
            self.assertFalse(self.accept(self.issuer_token()))

    def test_unavailable_or_non_sandbox_status(self):
        self.assertFalse(self.accept(self.issuer_token(uri="https://example.org/other")))
        self.assertEqual(self.fetch.call_count,1)  # issuer CRL only
        del self.files[URI]
        self.assertFalse(self.accept(self.issuer_token()))

    def test_tampered_issuer(self):
        token = self.issuer_token().rsplit(".",1)[0] + "." + encode(bytes(64))
        with self.assertRaises(service.CheckError) as caught:
            service.verify_pid(token)
        self.assertIsInstance(caught.exception.__cause__, InvalidSignature)
        self.assertFalse(self.accept(token))

    def test_only_fixed_step_names_on_private_pid_rejection(self):
        for token,step in [(self.issuer_token(1),"status_not_valid"),
                           (self.issuer_token(8),"status_index"),
                           (self.issuer_token(uri="https://private.example/secret"),"status_origin"),
                           ("bad.jwt.signature","issuer_format")]:
            response = self.client.post("/pid",json={"issuer_jwt":token})
            self.assertEqual(response.json(), {"trusted":False,"step":step})
        del self.files[URI]
        response = self.client.post("/pid",json={"issuer_jwt":self.issuer_token()})
        self.assertEqual(response.json(), {"trusted":False,"step":"status_download"})

    def test_no_unsigned_or_changed_list(self):
        self.files[service.LIST_URL] = b"invalid"
        with self.assertRaises(ValueError):
            service.load_anchors()

    def test_expired_snapshot_no_stale_fallback(self):
        with patch.object(service, "_snapshot", ({"PID":self.pid.ca}, time.time()-2)):
            with self.assertRaises(KeyError):
                self.original_anchors()

    original_anchors = staticmethod(service.anchors)
