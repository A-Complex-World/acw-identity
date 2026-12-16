"""Integration example. Call from a trusted development server with a test workspace key."""
from __future__ import annotations

import os
import re
import secrets
import time
from urllib.parse import urlsplit

import httpx


class IdentityClient:
    def __init__(self, base_url, api_key):
        self.base = base_url.rstrip("/")
        parsed = urlsplit(self.base)
        if not (re.fullmatch(r"https?://[a-z0-9.-]+(:[0-9]+)?", self.base) and
                (parsed.scheme=="https" or parsed.hostname in ("localhost","127.0.0.1"))):
            raise ValueError("Use the configured HTTPS test origin or local development origin.")
        if not re.fullmatch(r"acw_test_[A-Za-z0-9_-]{43}",api_key):
            raise ValueError("Set ACW_API_KEY to a generated workspace key.")
        self.client = httpx.Client(base_url=self.base,headers={"Authorization":"Bearer "+api_key},
                                   trust_env=False,follow_redirects=False,timeout=10.0)

    def close(self):
        self.client.close()

    def create(self, reference, idempotency_key, kind="identity"):
        response=self.client.post("/v1/verifications",json={"reference":reference,"type":kind},
                                  headers={"Idempotency-Key":idempotency_key})
        response.raise_for_status()
        item=response.json()
        if item["test_only"] is not True:
            raise ValueError("Unexpected environment.")
        link=item.get("verification_url")
        if link is not None and not link.startswith(self.base+"/verify#vrf_"):
            raise ValueError("Unexpected hosted page.")
        return item

    def read(self,sid,review=False):
        if not re.fullmatch(r"vrf_[a-zA-Z0-9_-]{24}",sid):
            raise ValueError("Invalid session identifier.")
        res=self.client.get("/v1/verifications/"+sid+("/review" if review else ""))
        res.raise_for_status()
        return res.json()


if __name__=="__main__":
    client=IdentityClient(os.getenv("ACW_BASE_URL","http://127.0.0.1:8000"),os.environ["ACW_API_KEY"])
    try:
        # Keep this reference and key constant for retries of this single logical operation.
        opaque_id=secrets.token_hex(12)
        item=client.create("demo_"+opaque_id,opaque_id)
        print("Open this private single-session link in your browser. Avoid sharing the terminal.")
        print(item["verification_url"],flush=True)
        for _ in range(305):
            time.sleep(2)
            result=client.read(item["id"])
            if result["status"]!="pending":
                print("Verification test:",result["status"])
                if result["review_decision"]:
                    print("Current review:",client.read(item["id"],review=True)["decision"])
                break
        else:
            print("Polling timed out. Check the operator console.")
    finally:
        client.close()
