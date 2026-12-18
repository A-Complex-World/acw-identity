# ACW Identity with the d-you sandbox

Use a synthetic German PID. This stack tests a wallet presentation and a manual KYC review. It does not check authority to represent a business or establish regulatory compliance. The existing Identity Dockerfile alone runs the simulator.

For customer meetings use [the showcase instructions](../SHOWCASE.md). The setup guide at `/showcase/setup` works without a login. Desktop demos default to scanning in the sandbox app. For the hosted flow choose **Camera & browser**. The identity service manages guest passwords in memory. No extra deployment secret is required.

## Dokploy handoff

Deploy a **Docker Compose** service from the repository root using [eudi/dyou.compose.yaml](dyou.compose.yaml). Keep `eudi/compose.yaml` alongside it because Compose extends those services. Use a single private Docker host, an isolated project and a fresh data volume. The verifier image is pinned to Linux amd64. Do not mount the simulator database concurrently or grant public access to the private services.

1. Prepare the bundle below or use an existing checked bundle. Transfer **only** the encrypted `access.p12` to the Docker host using a private channel. Set its owner to the verifier container's numeric UID 1002, GID 1001 and mode 0400. Use a restricted parent directory and confirm the container can read the mounted file. Keep the original PEM key on the operator's machine.
2. Import `sandbox.env` as private runtime settings. Change `ACW_P12_FILE` from the workstation path to the absolute server file path, e.g. `/etc/acw-identity/dyou/access.p12`. Check the pasted registration JWT is intact. The bundle generates a **new** `ACW_ADMIN_PASSWORD`. You may set it to the existing test operator password instead. Keep all secrets out of Git, build arguments, screenshots and logs.
3. Keep the two HTTPS origins below. Use [Dokploy domain routing](https://docs.dokploy.com/docs/core/domains) with **Strip Path off**. Keep the original Wallet sandbox route at the root on port 8765. Add just the more specific wallet path to the new service. Replace the old Identity root route at cutover so only one app handles it. Revert that route to the simulator to roll back.
4. Disable request bodies, request paths, query strings, cookies and response headers in proxy logs and observability tools. Limit access to testers. Allow the public wallet POST paths through any browser login challenge. Re-deploy the Compose service after changing routes.

| HTTPS host | Public path | Compose service | Port |
| --- | --- | --- | --- |
| kyc-dev.d0mains.xyz | `/` | identity | 8000 |
| wallet-dev.d0mains.xyz | `/wallet/` | wallet | 8081 |
| Private Docker network | none | verifier, trust | 8080 each |

Check that the verifier stays on the private network, including after any automatic network changes by Dokploy. Do not expose `/ui/`, `/utilities/`, `/trust`, `/pid` or `/ready`. The wallet proxy only forwards request-object retrieval and response submission. It strips incoming cookies and authorization headers. Port 8765 continues to serve the separate prototype.

## Optional bank application

The basic bank form uses the original three-field `ACW_REGISTRATION_JWS`. For the extended form create a **separate** Sandbox credential request and registration certificate for the German SD JWT VC (`urn:eudi:pid:de:1`). Use the [German PID mappings](https://preprod.pid-provider.bundesdruckerei.de/credential-claims) and the [official presentation example](https://bmi.usercontent.opencode.de/eudi-wallet/developer-guide/rp/guide/presentation/pid_presentation/). The request must describe a simulated bank application and the display of test details on the initiating screen. Enter one path per line.

```text
given_name
family_name
birthdate
address,street_address
address,postal_code
address,locality
address,country
nationalities
place_of_birth,locality
```

Check the additional certificate against the current access leaf and pinned sandbox CAs before configuring it.

```sh
python eudi/prepare.py --access /private/rp/access.cer \
  --registration /private/rp/bank.jwt --hub-ca-dir /private/hub-ca \
  check-registration --expect-profile bank
```

Add **only** `ACW_BANK_REGISTRATION_JWS` with the new compact JWT as a single line to the Compose runtime settings. Keep the existing registration and keystore. Redeploy the d-you Compose service so Identity and the private verifier both pick up the change. The optional profile uses the verifier's second intended use, `acw_bank`. Once enabled, `GET /showcase/access` includes `bank_full: true`. The app uses that flag to show an extra checkbox before creating the QR. The operator must verify the registration and scope separately. Removing the variable and redeploying restores the three-field form.

Both QR options work for **Antrag mit d-you ausfüllen**. A full request requires every registered field. Only a fresh, explicit basic request uses the old certificate. Ordinary KYC checks, age checks and supplier checks keep their existing request and never ask for the extra fields. See the [presenter guide](../SHOWCASE.md) for what appears on screen.

Keep `nationalities` as one line in both Hub registrations. The [German PID issuer](https://demo.pid-provider.bundesdruckerei.de/credential-claims) issues one actual nationality and a decoy. The [iOS request model](https://github.com/german-national-wallet/de-eudi-wallet-ios/blob/2532f549283d8868dbbc4968b88ca0b0a53984b5/Modules/feature-common/Sources/UI/Request/Model/RequestDataUIModel.swift#L380-L404) drops empty path segments when preparing the response. ACW uses [OpenID4VP claim sets](https://openid.net/specs/openid-4-verifiable-presentations-1_0.html#section-6.4.1) to request the first entry via `["nationalities", 0]`, with `["nationalities", null]` as an alternative if the wallet cannot match that index. Both alternatives require every other registered field.

An explicitly empty nationality array produces `sandbox_partial` only in the two isolated display demos, after cryptographic validation and all other field checks. The initiating tab can retrieve the other values once. The UI labels nationality as unshared and blocks bank submission. ACW never infers nationality from another field. An absent key, null, malformed entry or failed validation still prevents display. Workspace sessions, reviews, webhooks and age checks have no partial result.

## Optional test ID overview

The fourth demo at `/showcase#demo=overview` displays the 23 individual attributes advertised by the [German sandbox issuer](https://preprod.pid-provider.bundesdruckerei.de/.well-known/openid-credential-issuer) for `pid-sd-jwt_4`. The two grouping nodes are excluded. Check the [issuer's field descriptions](https://demo.pid-provider.bundesdruckerei.de/credential-claims) when changing versions. Use a dedicated test-only request that explicitly describes displaying the full contents on the initiating screen. Register the German PID with one path per line.

```text
family_name
birth_name
given_name
title
address,street_address
address,postal_code
address,locality
address,region
address,country
nationalities
birthdate
place_of_birth,locality
age_equal_or_over,12
age_equal_or_over,13
age_equal_or_over,14
age_equal_or_over,16
age_equal_or_over,18
age_equal_or_over,21
age_equal_or_over,65
issuing_authority
issuing_country
source_document_type
raw_eid_birth_date
```

Run the registration check above with the new file and `--expect-profile overview`. Add the compact JWT as `ACW_OVERVIEW_REGISTRATION_JWS` in the Compose environment. Keep the existing identity and bank settings. Redeploy the d-you Compose service and check for `"overview":true` at `/showcase/access`. Only the overview can select `acw_overview`. Never use the full request for checkout, onboarding or an ordinary identity check.

All 23 fields must be present. The empty nationality array case above is distinct from an issuer-supplied empty string, which can be valid for fields such as the doctoral degree. The original eID birth date can contain unknown month or day components. Age thresholds are display values. In particular, a negative 18+ result never satisfies an age check. Browser and direct requests log only a fixed failure category when validation fails. Keep the registration, QR, ID values and callback details out of logs.

On a disposable local stack, run the browser test with `--guest overview` and optionally `--direct`. Provide the JWT through the private settings file or an adjacent `overview.env`.

## Trial

- Check `https://kyc-dev.d0mains.xyz/healthz` shows `eudi_sandbox` and `test_only: true`. This checks the app and SQLite. Also confirm the private trust container is healthy and the verifier is running.
- Sign in and select **New session → Identity → Create session**. Use an opaque test reference. The desktop drawer displays a QR. Keep it private.
- On iPhone, use the **Camera app** in Photo mode and tap the link. Skip Code Scanner in Control Center. Its browser can have separate cookies from the browser d-you opens on return. Use a regular tab in your default browser. If you started in Code Scanner, you can rescan with Camera before tapping Continue.
- Tap **Continue on this phone → Open d-you**. Confirm the prompt only for the d-you sandbox app. If Safari reports an invalid address, dismiss the error and tap **Try the alternate d-you link**. Both links use the same one-time request. If the wallet already opened and fetched it, start a fresh session to retry. Use the same browser profile on return.
- In the d-you sandbox app check the ACW organisation, purpose, given name, family name and birthdate. Decline the first request. Verify the console shows **Declined**. Then use a fresh session to share the synthetic PID. Expect **Sandbox verified → Go to KYC review**. Claim values are available for five minutes. A successful presentation does not approve the case.
- If the wallet rejects the request, record only the step, UTC time, wallet version and error category. Never paste the QR, session URL, callback, JWT, PID, credentials or codes into a ticket. Check that the `/wallet/` route preserved its prefix and is reaching port 8081. A working root page on port 8765 does not test this route. Check the browser profile and cookie settings for return errors. Create a fresh session after a failure.

### Troubleshoot a wallet return

- **Browser session unavailable** means ACW could not match the return to the original browser session. Keep the cookie and response code checks enabled. Cancel the pending session, create a fresh one and use the Camera instructions above.
- **Check unsuccessful** is a terminal result. The private `identity` container logs a fixed check name after `EUDI verification failed at`. Match it to the trial time. The public page, API and webhooks do not expose the check name. Keep the verifier and trust service logs disabled.
- For `response_code` or `verifier_response`, check the return and private verifier connectivity. For `issuer_*`, check the signing certificate, issuer profile, validity and trust settings. For `status_*`, check the signed list reference, connectivity, revocation certificate, freshness and entry. For `credential_validation`, check the verifier's SD-JWT validation. Preserve the trust checks on every retry.
- Time checks distinguish `*_time_format` (missing or malformed dates), `*_expired`, `*_not_yet_valid` and `*_issued_at` (issuance before certificate validity or in the future). Verify the host clock before retrying. The older `issuer_validity` label grouped these failures together.

## Prepare a fresh bundle locally

Use the [Hub CA setup](README.md#check-a-german-sandbox-registration). Select the exact KYC registration file, since a name-only registration cannot authorize birthdate. The output must be a new directory outside the repository.

```bash
.venv/bin/python eudi/prepare.py \
  --access /private/rp/access.cer \
  --registration "/private/rp/kyc-registration.jwt" \
  --hub-ca-dir .local/hub-ca --wallet https://wallet-dev.d0mains.xyz \
  prepare --dyou --expect-profile identity --key /private/rp/private.key \
  --app https://kyc-dev.d0mains.xyz --out "$HOME/.config/acw-identity/dyou-sandbox"
```

Check access and registration revocation separately before the trial. Use `docker compose --env-file "$HOME/.config/acw-identity/dyou-sandbox/sandbox.env" -f eudi/dyou.compose.yaml config --quiet` to validate settings locally without exposing resolved secrets. The helper sets the private trust URL and leaves the legacy issuer pin empty. Do not use this bundle with the legacy Compose file.

## Trust boundaries and limitations

The dedicated d-you mode requires the German identity profile. The [private validator](trust/service.py) checks the signed [sandbox PID provider list](https://trustlists-sandbox.eudihub.de/) against the pinned list digest, signer certificate, German scheme, sequence 6, dates and separate test CA pins for issuance and revocation. This is a fixed sandbox snapshot. It has no explicit service-status field. The sandbox pins were compared with the public sandbox downloads. This does not establish production trust or validate the EU LOTL. Independently confirm the list signer with the operator before relying on it. The list is refreshed at most hourly, expires on 12 March 2027, and fails closed on rotation, expiration or a failed refresh. Review replacement pins and sequence before upgrading. Keep system clocks synchronized.

The trust container requires outbound HTTPS to the sandbox list, www1.d-trust.net, crl.d-trust.net, crl.pid-provider.bundesdruckerei.de and the sandbox PID provider. Only a single directly issued leaf is supported for each signing role. The validator checks issuer signatures, validity, key usage and signed CRLs. The expected issuer is `https://preprod.pid-provider.bundesdruckerei.de`. Status URLs must use HTTPS under pid-provider.bundesdruckerei.de. An unexpected host, certificate profile, CRL or token format fails verification. Confirm these assumptions with a physical wallet.

The [reference verifier v0.12.0 status client](https://github.com/eu-digital-identity-wallet/eudi-srv-verifier-endpoint/blob/v0.12.0/src/main/kotlin/eu/europa/ec/eudi/verifier/endpoint/adapter/out/tokenstatuslist/StatusListTokenValidator.kt) skips JWT signature verification. In this stack its network status fetch is disabled. The verifier calls the private trust service for certificate validation. Before releasing any claims, Identity separately requires a successful private check of the signed issuer JWT and a freshly retrieved, signed status list, including subject URI, validity, TTL when present, entry bounds and a zero status. Only the issuer JWT goes to this additional check. Disclosures and holder proof stay with Identity and the verifier. Identity also requires the verifier's validation endpoint to check the SD-JWT and holder binding against the original nonce and audience. Failure cannot fall back to the simulator. The original external-validator mode still requires its exact leaf pins.

The [German PID provider](https://preprod.pid-provider.bundesdruckerei.de/credential-claims) uses the signed `nbf` and `exp` bounds for the technical validity period. The [German changelog](https://bmi.usercontent.opencode.de/eudi-wallet/developer-guide/resources/changelog/) documents removal of `iat` for SD-JWT PIDs. A PID without `iat` must have `nbf`. The start of validity is rounded to Berlin midnight and does not establish a signing instant. Older PIDs with `iat` remain supported. Whenever present, `iat` must be within the signer's validity and no later than the current time. Signed status lists still require `iat`. Every token requires an unexpired `exp`, and any `nbf` must have been reached.

The trust service requests revalidation of the status list for each presentation and never reuses a previous result. Following [Token Status List §13.7](https://datatracker.ietf.org/doc/html/draft-ietf-oauth-status-list-22#section-13.7), `ttl` measures seconds from retrieval. An issuer can serve the same signed list after that interval. The service rejects a malformed or nonpositive `ttl`, a list held for its full TTL during validation, an expired `exp`, an invalid signature or a failed download. The private `status_freshness` label covers TTL failures.

## Local integration test

Use an isolated, disposable Compose project with a separate data volume, no webhook or external screening settings and loopback port mappings for identity and wallet only. Keep the HTTPS origins in the environment. The browser test intercepts its traffic locally and exercises real request signing, request replay rejection, an encrypted synthetic refusal and the return cookie. Use the generated test settings file and actual local port numbers.

```bash
python -m pip install -r requirements.txt -r eudi/requirements.txt playwright jwcrypto==1.6.4 zxing-cpp==3.2.2
python -m playwright install chromium
python -m unittest discover -s tests
(cd eudi && python -m unittest)
python -m tests.dyou_smoke /private/acw-sandbox/sandbox.env 18000 18081
```

To repeat the touch test in WebKit, run `python -m playwright install webkit` and append `--webkit` to the last command. The browser test checks both links and prevents native app launch. The offline trust tests generate synthetic issuers and signed status data. A real device and a current test PID are still needed to test d-you.

On Apple Silicon, the pinned AMD64 verifier runs under emulation. If repeated loopback runs hit the five-second verifier timeout, try a disposable local Compose override setting `JAVA_TOOL_OPTIONS: "-XX:ActiveProcessorCount=2 -Xint"` on the verifier. This allowed the full sequence to complete in the Mac test environment. Keep the override local. It changes JVM execution and leaves credential validation intact.
