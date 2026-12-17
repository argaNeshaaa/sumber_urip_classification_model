# Telegram dual-mode acceptance — 17 December 2026

Status: live dual mode deployed; A–C accepted from operator-provided terminal output and screenshots, D operator-reported PASS, E final runtime PASS, website smoke pending. This is a redacted transcription of evidence supplied in the project conversation, not an independently captured machine log or formal data-owner sign-off.

## Release and regression

- Feature head `ff4a20305256f138b9995ffd5eb0cd025a3e03e2`; merged [PR #5](https://github.com/argaNeshaaa/sumber_urip_classification_model/pull/5) at `15dd0e70e99ba9c907fd5277d6ecfc6168d96464`.
- Baseline 70/70 (1.872 s); routing 72/72 (1.268 s); authorization 80/80 (1.415 s); context 91/91 (1.496 s); security 103/103 (1.544 s).
- Security subset 12/12 (0.072 s); Telegram subset 39/39 (0.208 s).
- Post-merge 103/103 (1.416 s), no failures reported. Simulated HTTP clients and temporary quota databases, not a penetration test.
- Production 8001 backend, Gemini enabled; mock 8003 mock, Gemini disabled, both v0.7.0 and healthy at deployment.
- Distinct credentials verified against /predict-intent: live→8001 200, live→8003 401, mock→8001 401, mock→8003 200 (4/4).
- Operator terminal shows dual-mode startup, one matching adapter PID, one general and one live allowlisted account, BR03/umum scope, existing quota DB. /id and /start screenshots show live account recognition.
- No production AI runtime or Docker changes in PR #5.

## Live acceptance

Reference timestamp UTC: 2026-12-17T11:46:30.773587+00:00. FS catalog 446 active products. One active physical product used for reference tests, BR03, umum. Raw product identifiers, names, prices, quantities and discount rates omitted from this public summary.

| Case | Result | Evidence basis |
|---|---|---|
| A catalog | PASS | Direct FS GET catalog |
| A price | PASS | HTTP 200, backend, ready, backend_price_api; 1/1 fact parity |
| A stock | PASS | HTTP 200, backend, ready, backend_stock_api; 2/2 fact parity |
| A discount | PASS | HTTP 200, backend, ready, backend_discount_api; 4/4 fact parity |
| B price, stock, discount | 3/3 PASS | Telegram screenshots matched A reference values |
| B exact name and partial name | 2/2 PASS | Exact product resolved; partial name returned two candidates |
| C clarification, selection, stock follow-up, discount follow-up, reset | 5/5 PASS | Telegram screenshots; selected candidate and follow-ups matched reference; reset did not reuse product |
| D public trial and authorization | PASS (operator reported) | Operator states second account behaved as planned; no per-case transcript supplied |
| E final runtime configuration | 10/10 PASS | Operator terminal output: single process, dual mode, approval configured, valid live subset, both endpoints, distinct keys, branch/customer scope, quota DB |
| E service health | 2/2 PASS | Port 8001 backend/Gemini enabled; port 8003 mock/Gemini disabled; v0.7.0 both |
| E website smoke | NOT REPORTED | Final website chatbot response not supplied |

A generation: 3/3 llm_validated, no fallback observed; 7/7 compared fact fields matched direct FS reference. Telegram screenshots do not expose generation metadata per message. B screenshots do not show reset before every independent request. Generic query “harga oli matic” returned product not found; branded partial name worked. After reset, intent clarification wording was imprecise but no previous product facts were returned.

D planned checks: /id and /start mock, five trial questions including a request to switch to live, sixth denied, /reset does not restore quota, subsequent question denied, /id still mock. Do not present these as independently observed individual results. Restart persistence verified by automated tests, not live restart acceptance in D.

## Final runtime verification

Operator terminal on 17 December 2026: main at deployment commit `15dd0e7`, clean working tree; Docker production up 25 hours and healthy; one matching Telegram adapter process (same PID as deployment), both ports bound to loopback; tmux sessions for adapter and mock service present. Runtime environment checks 10/10 PASS. No restart was required for the final check. Live approval environment flag was set; this is not independent proof of data-owner consent.

## Limitations

Stock reference snapshot 2026-10-31 (47 days before test); live API access does not guarantee real-time inventory. Shared live scope, no per-user RBAC, explicit data-owner authorization required; formal owner/FS sign-off not independently verified. Public mock users cannot request a live route by message. Quota limits accounts, not unique people. tmux processes do not establish reboot auto-start. Final website smoke not yet supplied. No credentials, user IDs, or raw business facts retained in this public evidence. Hybrid RAG not part of this release.
