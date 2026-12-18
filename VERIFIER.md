# Connecting the German EUDI sandbox

For the German identity demo, use the [d-you Docker Compose guide](eudi/DYOU.md). It includes a private PID trust service and the wallet route for an existing sandbox host. The external-validator stack remains available separately.

The default simulator works without EUDI registration. The second provider connects to a separately operated [EU reference verifier endpoint](https://github.com/eu-digital-identity-wallet/eudi-srv-verifier-endpoint) for **synthetic test PIDs**. The EU reference implementation is developmental software. Neither this integration nor its tests establish production compliance, wallet certification, or suitability for regulated identification.

## Before enabling the external-validator provider

1. Register the exact intended use and requested attributes in the [German sandbox](https://bmi.usercontent.opencode.de/eudi-wallet/developer-guide/rp/onboarding/rp_highlevel_onboarding/). Obtain the access certificate and corresponding private key, the registration certificate for the intended use, and a test wallet with a test PID. The [certificate guide](https://bmi.usercontent.opencode.de/eudi-wallet/developer-guide/rp/guide/presentation/registrar_certificate_usage/) explains their different roles. ELSTER credentials have no place in this application.
2. Follow [the optional verifier setup](eudi/README.md) to run a private verifier. Configure ES256 request signing, the access certificate chain, registration certificate, HTTPS wallet origin, issuer classification, status checks and a trust validator using the German sandbox trust material. **The upstream verifier can trust all issuers by default.** Do not use that default. Keep the keystore and passphrases outside the image and the ACW app. Expose only the verifier paths needed by wallets under `/wallet/`. Keep its `/ui/`, `/utilities/`, diagnostics and logs private.
3. Obtain the expected sandbox PID issuer signing certificate from an independently trusted source. The adapter additionally pins the exact DER fingerprint of the **issuer signing leaf**, distinct from ACW's own access certificate and from a trust-list CA. Never learn a pin by trusting an arbitrary incoming presentation. If only a CA is available, wait for a validated issuer leaf before turning this on. Add the next validated fingerprint before rotation and remove the old one when appropriate.
4. Use a separate test deployment for this provider. Configure the runtime environment below, restart it, and perform the checks at the end of this guide. Keep the local Compose service on the simulator. Every workspace on this instance uses the same RP identity and verifier policy. Do not onboard third-party relying parties under ACW's credentials.

## ACW runtime settings

Keep the admin credentials, data directory and other settings from [deployment](DEPLOY.md). The settings below show what the ACW **container** must see. With [the optional stack](eudi/README.md), Compose supplies several of them automatically. In particular set `ACW_ACCESS_HASH` to the bare hash, because Compose adds the `x509_hash:` prefix. Values in angle brackets are placeholders.

```dotenv
ACW_PROVIDER=eudi_sandbox
ACW_BASE_URL=https://kyc-dev.d0mains.xyz
EUDI_VERIFIER_URL=http://verifier:8080
EUDI_WALLET_ORIGIN=https://wallet-dev.d0mains.xyz
EUDI_CLIENT_ID=x509_hash:<base64url-sha256-of-ACW-access-certificate>
EUDI_PROFILE=identity
EUDI_INTENDED_USE_ID=acw_test
EUDI_ISSUER_CERT_SHA256=<64-hex-digits-of-PID-signing-leaf>
```

- `EUDI_VERIFIER_URL` is the private backend origin. Use verified HTTPS across networks. Plain HTTP is for a trusted isolated network with a single-label Docker service name or 127.0.0.1. Set `EUDI_VERIFIER_TOKEN` only if a private gateway enforces a bearer token. No redirects, base paths or URL credentials.
- `EUDI_WALLET_ORIGIN` is the exact public HTTPS origin of the verifier. Its generated request URI must match `/wallet/request.jwt/<id>`. The ACW origin receives the browser return.
- `EUDI_INTENDED_USE_ID` must match a configured verifier intended use. If age checks have a separate registration, set `EUDI_AGE_INTENDED_USE_ID` to that verifier entry. Only test checks covered by registration.
- `EUDI_ISSUER_CERT_SHA256` accepts comma-separated SHA‑256 hex digests. `EUDI_PID_VCT` defaults to `urn:eudi:pid:de:1`. Change it only for compatible test credentials with a matching verifier classification and claim schema.

For two separate PEM files, these commands print the access certificate client ID and issuer fingerprint respectively. They do not use private keys.

```bash
set -eo pipefail
hash=$(openssl x509 -in acw-access.pem -outform DER | openssl dgst -sha256 -binary | openssl base64 -A | tr '+/' '-_' | tr -d '=')
printf 'x509_hash:%s\n' "$hash"
openssl x509 -in pid-issuer-leaf.pem -outform DER | openssl dgst -sha256 -r | cut -d' ' -f1
```

## Verification contract

| Check | Requested SD-JWT paths | Result after validation |
| --- | --- | --- |
| Identity | `given_name`, `family_name`, `birthdate` | `given_name`, `family_name`, `birth_date` |
| PID name | `given_name`, `family_name` | `given_name`, `family_name` |
| Age 18+ | `age_equal_or_over["18"]` only | `age_over_18: true` only when the disclosed value is a JSON boolean true |

The adapter targets compact `dc+sd-jwt` credentials with an ES256 issuer signature and an `x5c` chain. It does not process mdoc, JSON-serialized presentations or other credentials. See the [German PID reference](https://bmi.usercontent.opencode.de/eudi-wallet/developer-guide/resources/pid_reference/).

- ACW sends the verifier a fresh nonce and a DCQL query via `POST /ui/presentations`, selecting HAIP, by-reference request retrieval with POST, and encrypted `direct_post.jwt`. For hosted checks the app sends its server-generated return template with the literal `{RESPONSE_CODE}` placeholder.
- Open the hosted check in the phone's normal browser. The external-validator stack uses an `eu-eaap://` link for the [same-device flow](https://bmi.usercontent.opencode.de/eudi-wallet/developer-guide/rp/flows/vp-redirect-same/). The dedicated d-you stack offers `openid4vp://` and an alternate `haip-vp://` link for the same request, matching the [d-you iOS URL schemes](https://github.com/german-national-wallet/de-eudi-wallet-ios/blob/2532f549283d8868dbbc4968b88ca0b0a53984b5/Wallet/Wallet.plist). The wallet fetches the signed request and posts the encrypted response to the verifier. It opens ACW's HTTPS return URL with a code in the fragment. Return to the same browser profile. Test that the wallet and verifier preserve this fragment.
- ACW retrieves the response from `GET /ui/presentations/{transactionId}?response_code=…`. A submission still in progress returns `PresentationNotSubmitted`. An unsupported or invalid response cannot produce success. All workspace checks retain the browser-bound return.
- The isolated d-you showcase can also start a [cross-device QR](https://bmi.usercontent.opencode.de/eudi-wallet/developer-guide/rp/flows/vp-redirect-cross/). ACW omits the return template and encodes the OpenID4VP authorization request in the QR. The [iOS scanner](https://github.com/german-national-wallet/de-eudi-wallet-ios/blob/2532f549283d8868dbbc4968b88ca0b0a53984b5/Modules/feature-common/Sources/UI/Scanner/ScannerViewModel.swift) recognizes the scheme. Only the initiating operator or guest browser can poll the demo. ACW holds the verifier transaction ID and nonce in memory and requests the result without a response code. The wallet holder cannot be bound to the desktop browser, so direct mode is restricted to supervised synthetic demos. It cannot create a workspace result or authorize onboarding. Cancellation, switching, guest revocation and the three-minute local deadline prevent later responses from changing the ACW outcome. The separate verifier has its own cleanup interval.
- The verifier handles request signing, decryption, challenge and audience checks, cryptographic holder binding, issuer validation, trust, and credential status. ACW restricts the allowed issuer leaf and calls the verifier's **validation** endpoint `POST /utilities/validations/sdJwtVc` with the original nonce before selecting fields. Only a successful validated response matching the expected credential type, dates and requested fields can become `sandbox_verified`. No local decoding of an unverified credential provides result claims.
- The ACW adapter does not persist or log raw tokens. The **separate verifier** can retain presentations, log tokens and include response codes in request paths. Configure short expiry and cleanup, suppress request/query/body and verbose application logs, and test deletion on every service and proxy. Use only synthetic data.

## Validation checklist

Run `python3 -m unittest -v tests.test_verifier` from the repository root. Tests use a local HTTP stub with deliberately synthetic payloads. They exercise wire formats, redirects, callback validation, nonces, issuer restrictions, refusal and field filtering. They do not exercise verifier cryptography.

Before any demonstration with a wallet, confirm the installed verifier matches the [upstream API](https://github.com/eu-digital-identity-wallet/eudi-srv-verifier-endpoint/blob/main/src/main/resources/public/openapi.json). Run a positive synthetic identity check, a true and false age check, cancellation and timeout. Confirm invalid issuer, trust service failure, revoked PID, mismatched response code, replay and a different returning browser cannot result in acceptance. Check that the signed request includes the registered intended use, and ensure the verifier rejects credentials when its trust checks are unavailable. These live tests require a configured backend and sandbox credentials.

## Organisation credential demo

Set `EUDI_PROFILE=pid_name` in the sandbox Compose environment for a registration covering given and family names only. Explicitly send `"type":"pid_name"` to POST /v1/verifications. Omitting type defaults to identity and returns 422 in this mode. The console selects the enabled check automatically. Only given_name and family_name are requested and returned. This flow cannot open a KYC review, invoke screening or establish authority to represent a business.

The simulator offers all three checks. Existing sandbox deployments default to legacy (identity and age checks). Set EUDI_PROFILE to identity or age_over_18 to restrict those deployments to one check. The operator must independently verify the registration scope and purpose. The app does not authenticate or infer permissions from the registration JWT.

Before a phone trial, [check the signed registration](eudi/README.md#check-a-german-sandbox-registration), configure the trusted PID signing leaf and trust validator, and inspect a signed request for exactly the two approved paths. Use a synthetic test PID.
