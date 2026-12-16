# Signed test notifications

Webhooks are optional and off by default. In Dokploy, set both runtime variables on the ACW Identity application and redeploy.

| Variable | Value |
|---|---|
| `ACW_WEBHOOK_URL` | A fixed HTTPS endpoint you control, e.g. `https://events.example.org/identity`. Omit credentials, query strings, fragments and redirects. |
| `ACW_WEBHOOK_SECRET` | A dedicated random signing key. Generate it with `openssl rand -hex 32`. Put the printed string in the application and receiver secret stores. Use its ASCII bytes directly. |

Only the **default workspace** (`ws_default`) sends updates. The app chooses the fields and destination. Session API clients cannot set a callback URL. The local Compose launcher omits webhook settings.

## Incoming POST

The JSON contains test status metadata. Identity claims, references, wallet links and credentials stay out of the payload.

```json
{
  "event_id": "evt_example",
  "event": "verification.updated",
  "data": {
    "id": "vrf_example",
    "provider": "simulator",
    "type": "identity",
    "status": "simulated",
    "updated_at": "2026-12-16T19:00:00Z"
  }
}
```

Verify the **raw request bytes** before parsing JSON. This Python example expects the two header values as strings, the body as bytes and the secret as a string.

```python
import hmac
import json
import time

def authenticate(timestamp, signature, raw, secret):
    # X-ACW-Timestamp and X-ACW-Signature
    if not timestamp or not signature or not signature.isascii():
        raise ValueError("Missing or invalid headers")
    if len(timestamp) != 10 or not timestamp.isascii() or not timestamp.isdigit():
        raise ValueError("Malformed timestamp")
    if abs(time.time() - int(timestamp)) > 300:
        raise ValueError("Outside delivery window")
    signed = timestamp.encode("ascii") + b"." + raw
    expected = "v1=" + hmac.digest(secret.encode("ascii"), signed, "sha256").hex()
    if not hmac.compare_digest(expected, signature):
        raise ValueError("Invalid signature")
    return json.loads(raw)
```

Reject invalid requests. Store each accepted `event_id` once with a unique constraint and retain the deduplication record for at least 24 hours. Return a 2xx promptly after persisting the notification, including for duplicates. Recheck `GET /v1/verifications/{id}` using your workspace key when you need current state. Test claims expire after five minutes and disappear on restart. Both `simulated` and `sandbox_verified` are test outcomes. Never approve a live customer based on them.

## Delivery limits

A SQLite outbox keeps the latest queued state per verification. A newer state replaces an older retry. Delivery can be duplicated, delayed, skipped or arrive out of order. Poll the session API if updates matter. On network failures and non-2xx responses the worker schedules up to five retries after 5, 30, 120, 600 and 1,200 seconds. Each retry keeps its event ID and body and receives a new timestamp and signature. Attempts use a four-second HTTP timeout per operation. The worker drops outstanding notifications after one hour, on exhausting retries, or when the URL or signing key changes. Disabling webhooks and restarting clears the queue. Use one worker and SQLite 3.35 or newer.
