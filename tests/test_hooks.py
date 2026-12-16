import hmac
import json
import os
import sqlite3
import tempfile
import unittest
from contextlib import nullcontext
from unittest.mock import patch

import httpx

from hooks import Webhooks


URL = "https://events.example.org/identity"
KEY = "test-key-" * 5
DATA = {"id": "test1", "provider": "simulator", "type": "identity",
        "status": "simulated", "updated_at": "2026-12-16T19:00:00Z"}


def configured(url=URL, key=KEY):
    with patch.dict(os.environ, {"ACW_WEBHOOK_URL": url, "ACW_WEBHOOK_SECRET": key}):
        return Webhooks.from_env()


class HookTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = tmp.name + "/test.db"
        self.db = self.connect()
        self.hooks = configured()
        self.hooks.install(self.db)
        self.clock = self.enterContext(patch("hooks.time", return_value=2_000_000_000))
        self.send = self.enterContext(patch("hooks.httpx.stream", autospec=True))
        self.send.return_value = nullcontext(httpx.Response(204))

    def connect(self):
        db = sqlite3.connect(self.path, isolation_level=None, timeout=0.1)
        db.row_factory = sqlite3.Row
        self.addCleanup(db.close)
        return db

    def test_validate_env(self):
        self.assertNotIn(KEY, repr(self.hooks))
        for url in ["", "http://example.org", "https://", URL + "?x=y", URL + "#token",
                    "https://a:b@example.org", "https://example.org:65536", "https://bad host"]:
            with self.subTest(url=url), self.assertRaises(ValueError):
                configured(url)
        for secret in ["", "short", KEY + "\n"]:
            with self.assertRaises(ValueError):
                configured(key=secret)

    def test_disabled_and_workspace_scope(self):
        off = configured("", "")
        self.assertFalse(off.enabled)
        off.enqueue(self.db, DATA)
        self.hooks.enqueue(self.db, DATA, workspace_id="ws_other")
        self.hooks.enqueue(self.db, {**DATA, "workspace_id": "ws_other"})
        self.hooks.dispatch(self.db)
        self.send.assert_not_called()

    def test_rollback_and_persistence(self):
        self.db.execute("BEGIN")
        self.hooks.enqueue(self.db, DATA)
        with self.assertRaises(RuntimeError):
            self.hooks.dispatch(self.db)
        self.db.rollback()
        self.hooks.dispatch(self.db)
        self.send.assert_not_called()
        self.hooks.enqueue(self.db, DATA)
        self.db.close()
        db = self.connect()
        configured().install(db)
        configured().dispatch(db)
        self.send.assert_called_once()

    def test_exact_signature_and_field_allowlist(self):
        self.hooks.enqueue(self.db, {**DATA, "callback_url": "https://other.invalid",
                                     "reference": "hidden", "claims": {"id": "private"}})
        self.hooks.dispatch(self.db)
        self.hooks.dispatch(self.db)
        self.send.assert_called_once()
        args, opts = self.send.call_args
        self.assertEqual(args, ("POST", URL))
        self.assertFalse(opts["follow_redirects"])
        self.assertFalse(opts["trust_env"])
        self.assertGreater(opts["timeout"], 0)
        headers, body = opts["headers"], opts["content"]
        event = json.loads(body)
        self.assertEqual(event["data"], DATA)
        self.assertEqual(event["event"], "verification.updated")
        self.assertTrue(event["event_id"].startswith("evt_"))
        self.assertEqual(headers["X-ACW-Timestamp"], "2000000000")
        mac = hmac.new(KEY.encode(), b"2000000000." + body, "sha256").hexdigest()
        self.assertEqual(headers["X-ACW-Signature"], "v1=" + mac)

    def test_changed_config_and_expiration(self):
        for other in (configured(URL + "-new"), configured(key=KEY + "x"), configured("", "")):
            self.hooks.enqueue(self.db, DATA)
            other.install(self.db)
            self.hooks.dispatch(self.db)
        self.hooks.enqueue(self.db, DATA)
        self.clock.return_value += 3600
        self.hooks.dispatch(self.db)
        self.send.assert_not_called()

    def test_retry_backoff_and_event_identity(self):
        self.send.side_effect = [httpx.ReadTimeout("timeout"), nullcontext(httpx.Response(302)),
                                 nullcontext(httpx.Response(200))]
        self.hooks.enqueue(self.db, DATA)
        for seconds, expected in [(0, 1), (4, 1), (1, 2), (29, 2), (1, 3), (600, 3)]:
            self.clock.return_value += seconds
            self.hooks.dispatch(self.db)
            self.assertEqual(self.send.call_count, expected)
        self.assertEqual(len({call.kwargs["content"] for call in self.send.call_args_list}), 1)
        self.assertEqual(len({call.kwargs["headers"]["X-ACW-Signature"]
                              for call in self.send.call_args_list}), 3)

    def test_retry_bound(self):
        self.send.return_value = nullcontext(httpx.Response(503))
        self.hooks.enqueue(self.db, DATA)
        for seconds in (0, 5, 30, 120, 600, 1200, 1300):
            self.clock.return_value += seconds
            self.hooks.dispatch(self.db)
        self.assertEqual(self.send.call_count, 6)

    def test_in_flight_status_replacement_is_preserved(self):
        other = self.connect()

        def while_in_flight(*args, **kwargs):
            # A second worker should neither block nor duplicate an active lease.
            self.send.side_effect = None
            self.hooks.dispatch(other)
            self.assertEqual(self.send.call_count, 1)
            self.hooks.enqueue(other, DATA)
            return nullcontext(httpx.Response(204))

        self.send.side_effect = while_in_flight
        self.hooks.enqueue(self.db, {**DATA, "status": "pending"})
        self.hooks.dispatch(self.db)
        self.hooks.dispatch(self.db)
        self.assertEqual(self.send.call_count, 2)
        self.assertEqual(json.loads(self.send.call_args.kwargs["content"])["data"], DATA)


if __name__ == "__main__":
    unittest.main()
