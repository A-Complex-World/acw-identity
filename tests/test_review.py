import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

import review
import sessions
from access import Access
from hooks import Webhooks
from storage import Store


URL = "http://127.0.0.1:8000"
ADMIN = {"X-Workspace-Id": "ws_default", "Origin": URL}
PROFILE = {"given_name": "Ari", "family_name": "Testperson", "birth_date": "1994-01-02"}
APPROVE = {"revision": 0, "decision": "approved", "purpose": "complete", "ownership": "complete",
           "pep": "complete", "sanctions": "complete", "risk": "standard"}


class ReviewTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store = Store(temp.name, URL, "A" * 36, "simulator", Webhooks())
        with self.store.db() as db:
            review.install(db)
        self.client = self.make_app()
        self.path = self.create(self.client)

    def make_app(self, key=""):
        app = FastAPI()
        access = Access(self.store, "A" * 36)
        app.include_router(access.router())
        app.include_router(sessions.router(self.store, access.auth))
        with patch.dict(os.environ, {"ACW_OPENSANCTIONS_TEST_KEY": key}):
            app.include_router(review.router(self.store, access.auth))
        client = TestClient(app, base_url=URL)
        self.addCleanup(client.close)
        client.post("/admin/login", json={"password": "A" * 36}).raise_for_status()
        return client

    def create(self, client, kind="identity", pending=False):
        item = client.post("/v1/verifications", headers=ADMIN, json={"reference": "x", "type": kind})
        item.raise_for_status()
        sid = item.json()["id"]
        if not pending:
            with self.store.write() as db:
                row = db.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone()
                self.store.finish(db, row, "simulated", PROFILE if kind == "identity" else {"age_over_18": True})
        return f"/v1/verifications/{sid}/review"

    def test_operator_decision_and_tenant_scope(self):
        token = self.client.post("/admin/workspaces/ws_default/rotate").json()["api_key"]
        auth = {"Authorization": "Bearer " + token}
        other = self.client.post("/admin/workspaces", json={"name":"Other"}).json()["api_key"]
        self.assertEqual(self.client.get(self.path, headers={"Authorization":"Bearer " + other}).status_code, 404)
        self.assertEqual(self.client.post(self.path, headers=auth, json=APPROVE).status_code, 403)
        self.assertEqual(self.client.post(self.path, headers=dict(ADMIN, Origin="null"), json=APPROVE).status_code, 403)
        self.assertEqual(self.client.get(self.create(self.client, "age_over_18"), headers=ADMIN).status_code, 409)
        self.assertEqual(self.client.get(self.create(self.client, pending=True), headers=ADMIN).status_code, 409)
        result = self.client.post(self.path, headers=ADMIN, json=APPROVE)
        self.assertEqual(result.status_code, 200, result.text)
        self.assertTrue(result.json()["test_only"])
        self.assertEqual(self.client.get(self.path, headers=auth).json()["decision"], "approved")
        body = dict(APPROVE, revision=1, decision="rejected")
        self.assertEqual(self.client.post(self.path, headers=ADMIN, json=body).status_code, 409)
        with self.store.write() as db:
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("DELETE FROM reviews")
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("UPDATE reviews SET seq=4")
            self.assertNotIn(PROFILE["family_name"], db.execute("SELECT event FROM reviews").fetchone()[0])
            db.execute("DELETE FROM sessions")
            self.assertEqual(db.execute("SELECT count(*) FROM reviews").fetchone()[0], 0)

    def test_guardrails(self):
        for field in ("purpose", "ownership", "pep", "sanctions", "risk"):
            payload = dict(APPROVE, **{field: "elevated" if field == "risk" else "pending"})
            self.assertEqual(self.client.post(self.path, headers=ADMIN, json=payload).status_code, 409)
        self.assertEqual(self.client.post(self.path, headers=ADMIN, json=dict(APPROVE, note="Hello")).status_code, 422)
        draft = dict(APPROVE, pep="flagged", decision="needs_review")
        self.assertTrue(self.client.post(self.path, headers=ADMIN, json=draft).json()["flagged"])
        self.assertEqual(self.client.post(self.path, headers=ADMIN, json=draft).status_code, 409)
        self.assertEqual(self.client.post(self.path, headers=ADMIN, json=dict(APPROVE, revision=1)).status_code, 409)
        reject = dict(APPROVE, decision="rejected", revision=1)
        self.assertEqual(self.client.post(self.path, headers=ADMIN, json=reject).json()["decision"], "rejected")

    def test_expired_evidence(self):
        self.store.claims.clear()
        self.assertEqual(self.client.post(self.path, headers=ADMIN, json=APPROVE).status_code, 409)

    def test_interrupted_screening_is_never_replayed(self):
        with self.store.db() as db:
            review._append(db, self.path.split("/")[-2], 0, screening="running")
            review.install(db)
            review.install(db)
        status = self.client.get(self.path, headers=ADMIN).json()
        self.assertEqual(status["screening"], "error")
        self.assertEqual(status["revision"], 2)
        self.assertEqual(self.client.post(self.path, headers=ADMIN, json=dict(APPROVE, revision=2)).status_code, 409)

    @patch("review.httpx.stream")
    def test_opt_in_and_matching(self, stream):
        client = self.make_app("test-secret")
        query = {"schema": "Person", "properties": {"firstName":["Ari"], "lastName":["Testperson"],
                                                  "birthDate":["1994-01-02"]}}
        payload = {"responses":{"subject":{"query": query, "total":{"value":0,"relation":"eq"},
                                           "status":200, "results":[]}}}
        stream.return_value.__enter__.return_value = httpx.Response(200, json=payload)
        screen = self.path + "/screen"
        body = {"revision": 0, "send_test_data": True}
        self.assertEqual(self.client.post(screen, headers=ADMIN, json=body).status_code, 403)
        self.assertEqual(client.post(screen, headers=ADMIN, json=dict(body, send_test_data=False)).status_code, 403)
        self.assertEqual(client.post(self.path, headers=ADMIN, json=APPROVE).status_code, 409)
        stream.assert_not_called()
        result = client.post(screen, headers=ADMIN, json=body)
        self.assertEqual(result.json()["screening"], "no_hit", result.text)
        self.assertEqual(stream.call_args.kwargs["json"], {"queries":{"subject":query}})
        self.assertNotIn("Testperson", result.text)
        self.assertNotIn("test-secret", result.text)
        self.assertEqual(client.post(screen, headers=ADMIN, json=body).status_code, 409)
        stream.assert_called_once()
        decision = client.post(self.path, headers=ADMIN, json=dict(APPROVE, revision=2))
        self.assertEqual(decision.json()["decision"], "approved")

    @patch("review.httpx.stream")
    def test_candidate_or_error_blocks_approval(self, stream):
        client = self.make_app("test-secret")
        match = {"responses":{"subject":{"status":200,"total":{"value":1, "relation":"eq"},
                 "query":{"schema":"Person", "properties":{"firstName":["Ari"], "lastName":["Testperson"],
                                                          "birthDate":["1994-01-02"]}},
                 "results":[{"match":True,"score":0.95}]}}}
        for payload, expected in ((match, "candidate"), ({}, "error"), ({"error":"x"}, "error")):
            path = self.create(client)
            stream.return_value.__enter__.return_value = httpx.Response(200, json=payload)
            result = client.post(path + "/screen", headers=ADMIN, json={"revision":0,"send_test_data":True})
            self.assertEqual(result.json()["screening"], expected, result.text)
            self.assertEqual(client.post(path, headers=ADMIN, json=dict(APPROVE, revision=2)).status_code, 409)
            self.assertEqual(self.client.post(path, headers=ADMIN, json=dict(APPROVE, revision=2)).status_code, 409)


if __name__ == "__main__":
    unittest.main()
