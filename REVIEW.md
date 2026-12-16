# Test case review

This workflow lets an operator rehearse an individual KYC decision using synthetic records. All decisions concern a test case. They leave the verification session’s status unchanged and have no customer access, compliance or onboarding effect.

## Try a review

1. Run an **Identity** test and complete it in the simulator or sandbox wallet.
2. Open that session in the console and scroll to **KYC review**. The four checks cover sanctions, politically exposed person (PEP) status, beneficial ownership and business purpose. Mark each reviewed or flagged based on the test scenario.
3. Choose a risk level and save a draft with **Needs review**, or choose a final decision. **Test approved** requires all four checks reviewed, standard risk, unexpired test attributes, no previous flags or elevated risk, and an external result without a candidate if configured. **Test rejected** closes the case. A flagged case can stay under review or be rejected. Start a new test to rehearse a different outcome.
4. Open **Review history** to inspect saved actions. The operator is shared across this development instance. There is no individual reviewer attribution or dual approval.

The app never requests screening or reviews for age-only checks. Test attributes expire after five minutes or a process restart. Unfinished cases can still be recorded or rejected when the attributes expire. A new session is required for approval.

## Optional OpenSanctions integration

External requests are disabled by default. To rehearse the hosted integration, configure a restricted testing account key in the server’s runtime environment using `ACW_OPENSANCTIONS_TEST_KEY`, then restart the app. Confirm that the account permits testing and check charges before using it. The local launcher keeps this integration disabled.

When enabled, the operator must explicitly confirm that the values are synthetic and choose **Run external screening**. This sends the first name, last name and birth date to [OpenSanctions](https://www.opensanctions.org/docs/api/authentication/) over HTTPS. This is a real hosted API request that can incur a charge. Never use real credentials or customer records as subject data. No activity runs in the background.

The [matching request](https://www.opensanctions.org/docs/api/request/) uses the `default` collection and topics `sanction`, `sanction.linked`, `role.pep` and `role.rca`. The demo considers up to five top candidates at a 0.7 matching threshold. A [candidate](https://www.opensanctions.org/docs/api/response/) requires review. A result below the threshold is only a signal for the test. It cannot establish the absence of risk. The operator must still complete the manual review. Thresholds, data sources and risk policy would need separate validation for any real use.

Each case allows one screening request. A possible match, an incomplete or malformed response, a provider outage or an interrupted request blocks approval. Start a new test for another attempt. The app stores the outcome only. It discards the raw response, scores and candidate details. Changing the environment key cannot clear a recorded screening failure.

## API and storage

- `GET /v1/verifications/{id}/review` returns the case for a workspace-scoped bearer key or a signed-in operator. It includes `test_only`, `decision`, `revision`, `latest`, `history`, `screening`, `screening_enabled`, `evidence_available` and `flagged`. No case exists until the identity outcome is `simulated` or `sandbox_verified`.
- `POST /v1/verifications/{id}/review` and `POST /v1/verifications/{id}/review/screen` are operator-console actions. They require a signed-in cookie, a matching origin, the workspace header and the current revision. An API key cannot make a decision or trigger a charge. Reload the case after a conflict.
- Reviews are append-only for the lifetime of the parent session. SQLite records the timestamp, coded decisions, checklist and screening outcomes. The app accepts no free text in review fields. The history expires with the parent session after seven days. This development log is neither tamper-proof storage nor a regulated evidence archive. Webhooks only track verification state. Read the review API separately for test decisions.

Run `python3 -m unittest -v tests.test_review` to exercise review rules, workspace restrictions and mock provider results without contacting a screening service.
