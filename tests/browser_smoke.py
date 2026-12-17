"""Optional, self-contained Playwright journey on a disposable IPv4 loopback server."""
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
import time

import httpx
from playwright.sync_api import sync_playwright, expect


def run(url, password):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("ACW_TEST_CHROMIUM"))
        errors = []
        ctx = browser.new_context(viewport={"width":1360,"height":920})
        ctx.on("weberror", lambda exc: errors.append(str(exc.error)))
        admin = ctx.new_page()
        admin.goto(url)
        admin.locator("#password").fill(password)
        admin.get_by_role("button", name="Sign in").click()
        admin.get_by_role("button", name="New session").click()
        admin.locator("#reference").fill("demo_001")
        admin.get_by_role("button", name="Create session").click()
        with admin.expect_popup() as popup:
            admin.get_by_role("link", name="Open link").click()
        holder = popup.value
        holder.set_viewport_size({"width":390,"height":820})
        expect(holder.locator("#heading")).to_have_text("Confirm your identity")
        expect(holder.locator("#fields")).to_contain_text("Mustermann")
        assert holder.evaluate("document.body.scrollWidth <= window.innerWidth")
        holder.get_by_role("button", name="Share test data").click()
        expect(holder.locator("#outcome")).to_have_text("Simulation complete")
        holder.close()
        admin.bring_to_front()
        expect(admin.locator("#claims-data")).to_contain_text("Mustermann", timeout=12000)
        admin.get_by_role("button", name="Go to KYC review").click()
        for field in ("purpose","ownership","pep","sanctions"):
            admin.locator(f'#review-panel select[name="{field}"]').select_option("complete")
        admin.locator('#review-panel select[name="risk"]').select_option("standard")
        admin.locator('#review-panel select[name="decision"]').select_option("approved")
        admin.get_by_role("button", name="Approve test case").click()
        expect(admin.locator(".rv-badge")).to_have_text("Test approved")
        admin.get_by_role("button", name="Close", exact=True).click()
        expect(admin.locator("#rows")).to_contain_text("Test approved")
        admin.get_by_role("button", name="New session").click()
        admin.locator("input[value=age_over_18]").check()
        admin.get_by_role("button", name="Create session").click()
        with admin.expect_popup() as popup:
            admin.get_by_role("link", name="Open link").click()
        holder = popup.value
        expect(holder.locator("#fields")).to_contain_text("18 or older")
        expect(holder.locator("#fields")).not_to_contain_text("Mustermann")
        holder.get_by_role("button", name="Decline").click()
        expect(holder.locator("#outcome")).to_have_text("Request declined")
        holder.close()
        admin.bring_to_front()
        expect(admin.locator("#detail .badge")).to_have_text("Declined", timeout=12000)
        browser.close()
        if errors:
            raise RuntimeError(f"Browser reported {len(errors)} script errors")
        print("Browser journey passed.")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as data:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            port = sock.getsockname()[1]
        url = f"http://127.0.0.1:{port}"
        password = secrets.token_urlsafe(36)
        env = dict(os.environ, ACW_ADMIN_PASSWORD=password, ACW_BASE_URL=url,
                   ACW_DATA_DIR=data, ACW_PROVIDER="simulator", ACW_OPENSANCTIONS_TEST_KEY="",
                   ACW_WEBHOOK_URL="", ACW_WEBHOOK_SECRET="")
        process = subprocess.Popen([sys.executable,"-m","uvicorn","main:app","--no-access-log",
                                    "--host","127.0.0.1","--port",str(port),"--no-proxy-headers"],
                                    cwd=Path(__file__).resolve().parents[1],env=env)
        try:
            for _ in range(100):
                if process.poll() is not None:
                    raise RuntimeError("Could not start test server.")
                try:
                    if httpx.get(url+"/healthz",trust_env=False).status_code == 200:
                        break
                except httpx.HTTPError:
                    pass
                time.sleep(0.1)
            else:
                raise RuntimeError("Readiness timed out.")
            run(url,password)
        finally:
            process.terminate()
            process.wait(10)
