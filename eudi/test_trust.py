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

    def token(self, typ, *, include_iat=True, **claims):
        now = int(time.time())
        times = {"iat":now} if include_iat else {}
        return sign(self.key, {"typ":typ,"alg":"ES256","x5c":self.chain},
                    {**times,"exp":now+300,**claims})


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

    def issuer_token(self, index=0, uri=URI, **extra):
        return self.pid.token("dc+sd-jwt", iss="https://preprod.pid-provider.bundesdruckerei.de",
                              vct="urn:eudi:pid:de:1", status={"status_list":{"uri":uri,"idx":index}}, **extra)

    def accept(self, token):
        return self.client.post("/pid",json={"issuer_jwt":token}).json()["trusted"]

    def test_trust_contract_and_valid_pid(self):
        for kind, signer in (("PID",self.pid),("PIDStatus",self.status)):
            r = self.client.post("/trust",json={"verificationContext":kind,"chain":signer.chain}).json()
            self.assertTrue(r["trusted"])
            self.assertEqual(service.b64(r["trustAnchor"]), der(signer.ca))
        self.assertTrue(self.accept(self.issuer_token()))

    def test_pid_validity_start_without_issued_at(self):
        now = int(time.time())
        with patch.object(service.time, "time", return_value=now):
            # A day boundary can be earlier than the current signer's start.
            for start in (now - 86400, now):
                self.assertTrue(self.accept(self.issuer_token(include_iat=False, nbf=start)))
            self.assertFalse(self.accept(self.issuer_token(include_iat=False, nbf=now, index=1)))
            self.assertTrue(self.accept(self.issuer_token(nbf=now, iat=now)))

    def test_invalid_pid_dates_fail_with_private_step_only(self):
        now = int(time.time())
        with patch.object(service.time, "time", return_value=now):
            for dates,step in [
                ({"include_iat":False}, "issuer_time_format"),
                ({"include_iat":False,"nbf":now+1}, "issuer_not_yet_valid"),
                ({"include_iat":False,"nbf":now-1,"exp":now}, "issuer_expired"),
                ({"nbf":now+1,"iat":now}, "issuer_not_yet_valid"),
                ({"nbf":now,"iat":now+1}, "issuer_issued_at"),
                ({"nbf":now,"iat":now-86400}, "issuer_issued_at"),
                ({"nbf":now,"iat":None}, "issuer_time_format"),
                ({"nbf":now,"iat":False}, "issuer_time_format"),
                ({"nbf":False}, "issuer_time_format"),
                ({"nbf":str(now)}, "issuer_time_format"),
                ({"exp":None}, "issuer_time_format"),
                ({"exp":str(now+10)}, "issuer_time_format"),
            ]:
                with self.subTest(dates=dates):
                    response = self.client.post("/pid",json={"issuer_jwt":self.issuer_token(**dates)})
                    self.assertEqual(response.json(), {"trusted":False,"step":step})
        self.assertTrue(all(call.args[0] == self.pid.url for call in self.fetch.call_args_list))

    def test_status_list_requires_issued_at_even_with_valid_nbf(self):
        now = int(time.time())
        self.files[URI] = self.status_token(include_iat=False, nbf=now-60)
        response = self.client.post("/pid",json={"issuer_jwt":self.issuer_token(include_iat=False, nbf=now-60)})
        self.assertEqual(response.json(), {"trusted":False,"step":"status_time_format"})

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

    def test_status_signature_subject_and_absolute_expiry(self):
        for bad in (self.status_token(sub=URI+"2"), self.status_token(exp=1),
                    self.status_token(ttl=3600,iat=int(time.time())-10,exp=int(time.time())-1),
                    self.status_token().rsplit(b".",1)[0]+b"."+encode(bytes(64)).encode()):
            self.files[URI] = bad
            self.assertFalse(self.accept(self.issuer_token()))

    def test_fresh_retrieval_of_older_signed_list_and_subsequent_revocation(self):
        # A newly fetched list can have been signed more than one TTL ago.
        dates = {"iat":int(time.time())-300, "ttl":60}
        self.files[URI] = self.status_token(**dates)
        pid = self.issuer_token(include_iat=False, nbf=int(time.time())-600)
        self.assertTrue(self.accept(pid))
        self.files[URI] = self.status_token(**dates, status_list={
            "bits":1, "lst":encode(zlib.compress(b"\x03"))})
        self.assertFalse(self.accept(pid))
        self.assertEqual(sum(call.args[0] == URI for call in self.fetch.call_args_list), 2)
        del self.files[URI]
        self.assertFalse(self.accept(pid))

    def test_status_ttl_counts_from_fetch_and_excludes_deadline(self):
        status = {"sub":URI,"ttl":1.5,"status_list":{"bits":1,"lst":encode(zlib.compress(b"\x00"))}}
        with patch.object(service.time, "monotonic", return_value=101.5):
            service.check_status(status, URI, 0, fetched_at=100.1)
            for fetched_at in (100, 99, 102):
                with self.assertRaises(service.CheckError) as caught:
                    service.check_status(status, URI, 0, fetched_at=fetched_at)
                self.assertEqual(caught.exception.step, "status_freshness")

    def test_malformed_status_ttl_rejected(self):
        for ttl in (True, False, None, "60", 0, -1, float("inf"), float("nan")):
            with self.subTest(ttl=ttl):
                self.files[URI] = self.status_token(ttl=ttl)
                response = self.client.post("/pid",json={"issuer_jwt":self.issuer_token()})
                self.assertEqual(response.json(), {"trusted":False,"step":"status_freshness"})

    def test_status_download_requests_revalidation(self):
        with patch.object(service.httpx, "stream") as stream:
            reply = stream.return_value.__enter__.return_value
            reply.status_code = 200
            reply.headers = {}
            reply.iter_raw.return_value = [b"test"]
            self.assertEqual(self.original_download(URI, "application/statuslist+jwt"), b"test")
            options = stream.call_args.kwargs
            self.assertEqual(options["headers"]["Cache-Control"], "no-cache, no-store")
            self.assertFalse(options["follow_redirects"])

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
    original_download = staticmethod(service.download)
