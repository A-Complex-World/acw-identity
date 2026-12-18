"""Loopback-only exercise for an isolated d-you Compose stack, using a synthetic refusal."""
import argparse
import base64
from io import BytesIO
import json
import os
from pathlib import Path
import secrets
from urllib.parse import parse_qs, urlsplit

import httpx
from cryptography import x509
from jwcrypto import jwe, jwk
from PIL import Image
from playwright.sync_api import sync_playwright, expect
import zxingcpp

from eudi.prepare import fingerprint, objects, verify_jar


def run(settings, app_port, wallet_port, *, test_response=None, expected="declined",
        webkit=False, showcase=False, guest=None, underage=False, direct=False):
    showcase = bool(showcase or guest or direct)
    origin = settings["ACW_BASE_URL"]
    wallet = settings["EUDI_WALLET_ORIGIN"]
    # Preserve HTTPS browser cookie and origin semantics, but route only to local ports.
    def local(port, path, **kwargs):
        assert path.startswith("/") and not path.startswith("//")
        return httpx.request(url=f"http://127.0.0.1:{port}"+path, trust_env=False,
                             follow_redirects=False, timeout=20, **kwargs)

    def intercept(route):
        req = route.request
        if not req.url.startswith(origin+"/"):
            return route.abort()
        headers = {k:v for k,v in req.all_headers().items()
                   if k in ("content-type", "cookie", "origin", "x-workspace-id", "idempotency-key")}
        # WebKit intercepts before it attaches cookies. Use this page's
        # URL-scoped cookie jar for the local proxy in that case.
        if webkit and "cookie" not in headers:
            cookies = req.frame.page.context.cookies(req.url)
            if cookies:
                headers["cookie"] = "; ".join(c["name"] + "=" + c["value"] for c in cookies)
        headers["host"] = urlsplit(origin).netloc
        reply = local(app_port, req.url[len(origin):], method=req.method, headers=headers, content=req.post_data_buffer)
        if reply.status_code >= 400 and req.url.startswith(origin+"/flow/choose"):
            print("Local wallet launch returned HTTP", reply.status_code)
        route.fulfill(status=reply.status_code, headers=dict(reply.headers), body=reply.content)

    health = local(app_port, "/healthz", method="GET").json()
    assert health == {"ok":True,"test_only":True,"provider":"eudi_sandbox"}
    for path in ("/ui/presentations", "/utilities/validations/sdJwtVc", "/trust", "/wallet/public-keys.json"):
        assert local(wallet_port, path, method="POST").status_code == 404

    with sync_playwright() as pw:
        if webkit:
            browser = pw.webkit.launch()
        else:
            browser = pw.chromium.launch(executable_path=os.getenv("ACW_TEST_CHROMIUM"),
                                         args=["--host-resolver-rules=MAP * ~NOTFOUND"])
        admin = browser.new_page(viewport={"width":1360,"height":920}, service_workers="block")
        admin.route("**/*", intercept)
        admin.goto(origin)
        admin.locator("#password").fill(settings["ACW_ADMIN_PASSWORD"])
        admin.get_by_role("button", name="Sign in").click()
        if guest:
            operator = admin
            operator.locator("#demo-password").click()
            operator.locator('[data-action="issue-demo"]').click()
            operator.locator('[data-action="reveal"]').click()
            password = operator.locator("#secret").text_content()
            operator.get_by_role("button", name="Done", exact=True).click()
            admin = browser.new_page(viewport={"width":1280,"height":800}, service_workers="block")
            admin.route("**/*", intercept)
            admin.goto(origin + "/showcase")
            filling = guest in ("prefill","prefill_full")
            scene = "bank" if filling else guest
            action = "prefill" if filling else "live"
            admin.locator(f'[data-action="{scene}"]').click()
            admin.locator(f'[data-action="{action}"]').click()
            expect(admin.locator("#qr")).to_have_count(0)
            admin.locator("#pass").fill(password)
            admin.locator("#unlock button").click()
            if filling and local(app_port,"/showcase/access",method="GET",
                                 headers={"host":urlsplit(origin).netloc}).json().get("bank_full"):
                expect(admin.locator("#extended")).to_be_checked()
                if guest=="prefill":
                    admin.locator("#extended").uncheck()
            elif guest=="prefill_full":
                raise AssertionError("The local stack needs the extended bank registration.")
        elif showcase:
            expect(admin.locator("#showcase")).to_be_visible()
            admin.goto(origin + admin.locator("#showcase").get_attribute("href"))
            for action in ("bank", "live"):
                admin.locator(f'[data-action="{action}"]').click()
        if showcase:
            expect(admin.locator('[data-action="direct"]')).to_have_attribute("aria-pressed", "true")
            if guest and not direct:
                # Switching methods must retire the original QR before the
                # browser link is created. Keep the two requests independent.
                admin.locator('[data-action="create"]').click()
                expect(admin.locator("#qr.direct")).to_be_visible()
                with admin.expect_response(origin + "/showcase/cancel") as cancelled:
                    admin.locator('[data-action="switch"]').click()
                assert cancelled.value.json()["status"] == "cancelled"
                expect(admin.locator("#qr")).to_have_count(0)
                expect(admin.locator('[data-action="camera"]')).to_have_attribute("aria-pressed", "true")
            elif not direct:
                admin.locator('[data-action="camera"]').click()
            admin.locator('[data-action="create"]').click()
            qr = admin.locator("#qr")
            handoff = admin.locator("dialog a")
        else:
            admin.get_by_role("button", name="New session").click()
            expect(admin.locator('#new-session input[name="type"]')).to_have_count(1)
            admin.get_by_role("button", name="Create session").click()
            qr = admin.locator("#phone-qr")
            handoff = admin.get_by_role("link", name="Open link")
        expect(qr).to_be_visible()
        link = zxingcpp.read_barcode(Image.open(BytesIO(qr.screenshot()))).text
        if direct:
            deep = urlsplit(link)
            assert deep.scheme == "openid4vp" and not deep.fragment
            expect(handoff).to_have_count(0)
            print("Decoded direct OpenID4VP QR without a phone browser.")
        else:
            prefix = "/verify?lang=de#" if showcase else "/verify#"
            assert link.startswith(origin + prefix) and link == handoff.get_attribute("href")
            print("Decoded desktop QR and confirmed hosted handoff.")
            phone = browser.new_page(viewport={"width":390,"height":844}, service_workers="block",
                                     is_mobile=True, has_touch=True)
            phone.route("**/*", intercept)
            phone.goto(link)
            expect(phone.locator("#heading")).to_have_text("Identität bestätigen" if showcase else "Confirm your identity")
            assert phone.url == origin+"/verify"
            expect(phone.locator("#fields")).to_contain_text("Geburtsdatum" if showcase else "Date of birth")
            if guest=="overview":
                expect(phone.locator("#fields")).to_contain_text("Doktorgrad")
                expect(phone.locator("#fields")).to_contain_text("65 oder älter")
            if guest=="prefill_full":
                expect(phone.locator("#fields")).to_contain_text("Staatsangehörigkeit")
                expect(phone.locator("#fields")).to_contain_text("Geburtsort")
                expect(phone.locator("#fields")).to_contain_text("Straße und Hausnummer")
            expect(phone.locator("#note")).to_contain_text("Kamera-App" if showcase else "Camera app")
            assert phone.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            proceed = "Auf diesem Gerät fortfahren" if showcase else "Continue on this phone"
            phone.get_by_role("button", name=proceed).tap()
            expect(phone.locator("#wallet")).to_be_visible(timeout=12000)
            primary = phone.get_by_role("link", name="d-you öffnen" if showcase else "Open d-you", exact=True)
            deep = urlsplit(primary.get_attribute("href"))
            assert deep.scheme == "openid4vp"
            alternate = phone.locator("#alternate")
            expect(alternate).to_be_hidden()
            # An automated browser cannot launch the iPhone app. Observe the tap
            # without sending the private URL to a desktop protocol handler.
            primary.evaluate("el => el.addEventListener('click', e => e.preventDefault())")
            primary.tap()
            expect(alternate).to_be_visible()
            assert urlsplit(alternate.get_attribute("href")) == deep._replace(scheme="haip-vp")
        query = parse_qs(deep.query)
        assert query["client_id"] == ["x509_hash:"+settings["ACW_ACCESS_HASH"]]
        uri, = query["request_uri"]
        assert uri.startswith(wallet+"/wallet/request.jwt/") and query["request_uri_method"] == ["post"]
        path = urlsplit(uri).path
        nonce = secrets.token_urlsafe(24)
        request = dict(method="POST", data={"wallet_nonce":nonce}, headers={"Accept":"application/oauth-authz-req+jwt"})
        reply = local(wallet_port, path, **request)
        assert reply.status_code == 200, reply.status_code
        jar = reply.text
        head, body = objects(jar)
        access = x509.load_der_x509_certificate(base64.b64decode(head["x5c"][0]))
        assert fingerprint(access) == settings["ACW_ACCESS_HASH"]
        registration = {"overview":"ACW_OVERVIEW_REGISTRATION_JWS",
                        "prefill_full":"ACW_BANK_REGISTRATION_JWS"}.get(guest,"ACW_REGISTRATION_JWS")
        verify_jar(jar, access, settings[registration], wallet)
        assert body["wallet_nonce"] == nonce
        assert local(wallet_port, path, **request).status_code in (400,404)
        print("ACW request signature, registration, wallet nonce and one-time retrieval passed.")
        public, = body["client_metadata"]["jwks"]["keys"]
        protected = {"alg":"ECDH-ES","enc":"A128GCM","kid":public["kid"]}
        payload = test_response(body) if test_response else {"error":"access_denied"}
        response = jwe.JWE(json.dumps({"state":body["state"], **payload}).encode(),
                           protected=json.dumps(protected))
        response.add_recipient(jwk.JWK(**public))
        reply = local(wallet_port, urlsplit(body["response_uri"]).path, method="POST",
                      data={"response":response.serialize(compact=True)})
        if expected == "untrusted":
            assert reply.status_code == 400, reply.status_code
            print("Isolated test issuer rejected by sandbox trust policy.")
            browser.close()
            return
        assert reply.status_code == 200, reply.status_code
        if direct:
            assert not reply.content or "redirect_uri" not in reply.json()
        else:
            redirect = reply.json()["redirect_uri"]
            assert redirect.startswith(origin+"/return#")
            # A scanner's isolated browser and the default browser do not share
            # the initial cookie. This return must not consume the response.
            other = browser.new_page(service_workers="block")
            other.route("**/*", intercept)
            other.goto(redirect)
            expect(other.locator("#outcome")).to_have_text("Browser session unavailable")
            expect(other.locator("#message")).to_contain_text("Camera app")
            expect(other.locator("#retry")).to_be_hidden()
            other.close()
            phone.goto(redirect)
        outcome, label = {"declined":("Request declined","Declined"),
                          "verified":("Wallet test complete","Sandbox verified"),
                          "partial":("Some details were shared","Incomplete"),
                          "failed":("Check unsuccessful","Failed")}[expected]
        if showcase:
            heading = {"verified":"Testausweis bestätigt", "declined":"Freigabe abgelehnt",
                       "partial":"Daten teilweise übermittelt",
                       "failed":"Prüfung fehlgeschlagen"}[expected]
            outcome = "Wallet-Test abgeschlossen" if expected == "verified" else heading
        if not direct:
            expect(phone.locator("#outcome")).to_have_text(outcome,timeout=30000)
        if showcase:
            if expected == "verified" and guest == "shop":
                heading = "Altersgrenze nicht erreicht" if underage else "Alter bestätigt"
            if expected in ("verified","partial") and guest in ("prefill","prefill_full"):
                heading = "Ihr Kontoantrag"
                admin.bring_to_front()
            if expected in ("verified","partial") and guest=="overview":
                heading = "Ihr Testausweis"
                admin.bring_to_front()
            expect(admin.locator("#stage h1")).to_have_text(heading, timeout=12000)
            if heading == "Ihr Testausweis":
                fields = admin.locator(".pid-result dd")
                expect(fields).to_have_count(23)
                if fields.first.text_content().startswith("••"):
                    admin.locator('[data-action="privacy"]').click()
                expect(admin.locator(".pid-fields .empty-field")).to_have_count(1)
                expect(admin.locator(".pid-fields .threshold.no")).to_have_text("Nein")
                expect(admin.locator(".pid-fields")).to_contain_text("04103")
                expect(admin.locator(".pid-fields")).to_contain_text("Müller")
                nationality = admin.locator(".pid-fields dl > div").filter(has_text="Staatsangehörigkeit")
                expect(nationality.locator("dd")).to_have_text("Nicht übermittelt" if expected=="partial" else "DE")
                if expected=="partial":
                    expect(admin.locator(".pid-heading")).to_contain_text("22 von 23")
                    admin.locator('[data-action="en"]').click()
                    expect(admin.locator(".not-shared")).to_have_text("Not shared")
                    admin.locator('[data-action="de"]').click()
                admin.locator('[data-action="privacy"]').click()
                expect(admin.locator(".pid-result")).not_to_contain_text("Müller")
            else:
                expect(admin.locator(".pid-result")).to_have_count(0)
            if heading == "Ihr Kontoantrag":
                if admin.locator(".card-holder bdi").text_content().startswith("••"):
                    admin.locator('[data-action="privacy"]').click()
                fields = admin.locator(".application-fields dd bdi")
                expect(fields).to_have_count(6 if guest=="prefill_full" else 3)
                expect(fields.first).not_to_have_text("••••••••")
                if guest=="prefill_full":
                    country = "Nicht übermittelt" if expected=="partial" else "Deutschland, Frankreich"
                    expect(fields).to_have_text(["Ada","Müller","28.11.1994","Bonn",country,
                                                 "Musterweg 1, 04103 Leipzig, Deutschland"])
                    if expected=="partial":
                        expect(admin.locator('[data-action="finish"]')).to_have_count(0)
                        expect(admin.locator(".not-shared + svg")).to_have_count(0)
                expect(admin.locator(".card-holder bdi")).to_have_text(" ".join(fields.all_text_contents()[:2]))
                admin.locator('[data-action="privacy"]').click()
                expect(fields.first).to_have_text("••••••••")
            else:
                expect(admin.locator(".application-fields")).to_have_count(0)
            expect(admin.locator("body")).not_to_contain_text("Mustermann")
            expect(admin.locator(".reference")).to_have_count(int(expected == "verified" and not guest and not direct))
            expect(handoff).to_have_count(0)
            if expected=="partial":
                expect(admin.locator("#stage")).not_to_contain_text("Nicht übermittelt")
                admin.locator('#stage [data-action="reset"]').click()
                expect(admin.locator(".pid-result,.application-fields")).to_have_count(0)
            if guest and expected == "verified":
                if guest == "overview":
                    admin.locator('.pid-result [data-action="reset"]').click()
                    expect(admin.locator(".pid-result")).to_have_count(0)
                elif guest == "supplier":
                    admin.locator("#mandate").select_option("1")
                    admin.locator('[data-action="mandate"]').click()
                    expect(admin.locator("#stage h1")).to_have_text("Vollmacht reicht nicht aus")
                elif guest == "shop" and underage:
                    expect(admin.locator('[data-action="finish"]')).to_have_count(0)
                else:
                    admin.locator('[data-action="finish"]').click()
                    expect(admin.locator("#stage h1")).to_have_text(
                        "Bestellung eingegangen" if guest == "shop" else "Antrag in Prüfung")
            if guest:
                if not direct:
                    admin.set_viewport_size({"width":390,"height":844})
                    admin.locator('#bar [data-action="reset"]').click()
                    admin.locator(f'[data-action="{action}"]').click()
                    expect(admin.locator('[data-action="camera"]')).to_have_attribute("aria-pressed", "true")
                    admin.locator('[data-action="create"]').click()
                    expect(admin.locator("dialog a.primary")).to_be_visible()
                    expect(admin.locator("#qr")).to_be_hidden()
                    admin.locator(".other-phone summary").click()
                    expect(admin.locator("#qr")).to_be_visible()
                    admin.locator(".cancel-check").click()
                    expect(admin.locator("#stage h1")).to_have_text("Prüfung abgebrochen")
                operator.locator("#demo-password").click()
                operator.locator('[data-action="revoke-demo"]').click()
                expect(operator.locator("#modal")).not_to_be_visible()
        else:
            expect(admin.locator("#detail .badge")).to_have_text(label,timeout=12000)
            if expected == "verified":
                expect(admin.locator("#claims-data")).to_contain_text("Mustermann")
                expect(admin.locator("#review-panel")).to_contain_text("Needs review")
            else:
                expect(admin.locator("#claims-data")).to_have_count(0)
        expect(qr).to_have_count(0)
        screen = "showcase" if showcase else "console"
        path = "direct scan" if direct else "same-browser callback"
        print(f"Encrypted response ({expected}), {path} and {screen} refresh passed.")
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("settings", type=Path)
    parser.add_argument("app_port", type=int)
    parser.add_argument("wallet_port", type=int)
    parser.add_argument("--webkit", action="store_true", help="Run the same handoff in Playwright WebKit")
    parser.add_argument("--direct", action="store_true", help="Scan directly in the isolated d-you showcase")
    parser.add_argument("--showcase", action="store_true", help="Start a bank demo from Customer demos")
    parser.add_argument("--guest", choices=["bank","shop","supplier","prefill","prefill_full","overview"],
                        help="Issue a demo password and test a separate guest browser on this disposable stack")
    args = parser.parse_args()
    settings = dict(line.split("=",1) for line in args.settings.read_text().splitlines() if "=" in line)
    profile = {"prefill_full":"bank","overview":"overview"}.get(args.guest)
    if profile:
        key = f"ACW_{profile.upper()}_REGISTRATION_JWS"
        extra = args.settings.with_name(profile+".env")
        if not settings.get(key) and extra.exists():
            for line in extra.read_text().splitlines():
                if line.startswith(key+"="):
                    settings[key] = line.split("=",1)[1]
        if not settings.get(key):
            parser.error(f"Provide {key} in the settings file or an adjacent {extra.name}")
    run(settings, args.app_port, args.wallet_port, webkit=args.webkit, showcase=args.showcase, guest=args.guest, direct=args.direct)
