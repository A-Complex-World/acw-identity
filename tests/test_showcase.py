"""Access separation and server-side decisions for d-you customer demonstrations."""
import time
import uuid
from datetime import date
from unittest.mock import patch
from urllib.parse import urlsplit

from showcase import DEMO_TTL, DIRECT_TTL, adult
from tests.test_platform import Base, SESSIONS, WS
from tests.test_verifier import CID, WALLET
from verifier import Outcome, Transaction, VerifierError

MANAGE = "/admin/demo-password"
UNLOCK = "/showcase/unlock"
START = "/showcase/start"
STATUS = "/showcase/status"
CANCEL = "/showcase/cancel"


class Demos(Base):
    def setUp(self):
        self.setup_storage()
        self.env.update(ACW_PROVIDER="eudi_sandbox",EUDI_INTENDED_USE_ID="acw_test",
                        EUDI_VERIFIER_URL="http://verifier:8080",EUDI_WALLET_ORIGIN=WALLET,
                        EUDI_CLIENT_ID=CID,EUDI_TRUST_MODE="dyou",EUDI_PROFILE="identity")
        self.build()
        self.phone = self.browser()

    def issue(self):
        result = self.op.post(MANAGE,json={"action":"issue"})
        result.raise_for_status()
        return result.json()["password"]

    def unlock(self, client, password):
        response = client.post(UNLOCK,json={"password":password})
        response.raise_for_status()
        for attr in ("HttpOnly","Secure","SameSite=strict","__Host-acw-demo"):
            self.assertIn(attr,response.headers["set-cookie"])

    def start_demo(self, scenario="bank", client=None):
        data = {"scenario":scenario,"nonce":str(uuid.uuid4())}
        response = (client or self.guest).post(START,json=data)
        response.raise_for_status()
        result = response.json()
        ticket = urlsplit(result["verification_url"]).fragment
        return {"id":result["id"]}, {"ticket":ticket}

    def test_guest_is_not_operator_and_cannot_access_another_demo(self):
        self.assertEqual(self.guest.get(MANAGE).status_code,401)
        self.assertEqual(self.guest.post(START,json={"scenario":"shop","nonce":str(uuid.uuid4())}).status_code,401)
        self.assertEqual(self.guest.get("/showcase/access").json(),{"dyou":True,"unlocked":False})
        password = self.issue()
        self.assertNotIn(password,self.op.get(MANAGE).text)
        self.unlock(self.guest,password)
        self.unlock(self.phone,password)
        session,ticket = self.start_demo()
        self.assertEqual(self.guest.get("/admin/me").status_code,401)
        self.assertEqual(self.guest.get(SESSIONS,headers=WS).status_code,401)
        self.assertEqual(self.guest.post(MANAGE,json={"action":"revoke"}).status_code,401)
        for path in (STATUS,CANCEL):
            self.assertEqual(self.phone.post(path,json=session).status_code,404)
        self.assertEqual(self.guest.post(CANCEL,json=session).json()["status"],"cancelled")
        self.assertEqual(self.phone.post("/flow/qr",json=ticket).status_code,409)
        self.assertEqual(self.op.get(SESSIONS,headers=WS).json()["total"],0)

    def test_revoke_rotate_expire_and_reset(self):
        original = self.issue()
        self.unlock(self.guest,original)
        guest,ticket = self.start_demo()
        operator,_ = self.start_demo(client=self.op)
        password = self.issue()
        self.assertEqual(self.guest.post(UNLOCK,json={"password":original}).status_code,401)
        self.assertEqual(self.guest.post(STATUS,json=guest).status_code,401)
        self.assertEqual(self.phone.post("/flow/view",json=ticket).json()["status"],"cancelled")
        self.assertEqual(self.op.post(STATUS,json=operator).json()["status"],"pending")
        self.unlock(self.guest,password)
        self.op.post(MANAGE,json={"action":"revoke"}).raise_for_status()
        self.assertEqual(self.guest.get("/showcase/access").json()["unlocked"],False)
        password = self.issue()
        self.unlock(self.guest,password)
        with patch("time.time",return_value=time.time()+DEMO_TTL+1):
            self.assertEqual(self.guest.post(UNLOCK,json={"password":password}).status_code,401)
            self.assertFalse(self.guest.get("/showcase/access").json()["unlocked"])

    def test_limits_and_idempotency(self):
        password = self.issue()
        for _ in range(10):
            self.assertEqual(self.guest.post(UNLOCK,json={"password":"wrong"}).status_code,401)
        self.assertEqual(self.guest.post(UNLOCK,json={"password":password}).status_code,429)
        self.unlock(self.guest,self.issue())
        body = {"scenario":"bank","nonce":str(uuid.uuid4())}
        first = self.guest.post(START,json=body)
        self.assertEqual(first.status_code,200)
        self.assertEqual(self.guest.post(START,json=body).json(),first.json())
        self.assertEqual(self.guest.post(START,json=dict(body,scenario="shop")).status_code,409)
        self.assertEqual(self.guest.post(START,json=dict(body,age_ok=True)).status_code,422)
        for _ in range(4):
            self.start_demo()
        self.assertEqual(self.guest.post(START,json=dict(body,nonce=str(uuid.uuid4()))).status_code,429)

    def test_private_results_and_no_workspace_data(self):
        self.unlock(self.guest,self.issue())
        for scene,birth,expected in (("shop","2000-01-01",True),("shop","2020-04-04",False),
                                     ("supplier","2001-01-01",None),("bank","2001-01-01",None)):
            session,ticket = self.start_demo(scene)
            self.assertEqual(self.phone.post("/flow/choose",json=dict(ticket,action="simulate")).status_code,409)
            tx = Transaction("tx","openid4vp://?test","nonce")
            with patch.object(self.app.state.verifier,"start",return_value=tx) as start:
                self.phone.post("/flow/choose",json=dict(ticket,action="wallet")).raise_for_status()
            state = urlsplit(start.call_args.args[1]).fragment.split(".")[0]
            claims = {"given_name":"Erika","family_name":"Mustermann","birth_date":birth}
            with patch.object(self.app.state.verifier,"poll",return_value=Outcome("verified",claims)):
                pickup = self.phone.post("/flow/pickup",json={"state":state,"code":"s"*24})
            self.assertEqual(pickup.json()["status"],"sandbox_verified")
            self.assertNotIn("age_ok",pickup.json())
            result = self.guest.post(STATUS,json=session)
            self.assertEqual(result.json()["status"],"sandbox_verified")
            self.assertIs(result.json().get("age_ok"),expected)
            self.assertNotIn("Mustermann",result.text)
            self.assertNotIn(birth,result.text)
            self.assertFalse(self.store.claims)
            self.assertFalse(self.store.transactions)
        self.assertEqual(self.op.get(SESSIONS,headers=WS).json()["total"],0)

    def test_18th_birthday(self):
        self.assertFalse(adult("2008-07-14",date(2026,7,13)))
        self.assertTrue(adult("2008-07-14",date(2026,7,14)))
        self.assertFalse(adult("2008-02-29",date(2026,2,28)))
        self.assertTrue(adult("2008-02-29",date(2026,3,1)))

    def test_no_dyou_in_simulator(self):
        self.env.update(ACW_PROVIDER="simulator")
        self.build()
        self.assertEqual(self.op.get("/showcase/access").json(),{"dyou":False,"unlocked":False})
        self.assertEqual(self.op.post(MANAGE,json={"action":"issue"}).status_code,409)
        self.assertEqual(self.op.post(START,json={"scenario":"bank","nonce":str(uuid.uuid4())}).status_code,409)

    def direct(self, scene="shop", client=None):
        body = {"scenario":scene, "nonce":str(uuid.uuid4()), "method":"direct"}
        tx = Transaction("private-id","openid4vp://?request_uri=test","private-nonce")
        with patch.object(self.app.state.verifier,"start",return_value=tx) as start:
            response = (client or self.op).post(START,json=body)
            response.raise_for_status()
            start.assert_called_once_with(["given_name","family_name","birth_date"])
        return body, response.json()

    def test_scanner_separation_and_replay(self):
        body, info = self.direct()
        self.assertEqual(info["method"],"direct")
        self.assertTrue(info["qr"].startswith("data:image/svg+xml;base64,"))
        self.assertEqual(set(info),{"id","scenario","provider","type","method","expires_at","qr","status"})
        self.assertEqual(self.op.post(START,json=body).json(),info)
        self.assertEqual(self.op.post(START,json=dict(body,method="camera")).status_code,409)
        self.assertEqual(self.guest.post(START,json=body).status_code,401)
        session = {"id":info["id"]}
        # Even a valid MAC cannot turn this QR into a hosted phone check.
        ticket = {"ticket":self.store.ticket(info["id"])}
        for path in ("/flow/qr","/flow/view"):
            self.assertEqual(self.phone.post(path,json=ticket).status_code,404)
        self.assertEqual(self.phone.post("/flow/choose",json=dict(ticket,action="wallet")).status_code,404)
        with patch.object(self.app.state.verifier,"poll",return_value=Outcome("pending")) as poll:
            self.assertEqual(self.guest.post(STATUS,json=session).status_code,401)
            poll.assert_not_called()
            for _ in range(2):
                result = self.op.post(STATUS,json=session).json()
                self.assertEqual(result["status"],"pending")
                self.assertNotIn("qr",result)
            poll.assert_called_once_with("private-id","private-nonce",["given_name","family_name","birth_date"])
        claims = {"given_name":"Erika","family_name":"Mustermann","birth_date":"2020-04-04"}
        with patch("showcase.time.monotonic",return_value=time.monotonic()+2), \
                patch.object(self.app.state.verifier,"poll",return_value=Outcome("verified",claims)) as poll:
            result = self.op.post(STATUS,json=session).json()
            self.assertEqual(result["status"],"sandbox_verified")
            self.assertIs(result["age_ok"],False)
            self.assertNotIn("claims",result)
            self.assertEqual(self.op.post(START,json=body).json(),result)
            self.assertEqual(self.op.post(STATUS,json=session).json(),result)
            poll.assert_called_once()
        self.assertFalse(self.store.claims)
        self.assertEqual(self.op.get(SESSIONS,headers=WS).json()["total"],0)

    def test_direct_cancellation_wins_over_late_verified_result(self):
        _, info = self.direct("supplier")
        session = {"id":info["id"]}

        def late_response(*args):
            # A second status read cannot consume the response while polling.
            self.assertEqual(self.op.post(STATUS,json=session).json()["status"],"pending")
            self.assertEqual(self.op.post(CANCEL,json=session).json()["status"],"cancelled")
            return Outcome("verified",{"given_name":"Erika","family_name":"Mustermann","birth_date":"2000-01-01"})

        with patch.object(self.app.state.verifier,"poll",side_effect=late_response) as poll:
            self.assertEqual(self.op.post(STATUS,json=session).json()["status"],"cancelled")
            poll.assert_called_once()

    def test_scanner_timeout_revocation_and_errors_fail_closed(self):
        self.unlock(self.guest,self.issue())
        _, guest = self.direct(client=self.guest)
        self.op.post(MANAGE,json={"action":"revoke"}).raise_for_status()
        _, active = self.direct()
        with patch.object(self.app.state.verifier,"poll") as poll:
            self.assertEqual(self.guest.post(STATUS,json={"id":guest["id"]}).status_code,401)
            with patch("time.time",return_value=time.time()+DIRECT_TTL+1):
                result = self.op.post(STATUS,json={"id":active["id"]}).json()
                self.assertEqual(result["status"],"expired")
            poll.assert_not_called()
        _, fresh = self.direct()
        with patch.object(self.app.state.verifier,"poll",side_effect=VerifierError()):
            result = self.op.post(STATUS,json={"id":fresh["id"]}).json()
            self.assertEqual(result["status"],"failed")
            self.assertNotIn("age_ok",result)
