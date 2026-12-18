# ACW Identity customer demos

Open `/showcase` on your ACW Identity host. With the standard local launcher, use [the local gallery](http://127.0.0.1:8000/showcase). The gallery opens in German. Select **EN** at the top to switch languages. Share just the presentation tab during a meeting.

| Start directly in German | Start directly in English | Customer decision |
| --- | --- | --- |
| `/showcase#demo=bank` | `/showcase#demo=bank&lang=en` | Can a bank send this application for KYC review? |
| `/showcase#demo=shop` | `/showcase#demo=shop&lang=en` | Does the buyer meet the shop's 18+ policy? |
| `/showcase#demo=supplier` | `/showcase#demo=supplier&lang=en` | Can this representative act on a €24,000 order? |

These links work without a login or wallet app. The fictional brands, people, mandates and orders run in the current tab. The simulations never create ACW sessions, call a registry, trigger webhooks, submit a real application or take payment. Use **Neu starten** to reset a scenario and **Alle Demos** to return to the gallery.

## A three-minute walkthrough

### 1. Nordufer · Konto eröffnen

> „Sie geben Vorname, Nachname und Geburtsdatum frei. Die Bank kann damit die Prüfung starten. Über die Kontoeröffnung entscheidet sie separat.“

Choose **Wallet simulieren**, show the three fields, then **Daten freigeben** and **Testantrag einreichen**. The result is **Antrag in Prüfung**. Restart and select **Ablehnen** to show what happens when the customer withholds consent.

### 2. Weitrot · Alter nachweisen

> „Der Shop möchte nur wissen, ob ich mindestens 18 bin. Mein Name und mein Geburtsdatum bleiben in der Wallet.“

Change the bottle quantity. Select **Wallet simulieren** and **Unter 18**, then **Altersnachweis teilen**. The shop receives **Nein** and blocks checkout. Retry with **18 oder älter** and show the single **Ja** response before placing the test order. This is a simulated age credential. No date of birth is collected or used to calculate age.

### 3. Werkraum · Lieferant werden

> „Für diesen Auftrag müssen wir zwei Dinge wissen. Welche Firma steht dahinter, und darf diese Person für 24.000 Euro handeln?“

Choose **Business Wallet simulieren**. Select **10.000,00 €** and **Nachweise teilen** to show an insufficient mandate. Retry with **50.000,00 €** and submit the test profile for review. The supplier stays the same. Only the representative's limit changes. Company identity and authority are simulated. No live business wallet, KYB screening or signature is involved.

## Bank demo with the d-you sandbox

1. Sign in to the operator console on the **EUDI sandbox** installation. Select a dedicated test workspace and open **Customer demos**. Keep the console private. This opens a separate tab with presenter controls for the selected workspace. Reopen it from the console after a reload or a workspace change.
2. Select **Konto eröffnen** → **Mit d-you testen** → **QR-Code erstellen**. Set the language before creating the QR. For a rehearsal, choose **Ohne App simulieren**. On a simulator installation the extra option opens the ACW simulator instead.
3. Use only a sandbox test ID. On iPhone, scan with the **Camera** app and open in a regular Safari tab. Avoid Code Scanner in Control Center. Tap **Auf diesem Gerät fortfahren** and **d-you öffnen**. Confirm the request from A Complex World GmbH in d-you and return to the original browser. The wallet app controls its own language.
4. The presentation tab updates automatically. After a successful check it shows **Testausweis bestätigt** and an opaque reference. Match the reference in **Sessions** for the separate KYC review. Keep the operator's data view off the shared screen. A successful check alone never opens an account.

The presenter action creates a real test session subject to the workspace quota and any configured default-workspace webhooks. It requests first name, last name and date of birth. Status polling on the presentation screen never reads the operator's claim details. Treat the QR as a private link for one intended tester. Cancel it before switching scenarios. Closing the tab alone leaves an unused request open until it expires after ten minutes. See [retention and access limits](README.md#data-handling-and-boundaries) for the operator data lifecycle.

## Verification

Run the [browser journey](README.md#run-the-checks) for both languages, accepted and blocked outcomes, private presentation and simulator handoff. On an isolated local d-you stack, add `--showcase` to `python -m tests.dyou_smoke <settings-file> <identity-port> <wallet-port>` to check the German QR and encrypted refusal. Use `--webkit` to exercise WebKit. The unmodified command checks the English operator path. A physical phone test is still needed to verify the app launch on the deployed host.
