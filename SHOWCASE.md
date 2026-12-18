# ACW Identity customer demos with d-you

Open `/showcase` on the [d-you sandbox stack](eudi/DYOU.md). Use **EN** to switch from German to English before creating the QR. Share only the presentation tab during meetings. Use synthetic test IDs throughout.

| German | English | What the customer sees |
| --- | --- | --- |
| `/showcase#demo=bank` | `/showcase#demo=bank&lang=en` | Personal identity check for a bank application |
| `/showcase#demo=shop` | `/showcase#demo=shop&lang=en` | Checkout with a server-calculated 18+ decision |
| `/showcase#demo=supplier` | `/showcase#demo=supplier&lang=en` | Personal identity check followed by a simulated company mandate |
| `/showcase/setup` | `/showcase/setup#lang=en` | Phone setup and download links |

## Before the meeting

- **Presenting yourself** — Sign in to the operator console once. Open `/showcase` in the same browser for isolated demos. Your operator session unlocks the QR action automatically.
- **Letting a guest drive** — In the console select **Demo password → Create password**. Copy it privately before closing the window. Give your guest the gallery link and share the password separately. Never share the operator password. Each guest browser enters the demo password once, when starting its first wallet check.
- **Preparing a phone** — Send the public setup guide ahead of time. It covers [TestFlight](https://testflight.apple.com/join/a2Qxrr2C), [Google Play](https://play.google.com/store/apps/details?id=org.sprind.wallet.sandbox) and the [simulated ID](https://identity-docs.scrive.com/guides/providers/eudi-wallet/testing). Access to the app depends on the platform and sandbox operator. The [standard wallet](https://d-you.gov.de/) is separate.
- **Rehearsing** — The gallery, setup guide and browser-only simulations are public. Use the simulation button to rehearse without contacting the verifier. The standalone simulator installation supports rehearsals and the existing console simulator. Only the d-you stack enables the protected guest QR flows.

## Scan a fresh QR in any scenario

1. Choose a scenario and **Mit d-you prüfen · QR-Code**. If prompted, use the temporary demo password. Check the requested fields, then choose **QR-Code erstellen**.
2. On iPhone, scan using Camera in Photo mode and open a regular Safari tab. Avoid Code Scanner in Control Center. On a single device choose **Auf diesem Gerät öffnen** instead.
3. Choose **Auf diesem Gerät fortfahren → d-you öffnen**. Check A Complex World GmbH, the purpose and the requested test fields in the wallet. Approve only inside d-you and return to the same browser. The desktop updates automatically.
4. Use **Neu starten** to repeat or **Alle Demos** to switch scenarios. Each check needs a new scan. Keep the QR private and cancel unused requests. Closing a tab by itself leaves a link open until expiry.

The German identity registration requests first name, family name and birth date in all three scenarios. The real check always uses the existing signed sandbox PID, issuer trust, status and holder-binding checks. A failed or declined request cannot complete the wallet step. The presentation screen receives no names or birth dates. No real account, payment, contract or supplier record is created.

### Nordufer · Konto eröffnen

> „Die Wallet bestätigt die Identität. Über die Kontoeröffnung entscheidet die Bank separat.“

After **Testausweis bestätigt**, submit the fictional application. For an operator-led KYC review, open **Customer demos** from the console in the desired workspace and choose the bank example. This special bank path creates the usual workspace session and displays its reference for follow-up under **Sessions**. Normal [retention and access rules](README.md#data-handling-and-boundaries) and configured default-workspace webhooks apply. Opening the gallery directly or reloading it returns to isolated mode.

### Weitrot · Alter nachweisen

> „ACW prüft das Geburtsdatum des Testausweises. Der Shop erfährt nur, ob die Person mindestens 18 ist.“

Change the bottle quantity and scan the code. ACW derives the 18+ decision from the verified test birth date using the UTC calendar date. A negative decision blocks checkout. The current credential request includes identity data. A wallet-issued, age-only proof would require a separate registration and verifier profile. For a predictable negative example without a second test ID, use **Ohne App simulieren → Unter 18**.

### Werkraum · Lieferant werden

> „Der Testausweis bestätigt die Person. Im nächsten Schritt zeigen wir mit Beispieldaten, ob die Vollmacht für diesen Auftrag ausreicht.“

After scanning, choose the €10,000 sample mandate for the €24,000 order. Repeat with €50,000 to proceed. The wallet verifies the person only. The company, its link to this person and the mandate are fictional. There is no live business credential, KYB screening, registry query or signature.

## Access and lifecycle

One generated demo password is active across the installation for two hours. **Demo password → Revoke** ends guest access and cancels pending guest requests. Replacing the password also revokes the previous one. Restarting Identity invalidates the demo password, guest sessions and isolated checks. Admin access stays separate. Only a signed-in operator can issue a password.

Guest sessions use an opaque, Secure, HttpOnly cookie. The phone needs only its signed one-session link. Guest status and cancellation require the initiating browser. Isolated checks create no workspace records, API keys, claim cache entries, reviews or webhooks. ACW keeps the demo state and any age decision in memory until at most one minute past the ten-minute link expiry. Guest links expire sooner if the password ends. The wallet and verifier have their own data lifecycles.

Limits apply per installation, with ten failed password attempts per minute, 64 guest logins per password, 20 new checks per minute, 40 pending checks and at most five pending per browser session.

## Verification

Run the [browser journey](README.md#run-the-checks) for the operator simulator and the guide. On a **disposable local** d-you stack use `python -m tests.dyou_smoke <settings-file> <identity-port> <wallet-port> --guest shop` to issue a temporary password, start a QR in a separate guest browser, send an encrypted refusal and revoke access. This replaces any previous demo password on that stack. Also try `--guest bank`, `--guest supplier`, `--showcase` for the workspace bank path and `--webkit` for WebKit. Confirm the native app launch separately on a physical phone after deployment.
