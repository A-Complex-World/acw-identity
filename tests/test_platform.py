"""Full API through the actual middleware, including same-device callbacks.

The verifier HTTP endpoint here is a loopback stub. No real wallet is contacted.
"""
import base64
import hashlib
import json
import os
import secrets
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from urllib.parse import urlsplit

from fastapi.testclient import TestClient

from application import make_app
from storage import RETENTION
from tests.test_verifier import _Stub, _vp, CID, INIT, LEAF, PID, WALLET
from verifier import Outcome, VerifierError

HOST = "https://kyc-dev.example.org"
ORIGIN = {"Origin": HOST}
SESSIONS = "/v1/verifications"
WS = {"X-Workspace-Id":"ws_default"}
PASSWORD = secrets.token_urlsafe(36)


class Base(unittest.TestCase):
    def setup_storage(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.env = {"ACW_ADMIN_PASSWORD":PASSWORD, "ACW_BASE_URL":HOST,
                    "ACW_DATA_DIR":temp.name, "ACW_PROVIDER":"simulator"}

    def build(self):
        with patch.dict(os.environ, self.env, clear=True):
            self.app = make_app()
        self.store = self.app.state.store
        self.op = self.browser()
        response = self.op.post("/admin/login", json={"password":PASSWORD})
        self.assertEqual(response.status_code,200)
        for token in ("HttpOnly","Secure","__Host-acw","SameSite=strict"):
            self.assertIn(token,response.headers["set-cookie"])
        self.guest = self.browser()

    def browser(self):
        client = TestClient(self.app, base_url=HOST, headers=ORIGIN)
        self.addCleanup(client.close)
        return client

    def start(self, kind="identity"):
        r = self.op.post(SESSIONS, headers=WS, json={"type":kind, "reference":"test_001"})
        self.assertEqual(r.status_code,201,r.text)
        data = r.json()
        self.path = SESSIONS + "/" + data["id"]
        self.ticket = urlsplit(data["verification_url"]).fragment
        return data

    def detail(self):
        r = self.op.get(self.path,headers=WS)
        r.raise_for_status()
        return r.json()

    def choose(self,action):
        return self.guest.post("/flow/choose",json={"ticket":self.ticket,"action":action})


class Platform(Base):
    def setUp(self):
        self.setup_storage()
        self.build()

    def test_credentials_and_mode(self):
        for changed in ({"ACW_ADMIN_PASSWORD":""},{"ACW_PROVIDER":"live"},
                        {"ACW_BASE_URL":"http://example.org"},{"ACW_BASE_URL":"https://host/path"},
                        {"ACW_PROVIDER":"eudi_sandbox"}):
            with patch.dict(os.environ,{**self.env,**changed},clear=True):
                with self.assertRaises((VerifierError,ValueError)):
                    make_app()

    def test_admin_guard_and_headers(self):
        client=self.guest
        self.assertEqual(client.get("/healthz",headers={"Host":"127.0.0.1:8000"}).status_code,200)
        self.assertEqual(client.get("/",headers={"Host":"other.example"}).status_code,400)
        for path in ("/","/verify","/return","/static/holder.js","/static/console.css","/static/review.js",
                     "/showcase","/showcase/setup","/static/setup.js","/static/showcase.js","/static/manrope.woff2","/openapi.json"):
            response=client.get(path)
            self.assertEqual(response.status_code,200,path)
            self.assertIn("frame-ancestors 'none'",response.headers["content-security-policy"])
            self.assertIn("no-store",response.headers["cache-control"])
        self.assertEqual(client.get("/admin/me").status_code,401)
        self.assertEqual(client.get(SESSIONS,headers=WS).status_code,401)
        self.assertEqual(self.op.post(SESSIONS,headers={**WS,"Origin":"null"},json={}).status_code,403)
        self.assertEqual(self.op.post("/admin/workspaces",content="wrong").status_code,415)
        self.assertEqual(client.post("/admin/login",json={"password":"a"*9000}).status_code,413)
        self.assertEqual(self.op.post("/admin/logout",json={}).status_code,200)
        self.assertEqual(self.op.get("/admin/me").status_code,401)

    def test_api_scope_rotation_and_idempotency(self):
        rotate="/admin/workspaces/ws_default/rotate"
        a=self.op.post(rotate,json={}).json()["api_key"]
        self.assertNotIn(a,self.op.get("/admin/me").text)
        self.assertNotIn(a.encode(),self.store.path.read_bytes())
        b=self.op.post("/admin/workspaces",json={"name":"Test B"}).json()["api_key"]
        self.guest.headers.pop("Origin")
        headers={"Authorization":"Bearer "+a,"Idempotency-Key":"first"}
        payload={"reference":"id-1","type":"identity"}
        item=self.guest.post(SESSIONS,headers=headers,json=payload).json()
        self.assertEqual(item,self.guest.post(SESSIONS,headers=headers,json=payload).json())
        self.assertEqual(self.guest.post(SESSIONS,headers=headers,json={"reference":"other"}).status_code,409)
        other={"Authorization":"Bearer "+b}
        path=SESSIONS+"/"+item["id"]
        self.assertEqual(self.guest.get(path,headers=other).status_code,404)
        self.assertEqual(self.guest.post(path+"/cancel",headers=other,json={}).status_code,404)
        self.assertEqual(self.guest.get(SESSIONS,headers=other).json()["total"],0)
        self.assertEqual(self.guest.get(path,headers={**headers,**WS}).status_code,401)
        self.assertEqual(self.guest.post(SESSIONS,headers=headers,json={**payload,
            "callback_url":"https://invalid.example"}).status_code,422)
        self.op.post(rotate,json={}).raise_for_status()
        self.assertEqual(self.guest.get(path,headers=headers).status_code,401)

    def test_end_to_end_and_forgetting(self):
        data=self.start()
        self.assertTrue(data["test_only"])
        self.assertNotIn("test_001",data["verification_url"])
        result=self.guest.post("/flow/view",json={"ticket":self.ticket}).json()
        self.assertNotIn("reference",result)
        self.assertEqual(result["example"]["family_name"],"Mustermann")
        self.assertEqual(self.choose("wallet").status_code,409)
        receipt=self.choose("simulate")
        self.assertEqual(receipt.json()["status"],"simulated")
        self.assertNotIn("Mustermann",receipt.text)
        self.assertEqual(self.choose("simulate").status_code,409)
        self.assertEqual(self.detail()["result"]["claims"],result["example"])
        self.assertNotIn("Mustermann",self.op.get(SESSIONS,headers=WS).text)
        self.assertNotIn(b"Mustermann",self.store.path.read_bytes())
        self.assertIsNone(self.detail()["verification_url"])
        self.assertEqual(self.op.get(self.path+"/review",headers=WS).json()["decision"],"needs_review")
        with patch("storage.time.time",return_value=time.time()+301):
            self.assertIsNone(self.detail()["result"]["claims"])
        self.assertFalse(self.store.claims)
        with self.store.write() as db:
            db.execute("UPDATE sessions SET created=created-?",(RETENTION+10,))
        self.assertEqual(self.op.get(SESSIONS,headers=WS).json()["total"],0)

    def test_boolean_only_and_decline(self):
        self.start("age_over_18")
        self.choose("simulate").raise_for_status()
        self.assertEqual(self.detail()["result"]["claims"],{"age_over_18":True})
        self.start()
        self.assertEqual(self.choose("decline").json()["status"],"declined")
        self.assertIsNone(self.detail()["result"])

    def test_atomic_decisions(self):
        self.start()
        with ThreadPoolExecutor(2) as threads:
            results=list(threads.map(self.choose,["decline","simulate"]))
        self.assertEqual(sorted(r.status_code for r in results),[200,409])
        self.assertEqual(len(self.detail()["events"]),2)

    def test_cancel_invalid_ticket_and_expiry(self):
        self.start()
        original=self.ticket
        self.ticket=original[:-1]+("1" if original[-1]!="1" else "0")
        self.assertEqual(self.choose("simulate").status_code,404)
        self.ticket=original
        self.op.post(self.path+"/cancel",headers=WS,json={}).raise_for_status()
        self.assertEqual(self.choose("simulate").status_code,409)
        self.assertEqual(self.detail()["status"],"cancelled")
        self.start()
        with patch("time.time",return_value=time.time()+601):
            self.assertEqual(self.choose("simulate").status_code,410)
            self.assertEqual(self.detail()["status"],"expired")


class Sandbox(Base):
    def setUp(self):
        self.setup_storage()
        self.server = ThreadingHTTPServer(("127.0.0.1",0),_Stub)
        self.server.calls=[]
        self.server.replies=[]
        thread=threading.Thread(target=self.server.serve_forever,args=(0.02,),daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.env.update(ACW_PROVIDER="eudi_sandbox",EUDI_INTENDED_USE_ID="acw_test",
            EUDI_VERIFIER_URL="http://127.0.0.1:"+str(self.server.server_port),
            EUDI_WALLET_ORIGIN=WALLET,EUDI_CLIENT_ID=CID,
            EUDI_ISSUER_CERT_SHA256=hashlib.sha256(LEAF).hexdigest())
        self.build()

    def launch(self,kind="identity"):
        self.start(kind)
        self.server.replies=[(200,INIT)]
        self.assertEqual(self.choose("simulate").status_code,409)
        opened=self.choose("wallet")
        self.assertEqual(opened.status_code,200,opened.text)
        self.assertIn("__Host-return-",opened.headers["set-cookie"])
        self.assertTrue(opened.json()["wallet_url"].startswith("eu-eaap://?"))
        self.assertEqual(self.choose("wallet").status_code,409)
        body=json.loads(self.server.calls[-1][3])
        redirect=body["wallet_response_redirect_uri_template"]
        self.assertTrue(redirect.startswith(HOST+"/return#"))
        self.assertNotIn(self.ticket,redirect)
        return {"state":redirect.split("#")[1].split(".")[0],"code":"S"*32}

    def test_wallet_and_replay(self):
        body=self.launch()
        qr=self.guest.post("/flow/qr",json={"ticket":self.ticket}).json()["qr"]
        self.assertTrue(base64.b64decode(qr.split(",")[1]).startswith(b"<svg"))
        self.assertEqual(self.browser().post("/flow/pickup",json=body).status_code,403)
        self.assertEqual(len(self.server.calls),1)
        self.server.replies=[(400,{"error":"PresentationNotSubmitted"}),(200,_vp()),(200,PID)]
        self.assertEqual(self.guest.post("/flow/pickup",json=body).json()["status"],"pending")
        result=self.guest.post("/flow/pickup",json=body)
        self.assertEqual(result.json()["status"],"sandbox_verified",result.text)
        self.assertNotIn("Ada",result.text)
        self.assertEqual(self.detail()["result"]["claims"]["given_name"],"Ada")
        self.assertEqual(self.guest.post("/flow/pickup",json=body).status_code,409)
        self.assertIn("?response_code="+body["code"],self.server.calls[1][1])

    def test_demo_language_is_bound_to_the_wallet_session(self):
        self.start()
        request = {"ticket":self.ticket,"language":"de"}
        with patch("flow.qr_data", return_value="image") as qr:
            self.guest.post("/flow/qr",json=request).raise_for_status()
            qr.assert_called_once_with(HOST + "/verify?lang=de#" + self.ticket)
        invalid = dict(request,language="de&next=other")
        self.assertEqual(self.guest.post("/flow/qr",json=invalid).status_code,422)
        self.assertEqual(self.guest.post("/flow/choose",json=dict(invalid,action="wallet")).status_code,422)
        self.server.replies = [(200,INIT),(200,_vp()),(200,PID)]
        self.guest.post("/flow/choose",json=dict(request,action="wallet")).raise_for_status()
        redirect = json.loads(self.server.calls[-1][3])["wallet_response_redirect_uri_template"]
        self.assertTrue(redirect.startswith(HOST+"/return#"))
        body = {"state":redirect.split("#")[1].split(".")[0],"code":"S"*32}
        self.assertEqual(self.browser().post("/flow/pickup",json=body).status_code,403)
        result = self.guest.post("/flow/pickup",json=body).json()
        self.assertEqual(result["language"],"de")
        self.assertEqual(result["status"],"sandbox_verified")
        self.assertNotIn("claims",result)

    def test_registered_name_only(self):
        self.env["EUDI_PROFILE"] = "pid_name"
        self.build()
        for kind in ("identity", "age_over_18"):
            r = self.op.post(SESSIONS, headers=WS, json={"type":kind,"reference":"blocked"})
            self.assertEqual(r.status_code, 422)
        body = self.launch("pid_name")
        query = json.loads(self.server.calls[-1][3])["dcql_query"]
        self.assertEqual([c["path"] for c in query["credentials"][0]["claims"]],
                         [["given_name"], ["family_name"]])
        self.server.replies = [(200,_vp()),(200,PID)]
        self.guest.post("/flow/pickup",json=body).raise_for_status()
        detail = self.detail()
        self.assertEqual(set(detail["result"]["claims"]), {"given_name","family_name"})
        self.assertIsNone(detail["review_decision"])

    def test_registered_identity_only(self):
        self.env["EUDI_PROFILE"] = "identity"
        self.build()
        self.assertEqual(self.op.get("/admin/me").json()["checks"], ["identity"])
        for kind in ("pid_name", "age_over_18"):
            r = self.op.post(SESSIONS, headers=WS, json={"type":kind, "reference":"blocked"})
            self.assertEqual(r.status_code, 422)
        body = self.launch()
        query = json.loads(self.server.calls[-1][3])["dcql_query"]
        self.assertEqual([c["path"] for c in query["credentials"][0]["claims"]],
                         [["given_name"], ["family_name"], ["birthdate"]])
        self.server.replies = [(200,_vp()),(200,PID)]
        self.guest.post("/flow/pickup",json=body).raise_for_status()
        detail = self.detail()
        self.assertEqual(detail["result"]["claims"],
                         {"given_name":"Ada","family_name":"Müller","birth_date":"1994-11-28"})
        self.assertEqual(detail["review_decision"], "needs_review")

    def test_partial_demo_result_cannot_complete_workspace_session(self):
        body = self.launch()
        incomplete = Outcome("partial", {"given_name":"Ada","nationalities":[]}, "nationalities_empty")
        with patch.object(self.app.state.verifier, "poll", return_value=incomplete), self.assertLogs("flow"):
            reply = self.guest.post("/flow/pickup",json=body)
        self.assertEqual(reply.json()["status"],"failed")
        self.assertNotIn("Ada",reply.text)
        self.assertIsNone(self.detail()["result"])
        self.assertFalse(self.store.claims)

    def test_bad_issuer(self):
        body=self.launch()
        self.server.replies=[(200,_vp(b"wrong"))]
        with self.assertLogs("flow",level="WARNING") as logs:
            reply=self.guest.post("/flow/pickup",json=body)
        self.assertEqual(logs.output,["WARNING:flow:EUDI verification failed at issuer_pin"])
        self.assertEqual(reply.json()["status"],"failed")
        self.assertNotIn("issuer_pin",reply.text)
        self.assertIsNone(self.detail()["result"])

    def test_wallet_error_cannot_inject_diagnostic_data(self):
        body=self.launch()
        self.server.replies=[(200,{"error":"untrusted input","error_description":"private details"})]
        with self.assertLogs("flow",level="WARNING") as logs:
            reply=self.guest.post("/flow/pickup",json=body)
        self.assertEqual(logs.output,["WARNING:flow:EUDI verification failed at wallet_error"])
        self.assertEqual(reply.json()["status"],"failed")
        self.assertNotIn("private details",reply.text)
        self.assertNotIn("wallet_error",str(self.detail()))

    def test_restart_cancels_but_keeps_history(self):
        self.launch()
        self.build()
        self.assertEqual(self.detail()["status"],"cancelled")

    def test_failed_start(self):
        self.start()
        self.server.replies=[(503,{})]
        self.assertEqual(self.choose("wallet").status_code,502)
        self.assertEqual(self.detail()["status"],"failed")
