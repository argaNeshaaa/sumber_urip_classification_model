# 3.6.2D.3 — Website integration acceptance and sign-off

Status: NOT RUN / NOT SIGNED. D.1 and D.2 API acceptance evidence published at 1ccf714 and 682b409 respectively. This protocol does not establish website acceptance or authorize production rollout.

## Preconditions

- FS and AE agree to the tested API_CONTRACT.md v0.7 revision, authorized staging website/Express deployment, AE commit and endpoint, data-owner permission, approved active physical product, branch/customer scopes and test accounts.
- Use isolated backend hybrid AE staging on loopback 127.0.0.1:8004 if Express runs on the same host/network namespace. If Express is containerized or remote, use an approved private network route; its localhost is not the AE host. Do not bind port 8004 publicly or change production. Keep Gemini disabled by default. Any actual-data Gemini website test requires separate permission and explicit configuration.
- Verify FS-to-AE key pairing AI_SERVICE_API_KEY = AI_SERVICE_KEY; AE-to-FS FS_API_KEY = FS_INTERNAL_API_KEY is separate. Keys stay server-side. No browser-visible internal credentials.
- Record actual FS and AE revisions, staging environment, date, retrieval/generation mode and authorized tester roles. No raw business facts, personal/customer data, credentials, cookies, tokens, HAR or internal URLs in published evidence.

## Manual test matrix

All rows initially NOT_RUN. Test through the actual website and corroborate with authorized sanitized server-side observations. HTTP 200 alone is not a pass. Compare facts locally against approved current FS references, repeat if facts change. Do not intentionally mutate live inventory/discount or interrupt actual services.

| ID | Scenario | Expected acceptance |
|---|---|---|
| W01 | Exact product price | Correct product, current selling price and answer; backend mode, ready |
| W02 | Stock at authorized branch | Correct product, branch, quantity and snapshot date |
| W03 | Effective product discount | Correct authorized customer, rule and estimates; maximum not automatic |
| W04 | General discount rules | Scoped rules; percentage of limit not direct discount |
| W05 | Category discount limit | Correct category and range semantics |
| W06 | Ambiguous product | Candidates rendered; no facts before confirmation |
| W07 | Dense-positive query | Server trace dense_added > 0, ordered candidate IDs and no facts before confirmation; no independent relevance claim |
| W08 | Select actual dense candidate in UI | FS validates selected ID against current conversation candidates; sends original query + confirmed_product_id, current trusted scope; correct facts and answer |
| W09 | Follow-up variant or contextual stock question | Chronological history (max 8), current trusted scope, no stale facts reused |
| W10 | Unknown product | Clarification, no fabricated facts |
| W11 | Out-of-scope | Rejected/unsupported without facts; null intent handled |
| W12 | Unauthorized branch | Denied; no facts |
| W13 | Unauthorized customer category | Denied/conflict; no facts |
| W14 | Browser scope tampering | In authorized staging test, submit out-of-scope branch/customer or allowed_* values; FS derives trusted scope from session, ignores/rejects escalation; no unauthorized facts |
| W15 | Invalid or stale candidate selection | Reject or clarify; no unrelated product facts |
| W16 | Backend unavailable | Controlled isolated staging fault or test double only; no mock/stale facts, clear error UI; restore and recheck |
| W17 | Credential boundary | Inspect browser requests/bundle/storage locally, verify no service keys/internal auth exposed; server-side configuration review |
| W18 | Session isolation | Two authorized test sessions do not share history/candidates or scope; no customer data in evidence |

Record PASS, FAIL, BLOCKED, or NOT_RUN for each case, with a short redacted observation and evidence reference. W07/W08 require actual dense addition and selection; exact-ID or lexical-only success does not substitute. W16 must identify fault injection method; never cause a real outage. W14/W17/W18 require FS authorization and cooperation. Browser UI screenshots alone cannot prove server-side authorization, trace or secret handling. FS can provide reviewed redacted request shape and booleans, not raw headers/payloads.

## FS contract review

- POST /chat server-side with message, active branch/customer, allowed_branch_ids, allowed_customer_types when authorized, optional chronological history and confirmed_product_id.
- Browser cannot supply authoritative authorization lists. Candidate confirmation is validated against the current user's offered choices; AE revalidates current catalog and scope.
- Handle status, success, needs_clarification, candidates, facts, sources, reason, answer, generation, nullable intent; retrieval_trace is optional diagnostic metadata, not confidence or authorization. Handle non-200 errors and timeouts.
- Confirm branch aliases, product identity, discount of-limit semantics and direct effective discounts with FS.
- No new FS endpoints required for hybrid retrieval. Existing FS internal APIs remain authoritative.

## Sign-off record (blank until actual approval)

- Test date/time and timezone:
- FS revision / deployment identifier:
- AE revision / contract revision:
- Environment and retrieval/generation configuration:
- Test matrix evidence reference:
- PASS / FAIL / BLOCKED / NOT_RUN counts:
- Open issues and exclusions:
- FS representative role/name (private record unless approved for publication):
- AE representative role/name (private record unless approved for publication):
- Actual approval date and reference:
- Decision: ACCEPTED / CONDITIONAL / NOT ACCEPTED / PENDING (default PENDING)

Technical acceptance requires all applicable required cases to pass; any blocked/unrun case is not a pass. Any agreed exclusions must be explicit and must not be represented as tested. Formal acceptance requires real FS and AE approval, not automated tests or this blank record. Store actual data-owner consent separately. No production authorization implied; benchmark 3.5 rollout gate remains unchanged.
