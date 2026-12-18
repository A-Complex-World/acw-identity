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


def exercise_showcase(admin, url):
    # Even with an operator cookie, a shared link must stay entirely local.
    page = admin.context.new_page()
    requests = []
    page.on("request", lambda r: requests.append(r.url))
    page.goto(url + "/showcase")
    title = page.locator("#stage h1")

    def click(action):
        page.locator(f'[data-action="{action}"]').last.click()

    expect(page.locator("html")).to_have_attribute("lang", "de")
    expect(page.locator(".cover")).to_have_count(4)
    click("overview")
    expect(page.locator('[data-action="live"]')).to_have_count(0)
    click("simulate")
    click("decline")
    expect(page.locator(".pid-fields")).to_have_count(0)
    click("reset")
    click("simulate")
    click("share")
    expect(page.locator(".pid-result dd")).to_have_count(23)
    expect(page.locator(".threshold.no")).to_have_text("Nein")
    expect(page.locator(".empty-field")).to_have_text("Leer")
    click("privacy")
    expect(page.locator("body")).not_to_contain_text("Mustermann")
    click("en")
    expect(page.locator(".pid-result")).not_to_contain_text("Berlin")
    click("privacy")
    expect(page.locator(".pid-result")).to_contain_text("Berlin")
    expect(page.locator(".threshold.no")).to_have_text("No")
    click("reset")
    expect(page.locator("body")).not_to_contain_text("Berlin")
    click("de")
    click("home")
    click("bank")
    expect(page.locator('[data-action="live"]')).to_have_count(0)
    click("simulate")
    expect(page.locator("#evidence")).to_contain_text("Mustermann")
    click("decline")
    expect(title).to_have_text("Freigabe abgelehnt")
    expect(page.locator("body")).not_to_contain_text("Mustermann")
    click("reset")
    click("simulate")
    click("share")
    expect(title).to_have_text("Ihr Kontoantrag")
    expect(page.locator(".application-fields dd bdi")).to_have_text([
        "Erika","Mustermann","12.08.1983","Köln","Deutschland","Musterweg 14, 10115 Berlin, Deutschland"])
    expect(page.locator(".card-holder bdi")).to_have_text("Erika Mustermann")
    page.get_by_role("button", name="Tinte").click()
    expect(page.locator(".debit.ink")).to_be_visible()
    click("privacy")
    expect(page.locator("body")).not_to_contain_text("Mustermann")
    expect(page.locator("body")).not_to_contain_text("Musterweg")
    click("en")
    expect(page.locator("body")).not_to_contain_text("Mustermann")
    click("privacy")
    expect(page.locator(".application-fields")).to_contain_text("12 Aug 1983")
    expect(page.locator(".application-fields")).to_contain_text("Berlin, Germany")
    expect(page.locator(".debit.ink")).to_be_visible()
    click("de")
    click("finish")
    expect(title).to_have_text("Antrag in Prüfung")
    expect(page.locator("body")).not_to_contain_text("Mustermann")
    click("reset")
    page.clock.install()
    click("simulate")
    click("share")
    page.clock.fast_forward(121000)
    expect(title).to_have_text("Testdaten gelöscht")
    expect(page.locator("body")).not_to_contain_text("Musterweg")
    expect(page.locator('[data-action="finish"]')).to_have_count(0)
    click("home")
    click("en")
    expect(page.locator("html")).to_have_attribute("lang", "en")
    click("shop")
    click("more")
    click("simulate")
    page.keyboard.press("Escape")
    expect(page.locator(".summary")).to_contain_text("37.80")
    click("simulate")
    page.locator("dialog label").last.click()
    expect(page.locator("#evidence dt")).to_have_text("18 or older")
    expect(page.locator("#evidence dd")).to_have_text("No")
    click("share")
    expect(title).to_have_text("Age requirement not met")
    expect(page.locator('[data-action="finish"]')).to_have_count(0)
    click("reset")
    click("simulate")
    click("share")
    expect(page.locator(".received dd")).to_have_text("Yes")
    click("finish")
    expect(title).to_have_text("Order received")
    click("home")
    page.set_viewport_size({"width":375,"height":812})
    click("overview")
    click("simulate")
    click("share")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    page.clock.fast_forward(121000)
    expect(page.locator(".pid-result")).to_have_count(0)
    expect(title).to_have_text("Test details cleared")
    click("home")
    click("supplier")
    click("simulate")
    page.locator("dialog label").last.click()
    expect(page.locator("#evidence")).to_contain_text("10,000.00")
    assert page.evaluate("document.querySelector('dialog').scrollWidth <= window.innerWidth")
    click("share")
    expect(title).to_have_text("Mandate limit exceeded")
    expect(page.locator('[data-action="finish"]')).to_have_count(0)
    click("de")
    expect(title).to_have_text("Vollmacht reicht nicht aus")
    click("reset")
    click("simulate")
    click("share")
    expect(page.locator(".received")).to_contain_text("50.000,00")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    click("finish")
    expect(title).to_have_text("Lieferantenprofil eingereicht")
    page.close()
    assert all(r in (url + "/showcase", url + "/showcase/access") or r.startswith(url + "/static/") for r in requests)

    guide = admin.context.new_page()
    guide.set_viewport_size({"width":375,"height":812})
    guide.goto(url + "/showcase/setup")
    expect(guide.locator("h1")).to_have_text("d-you einrichten.")
    expect(guide.locator('a[href^="https://testflight.apple.com/join/"]')).to_be_visible()
    expect(guide.locator('a[href^="https://play.google.com/store/apps/"]')).to_be_visible()
    assert guide.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    guide.locator("button[lang=en]").click()
    expect(guide.locator("h1")).to_have_text("Set up d-you.")
    expect(guide.locator(".primary")).to_have_attribute("href", "/showcase#lang=en")
    guide.close()

    with admin.expect_popup() as popup:
        admin.locator("#showcase").click()
    page = popup.value
    title = page.locator("#stage h1")
    click("bank")
    assert "workspace" not in page.url
    click("live")
    click("create")
    with page.expect_popup() as popup:
        page.locator("dialog a").click()
    holder = popup.value
    expect(holder.locator("#heading")).to_have_text("Identität bestätigen")
    holder.get_by_role("button", name="Testdaten teilen").click()
    expect(holder.locator("#outcome")).to_have_text("Simulation abgeschlossen")
    holder.close()
    page.bring_to_front()
    expect(title).to_have_text("Simulation abgeschlossen", timeout=12000)
    expect(page.locator(".reference")).to_contain_text("demo-bank-")
    expect(page.locator("body")).not_to_contain_text("Mustermann")
    expect(page.locator("dialog a")).to_have_count(0)
    click("reset")
    click("en")
    click("live")
    click("create")
    expect(page.locator("dialog a")).to_be_visible()
    assert page.locator("dialog a").get_attribute("href").startswith(url + "/verify#")
    click("close")
    expect(title).to_have_text("Check cancelled")
    page.close()
    print("Bilingual customer demos and operator handoff passed.")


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
        admin.get_by_role("button", name="Close", exact=True).click()
        exercise_showcase(admin, url)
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
