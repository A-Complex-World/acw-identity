# ACW Identity customer demos with d-you

Open `/showcase` on the [d-you sandbox stack](eudi/DYOU.md). Use **EN** to switch from German to English before creating the QR. Share only the presentation tab during meetings. Use synthetic test IDs throughout.

| German | English | What the customer sees |
| --- | --- | --- |
| `/showcase#demo=bank` | `/showcase#demo=bank&lang=en` | Prefilled bank application with a personalised demo card, or a private identity check |
| `/showcase#demo=shop` | `/showcase#demo=shop&lang=en` | Checkout with a server-calculated 18+ decision |
| `/showcase#demo=supplier` | `/showcase#demo=supplier&lang=en` | Personal identity check followed by a simulated company mandate |
| `/showcase#demo=overview` | `/showcase#demo=overview&lang=en` | All 23 fields of the German sandbox PID on the initiating screen |
| `/showcase/setup` | `/showcase/setup#lang=en` | Phone setup and download links |

## Before the meeting

- **Presenting yourself** — Sign in to the operator console once. Open `/showcase` in the same browser for isolated demos. Your operator session unlocks the QR action automatically.
- **Letting a guest drive** — In the console select **Demo password → Create password**. Copy it privately before closing the window. Give your guest the gallery link and share the password separately. Never share the operator password. Each guest browser enters the demo password once, when starting its first wallet check.
- **Preparing a phone** — Send the public setup guide ahead of time. It covers [TestFlight](https://testflight.apple.com/join/a2Qxrr2C), [Google Play](https://play.google.com/store/apps/details?id=org.sprind.wallet.sandbox) and the [simulated ID](https://identity-docs.scrive.com/guides/providers/eudi-wallet/testing). Access to the app depends on the platform and sandbox operator. The [standard wallet](https://d-you.gov.de/) is separate.
- **Rehearsing** — The gallery, setup guide and browser-only simulations are public. Use the simulation button to rehearse without contacting the verifier. The standalone simulator installation supports rehearsals and the existing console simulator. Only the d-you stack enables the protected guest QR flows.

## Scan a fresh QR in any scenario

Open the demo in a browser on your Mac or PC and keep d-you Sandbox on your phone. For banking, choose **Antrag mit d-you ausfüllen** to show your details or **Nur Identität prüfen** to keep them hidden. In the shop and supplier demos choose **Mit d-you prüfen · QR-Code**. If prompted, use the temporary demo password. Check the requested fields. Use one of the following options.

- **d-you Scanner** is the desktop default. Select **QR-Code erstellen**. Open the scanner inside d-you Sandbox and scan the code from the computer. Check A Complex World GmbH, the purpose and the test fields. Approve only inside d-you. The computer displays the result automatically. ACW accepts the direct result for up to three minutes.
- **Kamera & Browser** opens the hosted verification. If the in-app scanner cannot read the code, choose **Zu Kamera & Browser wechseln**, then **QR-Code erstellen**. Scan the fresh QR with the phone's Camera app. On iPhone, use Camera in Photo mode and a regular Safari tab. Avoid Code Scanner in Control Center.
- **On the same phone** the browser option is preselected. Choose **Prüfung starten → Auf diesem Gerät öffnen**. In the new tab choose **Auf diesem Gerät fortfahren → d-you öffnen**. Check the requester and fields in the wallet. Return in the same browser and switch back to the demo tab.

Switching methods cancels the previous check in ACW. Always scan the newest code. Keep the QR private and cancel unused requests. Closing a tab by itself leaves a link open until expiry. Use **Neu starten** to repeat or **Alle Demos** to switch scenarios.

Direct scanning is for supervised sandbox trials only. It cannot bind the desktop browser to the wallet holder and a forwarded QR could be used by another tester. Only scan codes you just requested in person. Every direct scan is isolated, even if launched through the operator console.

The standard request asks for first name, family name and birth date. The extended bank application and test ID overview use separate registrations. Wallet requests use the signed sandbox PID, issuer trust, status and holder-binding checks. A failed or declined request cannot complete the wallet step. Only the explicit prefill and overview options display wallet details on the presentation screen. No real account, payment, contract or supplier record is created.

### ACW Identity · Ausweis ansehen

Open **Ausweis ansehen → Mit d-you prüfen**. Only use synthetic data in person and check who can see the screen. The application displays the 23 fields from the verified test ID immediately after approval. Empty strings are labelled **Leer**. A negative age threshold displays **Nein**. The seven age results come from the ID and are independent of checkout.

If the wallet returns an empty nationality list, the overview shows **22 von 23 Feldern übermittelt** and marks nationality **Nicht übermittelt**. The other fields must still pass validation. The overview never substitutes fictional values. This demo leaves no entry under **Sessions** in the operator console.

Use **Daten verbergen** to mask all values, **Daten anzeigen** to reveal them and **Anzeige löschen** to clear the page. Displayed values clear automatically after two minutes. If the [overview registration](eudi/DYOU.md#optional-test-id-overview) is absent, only the clearly labelled rehearsal with sample data is available.

### Nordufer · Konto eröffnen

> „Die Wallet bestätigt die Identität. Über die Kontoeröffnung entscheidet die Bank separat.“

Choose **Antrag mit d-you ausfüllen** to show the approved test data in the application and the name on a fictional debit card. With the [additional registration](eudi/DYOU.md#optional-bank-application), leave the checkbox on for home address, nationality and place of birth. Clear it for the original three fields. If the wallet lacks required data, restart with the checkbox off. The app never substitutes sample values for missing wallet data.

Try a different card colour, hide the values with **Daten verbergen**, or select **Testantrag einreichen**. An empty nationality list leaves the extended application incomplete. You can review the other fields and restart, but submission is blocked. Submission only changes the local demo. The form clears after two minutes or on submission, restart or leaving the demo. Switching tabs masks the details. Use **Daten anzeigen** to reveal them again. **Ohne App simulieren** rehearses the full form with fixed fictional data.

Choose **Nur Identität prüfen** to keep names and dates hidden. After **Testausweis bestätigt**, submit the fictional application. For an operator-led KYC review, open **Customer demos** from the console in the desired workspace and choose **Nur Identität prüfen → Kamera & Browser**. This special bank path creates the usual workspace session and displays its reference for follow-up under **Sessions**. Normal [retention and access rules](README.md#data-handling-and-boundaries) and configured default-workspace webhooks apply. Opening the gallery directly or reloading it returns to isolated mode.

### Weitrot · Alter nachweisen

> „ACW prüft das Geburtsdatum des Testausweises. Der Shop erfährt nur, ob die Person mindestens 18 ist.“

Change the bottle quantity and scan the code. ACW derives the 18+ decision from the verified test birth date using the UTC calendar date. A negative decision blocks checkout. The current credential request includes identity data. A wallet-issued, age-only proof would require a separate registration and verifier profile. For a predictable negative example without a second test ID, use **Ohne App simulieren → Unter 18**.

### Werkraum · Lieferant werden

> „Der Testausweis bestätigt die Person. Im nächsten Schritt zeigen wir mit Beispieldaten, ob die Vollmacht für diesen Auftrag ausreicht.“

After scanning, choose the €10,000 sample mandate for the €24,000 order. Repeat with €50,000 to proceed. The wallet verifies the person only. The company, its link to this person and the mandate are fictional. There is no live business credential, KYB screening, registry query or signature.

## Access and lifecycle

One generated demo password is active across the installation for two hours. **Demo password → Revoke** ends guest access and cancels pending guest requests. Replacing the password also revokes the previous one. Restarting Identity invalidates the demo password, guest sessions and isolated checks. Admin access stays separate. Only a signed-in operator can issue a password.

Guest sessions use an opaque, Secure, HttpOnly cookie. Guest status and cancellation require the initiating browser. Isolated checks create no workspace records, API keys, reviews or webhooks. ACW keeps the demo state and any age decision in memory until cleanup about one minute after expiry. Direct scans expire after three minutes and hosted links after ten minutes. Guest links expire sooner if the password ends. The wallet and verifier have their own data lifecycles.

The bank prefill and test ID overview keep verified fields in memory for one pickup within 60 seconds of verification. Pickup requires both the initiating session and its creation nonce. The server removes the fields on pickup, expiry or revocation. No field values appear in public phone responses, status messages, URLs or browser storage. Only run this with synthetic data in person. Anyone viewing the presentation screen sees the shared details. Revoking a guest password cannot erase information already shown on a guest's device.

Limits apply per installation, with ten failed password attempts per minute, 64 guest logins per password, 20 new checks per minute, 40 pending checks and at most five pending per browser session.

## Verification

Run the [browser journey](README.md#run-the-checks) for the operator simulator and the guide. On a **disposable local** d-you stack use `python -m tests.dyou_smoke <settings-file> <identity-port> <wallet-port> --guest shop` to issue a temporary password, start a QR in a separate guest browser, send an encrypted refusal and revoke access. This replaces any previous demo password on that stack. Append `--direct` for the d-you scanner QR, with no hosted browser or return code. Without it, the guest test switches to the hosted flow and also checks the mobile option.

Use `--guest prefill` for basic bank details or `--guest prefill_full` for the extended request. For the latter, supply the additional registration in the settings file or an adjacent `bank.env`. The test checks the signed request against the expected certificate and its exact claim paths. Also try `--guest bank` for the private check, `--guest supplier`, `--showcase` for the workspace bank path and `--webkit` for WebKit. Confirm the native app launch separately on a physical phone after deployment.
