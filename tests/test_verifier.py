"""Contract tests against an isolated verifier stub, not EUDI conformance tests."""
import base64
import hashlib
import json
import os
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from verifier import BANK_CLAIMS, OVERVIEW_CLAIMS, Outcome, Verifier, VerifierError, _filter, _issuer_failure

CID = "x509_hash:" + "C" * 43
TX = "transaction" + "A" * 32
NONCE = "S" * 43
WALLET = "https://rp.example.org"
URI = WALLET + "/wallet/request.jwt/" + "B" * 32
INIT = {"transaction_id": TX, "client_id": CID, "request_uri": URI,
        "request_uri_method": "post"}
PID = {"vct": "urn:eudi:pid:de:1", "iss": "https://issuer.example.org",
       "exp": int(time.time()) + 3600, "family_name": "Müller", "given_name": "Ada",
       "birthdate": "1994-11-28", "age_equal_or_over": {"18": True}, "other": "Discard me"}
LEAF = b"stub-leaf"
CLAIMS = ["given_name", "family_name", "birth_date"]


def _token(cert=LEAF):
    header = {"alg": "ES256", "x5c": [base64.b64encode(cert).decode()]}
    encoded = base64.urlsafe_b64encode(json.dumps(header).encode()).decode().rstrip("=")
    return encoded + ".issuer.signature~disclosure~kb.present.signature"


def _vp(cert=LEAF):
    return {"vp_token": {"pid": [_token(cert)]}}


class _Stub(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        self.server.calls.append((self.command, self.path, self.headers, body))
        status, reply = self.server.replies.pop(0)
        data = reply if isinstance(reply, bytes) else json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        if status == 302:
            self.send_header("Location", "/never-follow")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_POST = do_GET


class VerifierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stub = ThreadingHTTPServer(("127.0.0.1", 0), _Stub)
        cls.thread = threading.Thread(target=cls.stub.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.stub.shutdown()
        cls.stub.server_close()
        cls.thread.join()

    def setUp(self):
        self.stub.calls = []
        self.stub.replies = []
        self.env = {
            "ACW_BASE_URL": "https://acw.example.org",
            "EUDI_VERIFIER_URL": "http://127.0.0.1:" + str(self.stub.server_port),
            "EUDI_WALLET_ORIGIN": WALLET, "EUDI_CLIENT_ID": CID,
            "EUDI_INTENDED_USE_ID": "id-1", "EUDI_AGE_INTENDED_USE_ID": "age-2",
            "EUDI_ISSUER_CERT_SHA256": hashlib.sha256(LEAF).hexdigest(),
            "EUDI_VERIFIER_TOKEN": "test-key",
        }
        with patch.dict(os.environ, self.env, clear=True):
            self.verifier = Verifier.from_env()

    def test_minimal_request_and_link(self):
        self.stub.replies = [(200, INIT), (200, INIT)]
        first = self.verifier.start(CLAIMS)
        second = self.verifier.start(["age_over_18"])
        self.assertNotEqual(first.nonce, second.nonce)
        self.assertEqual(TX, first.transaction_id)
        self.assertTrue(first.wallet_url.startswith("openid4vp://?"))
        self.assertEqual(parse_qs(urlsplit(first.wallet_url).query),
                         {"client_id": [CID], "request_uri": [URI], "request_uri_method": ["post"]})
        self.assertNotIn(TX, first.wallet_url)
        self.assertNotIn(first.nonce, first.wallet_url)
        method, url, headers, body = self.stub.calls[0]
        self.assertEqual((method, url), ("POST", "/ui/presentations"))
        self.assertEqual(headers["Authorization"], "Bearer test-key")
        data = json.loads(body)
        self.assertEqual(data["nonce"], first.nonce)
        self.assertEqual(data["profile"], "haip")
        self.assertEqual(data["intended_use_id"], "id-1")
        self.assertEqual(data["response_mode"], "direct_post.jwt")
        self.assertEqual(data["dcql_query"]["credentials"], [{
            "id": "pid", "format": "dc+sd-jwt",
            "meta": {"vct_values": ["urn:eudi:pid:de:1"]},
            "require_cryptographic_holder_binding": True,
            "claims": [{"path": ["given_name"]}, {"path": ["family_name"]}, {"path": ["birthdate"]}],
        }])
        data = json.loads(self.stub.calls[1][3])
        self.assertEqual(data["intended_use_id"], "age-2")
        self.assertEqual(data["dcql_query"]["credentials"][0]["claims"],
                         [{"path": ["age_equal_or_over", "18"]}])

    def test_dyou_requires_dedicated_stack(self):
        env = dict(self.env, EUDI_TRUST_MODE="dyou", EUDI_PROFILE="identity",
                   EUDI_ISSUER_CERT_SHA256="", EUDI_VERIFIER_URL="http://verifier:8080")
        Verifier(env)
        for update in ({"EUDI_PROFILE":"pid_name"}, {"EUDI_TRUST_MODE":"leaf"},
                       {"EUDI_TRUST_MODE":"unknown"}, {"EUDI_PID_VCT":"wrong"},
                       {"EUDI_ISSUER_CERT_SHA256":"a"*64}, {"EUDI_VERIFIER_URL":"http://other:8080"}):
            with self.assertRaises(VerifierError):
                Verifier({**env, **update})

    def test_bank_fields_only_with_separate_intended_use(self):
        configured = dict(self.env,EUDI_TRUST_MODE="dyou",EUDI_PROFILE="identity",
                          EUDI_ISSUER_CERT_SHA256="",EUDI_VERIFIER_URL="http://verifier:8080")
        with self.assertRaises(VerifierError):
            Verifier(configured).start(BANK_CLAIMS)
        bank = Verifier(dict(configured,EUDI_BANK_INTENDED_USE_ID="acw_bank"))
        with patch.object(bank,"_request",return_value=(200,INIT)) as request:
            with self.assertRaises(VerifierError):
                bank.start(BANK_CLAIMS[:-1])
            bank.start(BANK_CLAIMS)
            body = request.call_args.kwargs["body"]
            self.assertEqual(body["intended_use_id"],"acw_bank")
            self.assert_nationality_options(body, BANK_CLAIMS)
            bank.start(CLAIMS)
            self.assertEqual(request.call_args.kwargs["body"]["intended_use_id"],"id-1")

    def assert_nationality_options(self, body, claims):
        credential = body["dcql_query"]["credentials"][0]
        fields = {c["id"]:c["path"] for c in credential["claims"]}
        self.assertEqual(len(fields),len(claims)+1)
        self.assertEqual(len(credential["claim_sets"]),2)
        for option, selector in zip(credential["claim_sets"],(0,None)):
            self.assertEqual(len(option),len(claims))
            self.assertEqual(set(option[:-1]),set(claims)-{"nationalities"})
            self.assertEqual(fields[option[-1]],["nationalities",selector])
            self.assertIs(type(fields[option[-1]][1]),type(selector))
            self.assertNotIn(["nationalities"],fields.values())
        self.assertEqual(fields["street_address"],["address","street_address"])
        self.assertEqual(fields["birth_place"],["place_of_birth","locality"])
        return list(fields.values())

    def test_nested_bank_claims_fail_closed_and_preserve_postcode(self):
        address = dict(country="DE",street_address="Musterstraße 7",postal_code="01067",locality="Dresden")
        payload = dict(PID,address=address,nationalities=["DE","FR"],place_of_birth={"locality":"Köln"})
        outcome = _filter(payload,BANK_CLAIMS,PID["vct"])
        self.assertEqual(outcome.status,"verified")
        self.assertEqual(set(outcome.claims),set(BANK_CLAIMS))
        self.assertEqual(outcome.claims["postal_code"],"01067")
        self.assertEqual(outcome.claims["nationalities"],["DE","FR"])
        self.assertEqual(outcome.claims["birth_place"],"Köln")
        self.assertEqual(set(_filter(payload,CLAIMS,PID["vct"]).claims), set(CLAIMS))
        for invalid in (dict(address={}),dict(address=dict(address,country="Germany")),
                        dict(address=dict(address,postal_code=1067)),dict(place_of_birth={"locality":""}),
                        dict(nationalities=[],place_of_birth={}),dict(nationalities="DE"),dict(nationalities=["DE",None])):
            result = _filter({**payload,**invalid},BANK_CLAIMS,PID["vct"])
            self.assertEqual(result.status,"failed")
            self.assertFalse(result.claims)
        partial = _filter(dict(payload,nationalities=[]),BANK_CLAIMS,PID["vct"])
        self.assertEqual(partial.status,"partial")
        self.assertEqual(partial.claims,dict(outcome.claims,nationalities=[]))

    def test_exact_overview_request_and_issuer_types(self):
        configured = dict(self.env,EUDI_TRUST_MODE="dyou",EUDI_PROFILE="identity",
                          EUDI_ISSUER_CERT_SHA256="",EUDI_VERIFIER_URL="http://verifier:8080",
                          EUDI_BANK_INTENDED_USE_ID="acw_bank")
        with self.assertRaises(VerifierError):
            Verifier(configured).start(OVERVIEW_CLAIMS)
        verifier = Verifier(dict(configured,EUDI_OVERVIEW_INTENDED_USE_ID="acw_overview"))
        with patch.object(verifier,"_request",return_value=(200,INIT)) as request:
            for wrong in (OVERVIEW_CLAIMS[:-1], ["title"], ["age_over_13"], [*BANK_CLAIMS,"title"]):
                with self.assertRaises(VerifierError):
                    verifier.start(wrong)
            verifier.start(OVERVIEW_CLAIMS)
            body = request.call_args.kwargs["body"]
            self.assertEqual(body["intended_use_id"],"acw_overview")
            paths = self.assert_nationality_options(body, OVERVIEW_CLAIMS)
            self.assertIn(["age_equal_or_over","13"],paths)
            self.assertIn(["raw_eid_birth_date"],paths)
            self.assertIn(["address","region"],paths)
            verifier.start(BANK_CLAIMS)
            self.assertEqual(request.call_args.kwargs["body"]["intended_use_id"],"acw_bank")

    def test_overview_allows_negative_age_results_only_for_display(self):
        payload = dict(PID,birth_name="",title="",raw_eid_birth_date="1994-00-00",issuing_authority="DE",
                       issuing_country="DE",source_document_type="ID",nationalities=["DE"],
                       address=dict(street_address="Straße 1",postal_code="01067",locality="Dresden",
                                    region="",country="DE"),place_of_birth={"locality":"Bonn"},
                       age_equal_or_over={str(age):age<18 for age in (12,13,14,16,18,21,65)})
        def verify(**update):
            return _filter({**payload,**update},OVERVIEW_CLAIMS,PID["vct"])
        outcome = verify()
        self.assertEqual(outcome.status,"verified")
        self.assertEqual(len(outcome.claims),23)
        self.assertIs(outcome.claims["age_over_18"],False)
        self.assertEqual(outcome.claims["region"],"")
        self.assertEqual(outcome.claims["nationalities"],["DE"])
        partial = verify(nationalities=[])
        self.assertEqual(partial.status,"partial")
        self.assertEqual(partial.step,"nationalities_empty")
        self.assertEqual(partial.claims,dict(outcome.claims,nationalities=[]))
        for value in (None, ["DE", {"...":"undisclosed"}], "DE", ["de"], ["DEU"]):
            with self.subTest(nationalities=value):
                result = verify(nationalities=value)
                self.assertEqual(result.status,"failed")
                self.assertEqual(result.step,"nationalities")
                self.assertFalse(result.claims)
        self.assertEqual(_filter(payload,["age_over_18"],PID["vct"]).status,"failed")
        for invalid in (dict(title=None),dict(age_equal_or_over={**payload["age_equal_or_over"],"18":0}),
                        dict(birth_name=["bad"]),dict(raw_eid_birth_date="unknown"),
                        dict(raw_eid_birth_date="1994-02-31")):
            self.assertEqual(verify(**invalid).status,"failed")
        del payload["age_equal_or_over"]["13"]
        self.assertEqual(verify().status,"failed")
        self.assertEqual(verify(nationalities=[]),Outcome("failed"))
        self.assertFalse(verify(nationalities=[]).claims)

    def test_dyou_openid4vp_preserves_browser_binding(self):
        verifier = Verifier(dict(self.env, EUDI_TRUST_MODE="dyou", EUDI_PROFILE="identity",
                                 EUDI_ISSUER_CERT_SHA256="", EUDI_VERIFIER_URL="http://verifier:8080"))
        template = "https://acw.example.org/return#vrf_1234567890123456.hash123.{RESPONSE_CODE}"
        with patch.object(verifier, "_request", return_value=(200, INIT)) as request:
            tx = verifier.start(CLAIMS, redirect_uri_template=template)
        self.assertTrue(tx.wallet_url.startswith("openid4vp://?"))
        self.assertEqual(parse_qs(urlsplit(tx.wallet_url).query),
                         {"client_id": [CID], "request_uri": [URI], "request_uri_method": ["post"]})
        self.assertNotIn("vrf_", tx.wallet_url)
        body = request.call_args.kwargs["body"]
        self.assertEqual(body["wallet_response_redirect_uri_template"], template)
        self.assertEqual(body["response_mode"], "direct_post.jwt")

    def test_dyou_status_check_is_mandatory_and_excludes_disclosures(self):
        header = {"alg":"ES256", "typ":"dc+sd-jwt", "x5c":[base64.b64encode(LEAF).decode()]}
        issuer = base64.urlsafe_b64encode(json.dumps(header).encode()).decode().rstrip("=")+".claims.signature"
        token = issuer + "~private-disclosure~kb.present.signature"
        with patch("verifier.http.client.HTTPConnection") as factory:
            conn = factory.return_value
            reply = conn.getresponse.return_value.__enter__.return_value
            reply.status = 200
            reply.headers.get_content_type.return_value = "application/json"
            for trusted in (True, False, "true", 1, None):
                reply.read.return_value = json.dumps({"trusted":trusted}).encode()
                self.assertEqual(_issuer_failure(token, set(), dyou=True) is None, trusted is True)
                self.assertEqual(json.loads(conn.request.call_args.args[2]), {"issuer_jwt":issuer})
            known = ("status_download", "issuer_expired", "issuer_time_format", "issuer_not_yet_valid",
                     "issuer_issued_at", "status_time_format", "status_expired", "status_not_yet_valid",
                     "status_issued_at")
            for step in (*known, "https://private.example", ["issuer_signature"], None):
                reply.read.return_value = json.dumps({"trusted":False,"step":step}).encode()
                self.assertEqual(_issuer_failure(token, set(), dyou=True),
                                 step if step in known else "trust_rejected")
            reply.read.return_value = b'{"trusted":true,"step":"status_signature"}'
            self.assertEqual(_issuer_failure(token, set(), dyou=True), "status_signature")
            reply.read.return_value = b'{"trusted":true}' + b' ' * 1024
            self.assertEqual(_issuer_failure(token, set(), dyou=True), "trust_service")
            # Unpadded x5c must still be checked using the unmodified issuer signature.
            header["x5c"] = [base64.b64encode(b"leaf").decode().rstrip("=")]
            issuer = base64.urlsafe_b64encode(json.dumps(header).encode()).decode().rstrip("=")+".claims.signature"
            token = issuer + "~private-disclosure~kb.present.signature"
            reply.read.return_value = b'{"trusted":false,"step":"status_not_valid"}'
            self.assertEqual(_issuer_failure(token, set(), dyou=True), "status_not_valid")
            self.assertEqual(json.loads(conn.request.call_args.args[2]), {"issuer_jwt":issuer})
            reply.read.return_value = b'{"trusted":true}'
            self.assertIsNone(_issuer_failure(token, set(), dyou=True))
            conn.request.side_effect = TimeoutError()
            self.assertEqual(_issuer_failure(token, set(), dyou=True), "trust_service")

    def test_revalidate_and_minimize(self):
        self.stub.replies = [(200, _vp()), (200, PID)]
        result = self.verifier.poll(TX, NONCE, CLAIMS)
        self.assertEqual(result, Outcome("verified", {
            "given_name": "Ada", "family_name": "Müller", "birth_date": "1994-11-28",
        }))
        self.assertNotIn("Müller", repr(result))
        self.assertEqual(self.stub.calls[0][0:2], ("GET", "/ui/presentations/" + TX))
        method, url, headers, body = self.stub.calls[1]
        self.assertEqual((method, url), ("POST", "/utilities/validations/sdJwtVc"))
        self.assertEqual(headers["Content-Type"], "application/x-www-form-urlencoded")
        self.assertEqual(parse_qs(body.decode()), {"nonce": [NONCE], "sd_jwt_vc": [_token()]})

    def test_same_device_redirect_and_code_pickup(self):
        template = "https://acw.example.org/return#vrf_1234567890123456.hash123.{RESPONSE_CODE}"
        code = "5272d373-ebab-40ec-b44d-0a9909d0da69"
        self.stub.replies = [(200, INIT), (400, {"error": "PresentationNotSubmitted"}),
                             (200, _vp()), (200, PID)]
        tx = self.verifier.start(CLAIMS, redirect_uri_template=template)
        self.assertTrue(tx.wallet_url.startswith("eu-eaap://?client_id="))
        self.assertNotIn("vrf_", tx.wallet_url)
        self.assertEqual(json.loads(self.stub.calls[0][3])["wallet_response_redirect_uri_template"],
                         template)
        self.assertEqual(self.verifier.poll(TX, tx.nonce, CLAIMS, response_code=code).status, "pending")
        self.assertEqual(self.verifier.poll(TX, tx.nonce, CLAIMS, response_code=code).status, "verified")
        for i in [1, 2]:
            self.assertEqual(self.stub.calls[i][1], "/ui/presentations/" + TX + "?response_code=" + code)
        self.assertEqual(parse_qs(self.stub.calls[3][3].decode())["nonce"], [tx.nonce])
        for bad in [template.replace("acw", "bad"), template.replace("https", "http"),
                    template.replace("{RESPONSE_CODE}", "fake"), template.replace("#", "?")]:
            with self.assertRaises(VerifierError):
                self.verifier.start(CLAIMS, bad)
        with self.assertRaises(VerifierError):
            self.verifier.poll(TX, tx.nonce, CLAIMS, response_code=code + "&invalid")

    def test_age_threshold_is_strict(self):
        for value in (False, 1, "true", None, True):
            with self.subTest(value=value):
                self.stub.replies = [(200, _vp()), (200, dict(PID, age_equal_or_over={"18": value}))]
                outcome = self.verifier.poll(TX, NONCE, ["age_over_18"])
                expected = Outcome("verified", {"age_over_18": True}) if value is True else Outcome("failed")
                self.assertEqual(outcome, expected)

    def test_pending_expiration_and_refusal(self):
        for code, body, outcome in [
            (400, {"error": "PresentationNotSubmitted"}, "pending"),
            (400, b"", "pending"),
            (404, {}, "expired"),
            (400, {"error": "InvalidResponseCode"}, "failed"),
            (200, {"error": "access_denied"}, "declined"),
            (200, {"error": "unknown"}, "failed"),
            (200, {"error": "access_denied", **_vp()}, "failed"),
            (200, {"vp_token": {"other": [_token()]}}, "failed"),
            (200, {"vp_token": {"pid": [_token(), _token()]}}, "failed"),
            (200, {"vp_token": {"pid": [{}]}}, "failed"),
            (200, {"vp_token": {"pid": ["bad.jwt.value~a.b.c"]}}, "failed"),
            (200, _vp(b"wrong-issuer"), "failed"),
            (200, {"verified": True}, "failed"),
        ]:
            with self.subTest(code=code, body=body):
                self.stub.replies = [(code, body)]
                self.assertEqual(self.verifier.poll(TX, NONCE, CLAIMS), Outcome(outcome))

    def test_missing_invalid_or_expired_claims_fail_closed(self):
        for code, changed in [(400, {}), (200, {"error": "unexpected"}), (200, {"vct": "other"}),
                              (200, {"exp": 0}), (200, {"nbf": 10**12}), (200, {"iss": ""}),
                              (200, {"birthdate": "1900-02-29"}), (200, {"given_name": False}),
                              (200, {"family_name": "   "})]:
            with self.subTest(code=code, changed=changed):
                self.stub.replies = [(200, _vp()), (code, {**PID, **changed})]
                self.assertEqual(self.verifier.poll(TX, NONCE, CLAIMS), Outcome("failed"))

    def test_reject_unsafe_request_uris_and_redirects(self):
        for changed in [{"request_uri": "https://evil.example.org/wallet/request.jwt/" + TX},
                        {"request_uri": URI + "?bad"}, {"request_uri": "javascript:alert(1)"},
                        {"request_uri": URI + "/../escape"}, {"transaction_id": "../tx"},
                        {"request_uri_method": "get"}, {"client_id": "unregistered"}]:
            with self.subTest(changed=changed), self.assertRaises(VerifierError):
                self.stub.replies = [(200, {**INIT, **changed})]
                self.verifier.start(CLAIMS)
        for reply in [(302, {}), (503, b"secret"), (200, b"invalid"), (200, b'{"a":1,"a":2}')]:
            with self.subTest(reply=reply), self.assertRaises(VerifierError) as caught:
                self.stub.replies = [reply]
                self.verifier.start(CLAIMS)
            self.assertNotIn("secret", str(caught.exception))

    def test_refuse_unsafe_configuration_and_inputs(self):
        for key, value in [("EUDI_VERIFIER_URL", "http://public.example.org"),
                           ("EUDI_WALLET_ORIGIN", "http://wallet.example.org"),
                           ("EUDI_WALLET_ORIGIN", "https://bad@wallet.example.org"),
                           ("EUDI_ISSUER_CERT_SHA256", ""), ("EUDI_INTENDED_USE_ID", ""),
                           ("EUDI_CLIENT_ID", "pre-registered"), ("EUDI_VERIFIER_TOKEN", "a\nb")]:
            with self.subTest(key=key), self.assertRaises(VerifierError):
                Verifier({**self.env, key: value})
        for claims in ([], ["unknown"], ["age_over_18", "given_name"], ["birth_date", "birth_date"]):
            with self.subTest(claims=claims), self.assertRaises(VerifierError):
                self.verifier.start(claims)
        with self.assertRaises(VerifierError):
            self.verifier.poll("../../path", NONCE, CLAIMS)
        self.assertEqual(self.stub.calls, [])
