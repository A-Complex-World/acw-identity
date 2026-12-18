# ACW Identity

For the German identity demo, use the [d-you Docker Compose guide](eudi/DYOU.md). It includes a private PID trust service and the wallet route for an existing sandbox host. The external-validator stack remains available separately.

ACW Identity is a development application for testing customer onboarding with a wallet. A developer creates a session, a tester chooses what to share, and an operator reviews the result. The application distinguishes a simulated outcome, a sandbox credential check and a human review decision.

**Use only synthetic test data.** There is no production provider. This code cannot authorize live customer onboarding.

## Customer demos

Open `/showcase` for four German demos with an English switch. On the [d-you stack](eudi/DYOU.md), enabled scenarios support scanning directly inside d-you Sandbox or with the phone camera and browser. The [test ID overview](eudi/DYOU.md#optional-test-id-overview) has its own registration for 23 attributes. Direct scans are isolated in-person demos. For the workspace bank review choose **Verify identity only → Camera & browser** from the console’s **Customer demos** shortcut. Sign in as an operator or create a two-hour guest password under **Demo password** in the console. The public setup guide at `/showcase/setup` includes the iOS and Android sandbox links. Browser-only rehearsals remain available without signing in.

The [bank demo](SHOWCASE.md#nordufer--konto-eröffnen) can also fill in a fictional application and show a personalised debit card preview. Use **Verify identity only** to keep test details off the presentation screen. An [additional bank registration](eudi/DYOU.md#optional-bank-application) enables address, nationalities and place of birth. This only changes the isolated application demo. The [presenter guide](SHOWCASE.md) covers guest access, data visibility and rehearsals.

## Start on your computer

Extract into a private folder and run the following command there on macOS or Linux. Use a running Docker Desktop with Compose v2 or a Python 3.12 installation. The first run downloads dependencies.

```bash
bash Start.command
```

Open [the console](http://127.0.0.1:8000) and enter the generated operator password shown in the terminal. The launcher stores it at `.local/operator-password` and uses only the simulator.

1. Choose **New session**. Keep the generated test reference and **Identity**, then choose **Create session**.
2. Choose **Open link**. In the new tab, select **Share test data**. This sends a fixed synthetic example. There is no wallet or third-party call.
3. Return to the console. The status changes to **Simulated**. Click **Go to KYC review**. For a test approval, mark all four checks reviewed, select standard risk and save the test decision. Try a flagged review in a second session.
4. Create an **Age 18+** check. This requests just a boolean. Try declining, cancelling and repeating a closed link.
5. Under **API keys**, generate a key for the active workspace. Store it privately. Use **API reference** to try your own integration.

Use Control-C for Python or `bash Start.command --stop` for Docker. [DEPLOY.md](DEPLOY.md) covers startup, storage, common errors and how to deploy to your own infrastructure.

## Developer handoff

| Area | Entry point |
| --- | --- |
| App | Python 3.12, FastAPI, SQLite, plain JavaScript and CSS. Start via `main:app` with exactly one worker. |
| Self-hosted simulator | Root Dockerfile, internal port 8000, persistent volume at `/data`. Example public origin `https://kyc-dev.d0mains.xyz` in [.env.example](.env.example). |
| Server integration | [Working Python example](examples/onboarding.py), [OpenAPI document](openapi.json) and the running service's `/openapi.json`. |
| Review and screening | [REVIEW.md](REVIEW.md) describes the operator checklist and optional, explicitly confirmed OpenSanctions call. |
| Signed webhooks | [HOOKS.md](HOOKS.md) gives the payload, signature check and retry limits for the default workspace. |
| EUDI sandbox | [VERIFIER.md](VERIFIER.md) covers the OpenID4VP adapter. [eudi/README.md](eudi/README.md) covers the optional verifier stack, trust service and offline certificate tooling. |

The root Compose file binds only to localhost. For staging use the Dockerfile or the separate sandbox stack. The hostname is an example, with no DNS or CI/CD changes included. Use a dedicated test host with HTTPS and restrict access to your testers.

## API contract

Supply `Authorization: Bearer <workspace key>` from a backend. Keep the key and result API out of client-side code. Do not mix an API key with the operator workspace header. Set `ACW_API_KEY` privately and optionally set `ACW_BASE_URL` to an HTTPS instance. Run the example from the project root using an environment with the runtime requirements installed.

```bash
python3 examples/onboarding.py
```

| Request | Behavior |
| --- | --- |
| `POST /v1/verifications` | Send `{"reference":"demo_001","type":"identity"}` or use `age_over_18` or `pid_name` when enabled. Optional `Idempotency-Key` keeps retries from creating duplicate sessions. |
| `GET /v1/verifications/{id}` | Poll every few seconds until the status changes from `pending`. For successful tests only, read `result.claims` while available. |
| `GET /v1/verifications?limit=200&offset=0` | Page through the workspace, newest first. List results omit all claim values. |
| `POST /v1/verifications/{id}/cancel` | Send `{}` to cancel an open session. |
| `GET /v1/verifications/{id}/review` | Read the identity case, screening and operator history. Only the interactive operator can submit a decision. |

Use an opaque 1–80 character reference containing letters, digits or `._:-`. Never insert names, email addresses, identification numbers or other personal data. Session creation returns a private ten-minute `verification_url`. Forward the complete link to the intended tester using your application. The fragment must survive the handoff. The page removes it from the visible URL. Reopen the original link if needed. No arbitrary callback URLs are accepted.

Every result is explicitly `test_only`. Terminal verification states are `simulated`, `sandbox_verified`, `declined`, `expired`, `cancelled` and `failed`. Only the configured EUDI adapter can return `sandbox_verified`. A separate `review_decision` is available for successful identity checks with values `needs_review`, `approved` or `rejected`. A test approval has no production effect.

## Data handling and boundaries

- One installation has one operator account and one relying party. Workspaces isolate API keys and session data for internal test clients. Anyone with the operator password can manage all workspaces. Rotating a key immediately invalidates the old key for future requests.
- SQLite keeps session metadata, reviews and opaque references for seven days. It also stores workspace names, hashed API keys and queued webhook metadata. A reference may be reused. An idempotency key is scoped to its workspace during retention. A different payload with the same key returns HTTP 409.
- Claim values are available in process memory for at most five minutes through the API. A restart loses them and cancels open wallet transactions. Operator sessions expire after eight hours or on restart. The external verifier, client, backups, logs and screening service have independent data lifetimes. Confirm their configurations separately.
- The demo permits 100 concurrent open sessions and 5,000 new checks per workspace per rolling day. The console shows the latest 200. One worker and one writable local volume are required. The health endpoint tests the app and SQLite only.
- The sandbox adapter implements the German PID SD-JWT profile. Hosted checks pass a page to the phone and return to the original browser. The isolated d-you showcase also accepts direct scans, where the desktop polls for the result. The verifier checks signatures and holder binding. The dedicated d-you stack also verifies issuer trust and signed status data through its private validator. ACW enforces the selected trust profile and requested fields. Live interoperability still needs a registered test wallet, actual certificates, verifier and trusted validator.
- This build has no production trust configuration, document/video fallback, ongoing monitoring, KYB registry integration, billing, SSO or individual reviewer accounts. Before use with real people, get independent security and privacy reviews, define the regulated party's legal basis and evidence policy, and validate the approved identification and compliance process. Keep test results isolated from production decisions.

## Run the checks

Create a clean development environment with Python 3.12. All default tests run locally with temporary data and mocked external providers.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt -r eudi/requirements.txt
python -m unittest discover -s tests -v
(cd eudi && python -m unittest -v)
```

An optional browser journey starts its own disposable simulator and exercises the console, mobile holder view, review and bilingual customer demos. Use an environment with access to the matching browser binary.

```bash
python -m pip install playwright
python -m playwright install chromium
python tests/browser_smoke.py
```

The Python tests cover HTTP access control, workspace separation, replay and expiry, API key rotation, review constraints, webhook delivery, synthetic wallet callback binding, verifier API failure paths, and synthetic certificate handling. Local tests do not establish wallet interoperability or compliance. See [the wallet trial checklist](eudi/README.md#check-before-a-wallet-trial) before enabling the external profile.
