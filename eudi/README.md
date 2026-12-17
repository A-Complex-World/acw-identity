# Optional EUDI sandbox stack

For the German identity demo, use the [d-you Docker Compose guide](DYOU.md). It includes a private PID trust service and the wallet route for an existing sandbox host. The external-validator stack remains available separately.

Use this separate stack for registered sandbox testing. The [local simulator](../DEPLOY.md) has no dependency on these services. This setup targets a single trusted Docker host with separate HTTPS origins. The example domains are placeholders. The app, verifier image and German sandbox have **not** been tested together with a real wallet.

| Service | Destination for the HTTPS edge | Role |
| --- | --- | --- |
| `identity` | `kyc-dev.d0mains.xyz` → 8000 | Operator, API, mobile verification and browser return |
| `wallet` | `wallet-dev.d0mains.xyz` → 8081 | Restricted Nginx proxy for wallet requests and responses |
| `verifier` | Private only, port 8080 | Reference endpoint for signing and validation |
| External trust validator | Operator-managed HTTPS endpoint ending in `/trust` | Checks PID issuer trust against approved sandbox material |

The [reference verifier](https://github.com/eu-digital-identity-wallet/eudi-srv-verifier-endpoint) image is pinned to the [published v0.12.0 digest](https://github.com/eu-digital-identity-wallet/eudi-srv-verifier-endpoint/pkgs/container/eudi-srv-verifier-endpoint). Its authors classify it as development software. The configuration targets their published environment settings. Confirm them against the running version before using the stack. Use synthetic PIDs only.

## Inputs

- Obtain the [access certificate and registration JWT](https://bmi.usercontent.opencode.de/eudi-wallet/developer-guide/rp/guide/presentation/registrar_certificate_usage/) for the approved test purpose, plus the private key used for the access certificate request. Keep the key and PKCS#12 files outside the repository. This example assumes an exportable P-256 test key. Keep non-exportable keys in their original hardware and use a verifier that supports that hardware.
- Configure a separate, restricted [trust validator](https://github.com/eu-digital-identity-wallet/eudi-srv-trust-validator) compatible with the endpoint's `/trust` protocol. Use the [current German sandbox PID provider list](https://trustlists-sandbox.eudihub.de/) and independently establish trust in its signing certificate. Check signatures, validity, list sequence/freshness, provider service status and revocation. The upstream trust validator documents a **missing signature check for LoTE lists**. If using that implementation, verify every list separately and feed it only authenticated, current material. Fail closed on missing trust. This stack deliberately has no default trust service.
- Obtain the validated **PID signing leaf** from the scheme or sandbox issuer, including verification against the trusted issuer hierarchy. The adapter additionally pins this leaf. A trust-list signer, provider CA and ACW's own leaf are all different inputs. Check rotation dates and repeat `--issuer-leaf` with the independently approved replacement during rollover.
- One named use (`acw_test`) is configured. Only exercise claim sets covered by registration. The helper derives EUDI_PROFILE from the registration's single German SD-JWT PID credential and its exact claim paths. Supported profiles are pid_name, identity and age_over_18. Use separate stacks for separate registrations. The check-jar command rejects requests whose paths differ from the registration.

## Prepare the private settings

From the repository root, use a separate Python environment. The helper runs offline. It checks the key pair, signing-leaf profile and validity, extracts the registration JWS and computes both certificate fingerprints.

```bash
python3 -m venv .venv-eudi
.venv-eudi/bin/python -m pip install -r eudi/requirements.txt
cd eudi
../.venv-eudi/bin/python -m unittest -v test_prepare.py
cd ..
```

### Check a German sandbox registration

For German Hub `rc-wrp+jwt` registrations, supply the two public issuing CA certificates with `--hub-ca-dir`. Obtain the [access CA](https://eudi-hub.gov.de/trust/sandbox-access-certificates.pem) and [registration CA](https://eudi-hub.gov.de/trust/sandbox-registration-certificates.pem) as single PEM files named `access.pem` and `registration.pem` in `.local/hub-ca/`. Confirm their SHA-256 fingerprints against the WRPAC and WRPRC issuance services in the [sandbox lists](https://trustlists-sandbox.eudihub.de/). The helper pins the two December 2026 CA fingerprints in `HUB_PINS`. Review list authenticity, issuer rotation and the registration signer name before changing these checks.

Run this without a verifier, PID or deployment. Use the exact registration filename. Choose `identity` for KYC with given name, family name and birthdate or `pid_name` for the separate name-only demo.

```bash
.venv-eudi/bin/python eudi/prepare.py \
  --access /private/rp/access.cer \
  --registration "/private/rp/kyc-registration.jwt" \
  --hub-ca-dir .local/hub-ca check-registration \
  --expect-profile identity --key /private/rp/access.key
```

This checks both direct CA signatures, the ES384 registration signature, dates, organisation ID and exact PID fields. The optional key check compares public keys. The [legal-person access certificate policy](https://www.etsi.org/deliver/etsi_ts/119400_119499/11941108/01.01.01_60/ts_11941108v010101p.pdf) supports electronic seals. The Hub check accepts content commitment on these pinned issuers' signing certificates. The PID signing leaf still requires digital signature when a key usage extension is present.

Check revocation separately using current signed CRLs and the registration status list. The offline check cannot establish current revocation status, PID trust or wallet compatibility. For legacy inputs without Hub verification, authenticate the registration independently.

### Build verifier settings

Replace the example paths and HTTPS origins before running the next command. Use the actual compatible trust service URL. The output must be a new directory outside the repository. The command accepts PEM or DER leaf certificates, a PEM private key, and either the single compact JWS or a JSON document with one top-level JWS string.

```bash
.venv-eudi/bin/python eudi/prepare.py \
  --access /private/rp/access.crt \
  --registration "/private/rp/kyc-registration.jwt" \
  --hub-ca-dir .local/hub-ca \
  --wallet https://wallet-dev.d0mains.xyz prepare \
  --expect-profile identity \
  --issuer-leaf /private/pid/approved-issuer-leaf.crt \
  --key /private/rp/access.key \
  --trust https://trust.example.org/trust \
  --app https://kyc-dev.d0mains.xyz \
  --out /private/acw-sandbox
```

The generated `sandbox.env` contains a new operator password, the keystore password and deployment settings. Supply it privately. On the host, place the generated `access.p12` at the absolute path specified by `ACW_P12_FILE` and restrict read access to the verifier process and its administrator. Adjust the host path and file ownership or ACL for the actual container UID. Keep only the encrypted .p12 in the bind mount. Do not mount the whole secrets directory. On rotation, keep your current operator password if existing test links need to remain valid.

The Java keystore uses alias `acw`. The [German profile](https://bmi.usercontent.opencode.de/eudi-wallet/developer-guide/rp/guide/presentation/registrar_certificate_usage/) requests the access leaf alone in `x5c`. The generated keystore uses a one-certificate chain with a CA-issued leaf. Upstream expects a certificate chain. If your build requires additional certificates or emits a multi-certificate `x5c`, check its compatibility with the sandbox before proceeding. Never change trust checks to make the example pass.

## Isolated deployment

Validate the Compose file locally without printing interpolated secrets.

```bash
docker compose --env-file /private/acw-sandbox/sandbox.env -f eudi/compose.yaml config --quiet
```

Use the repository as a Docker Compose source and select `eudi/compose.yaml`. The app uses the parent Dockerfile. Configure the environment variables at runtime and keep the private keystore on the deployment host. Configure [isolated deployments](https://docs.dokploy.com/docs/core/docker-compose/utilities), route just the two domains in the table, and enforce HTTPS. No container publishes host ports. The app and Nginx reach the private verifier over single-host HTTP. For a distributed or shared network, place the backend behind authenticated HTTPS and adapt both connections. Never add the verifier to a network shared with unrelated applications. Restrict its egress to the approved status, trust and other necessary services.

Disable access, request-body, query, header and redirect logging at the outer proxy and in monitoring. The reference verifier's Docker logs are suppressed because sensitive test data may appear in its output. Check that the private service can contact the trust validator, that the running verifier uses the intended certificate and that its cleanup behavior meets your test policy. The 15-minute cleanup setting is an age threshold, not an assurance of deletion at that exact time. No external service readiness is implied by the app's `/healthz`.

## Check before a wallet trial

1. Confirm the wallet origin blocks `/ui/`, `/utilities/`, diagnostics and docs. Only POST to the two wallet routes is allowed. Check the [verifier API contract](../VERIFIER.md), including support for the fragment-based return template.
2. With a disposable session, capture a signed request object from your test harness and save it temporarily to a private file. The optional helper checks a compact signed JAR. If the wallet negotiates encryption, use the decrypted signed object from an authorized test harness. Never log or commit it.

```bash
.venv-eudi/bin/python eudi/prepare.py \
  --access /private/rp/access.crt \
  --registration "/private/rp/kyc-registration.jwt" \
  --hub-ca-dir .local/hub-ca \
  --wallet https://wallet-dev.d0mains.xyz check-jar /private/rp/test-request.jwt
```

3. Confirm the signature, selected profile fields, exact `registration_cert` and leaf-only `x5c` match the [German request guidance](https://bmi.usercontent.opencode.de/eudi-wallet/developer-guide/rp/guide/presentation/pid_presentation/). Delete the test capture. Check the verifier version if these fields differ from the approved format. This helper inspects an outbound request. It does not authenticate incoming wallet presentations.
4. Use new sessions for the [positive and negative wallet tests](../VERIFIER.md#validation-checklist). In particular, verify that unavailable trust services, untrusted or expired issuer certificates and revoked credentials can never produce a successful state. Keep the demonstration on the simulator until these checks pass.
