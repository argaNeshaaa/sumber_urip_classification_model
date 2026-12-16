# FS acceptance and sign-off

Status: acceptance versi konsolidasi dan persetujuan kedua tim belum dicatat. Respons diskon website sebelumnya telah didemonstrasikan; bukan bukti kelulusan seluruh acceptance. Do not claim prior agreement retroactively.

1. FS and AE review API_CONTRACT.md, including catalog, product IDs, branch mapping, customer type, allowed_customer_types, discount-rules field semantics, error codes, auth and history.
2. Record actual approval dates, names, and contract commit in team records.
3. Deploy AI with DATA_MODE=backend, HTTPS FS_API_BASE_URL and separate keys.
4. In a trusted shell export AI_BASE_URL, AI_SERVICE_KEY, FS_API_BASE_URL, FS_API_KEY, TEST_PRODUCT_ID, TEST_BRANCH_ID, TEST_CUSTOMER_TYPE. Use an approved active physical product with a valid discount rule. Never commit keys.
5. Run python verify_fs.py. Save redacted output and date. This compares live FS facts with AI responses and tests auth/scope; changing inventory during the run may require repeating the check.
6. Through the real FS website, test price, stock, product discount, general discount rules, category limit, cross-customer authorization, product variants and follow-up clarification, out-of-scope, unauthorized branch and backend unavailability on staging. Record results without customer data.
7. Both teams sign off. A passing script alone does not prove browser-to-backend integration.

No passing live acceptance result or formal agreement is claimed by this document.


## Audit subfase 3.6.2 — isolated authorized hybrid backend acceptance

Mock hybrid + configured live Gemini acceptance was completed separately (12/12 checks, three validated live calls); see evaluation/e2e_rag/20261216T093422750639Z/. It does not authorize processing actual FS data.

Before any live test, obtain FS/data-owner approval for the exact HTTPS endpoint, read-only credentials, active physical test product, branch, and customer type. Record approval privately. Do not assume mock IDs match FS IDs. The new evaluation/run_authorized_fs_acceptance.py requires FS_ACCEPTANCE_APPROVED=true, isolated AI HTTP loopback 127.0.0.1:8004, separate AI and FS keys, and backend hybrid health with Gemini disabled. The script uses the existing BackendAPIProvider and reads only catalog/price/stock/discount/discount-rules. Its scope tests exercise AE rejection with a disallowed branch/customer, not direct FS negative authorization. Do not expose port 8004 or change production.

Start an isolated single-worker process after approval, using the reviewer CPU dense environment and approved .env:

```bash
DATA_MODE=backend RETRIEVAL_MODE=hybrid GEMINI_API_KEY='' HF_HUB_OFFLINE=1 \
python -m uvicorn app.main:app --env-file .env --host 127.0.0.1 --port 8004 --workers 1
```

Check no inherited FS URL/key or AI key overrides conflict with approved .env. In a second terminal privately export AI_SERVICE_KEY, FS_API_BASE_URL, FS_API_KEY from .env, set approved TEST_PRODUCT_ID, TEST_BRANCH_ID, TEST_CUSTOMER_TYPE, and FS_ACCEPTANCE_APPROVED=true. Run AI_BASE_URL=http://127.0.0.1:8004 python evaluation/run_authorized_fs_acceptance.py. Expected 16 checks: initial health, active product, stable direct-FS reference and matching /retrieve+/chat facts for price/stock/discount, scoped discount rules, missing AI auth, disallowed AE branch/customer, unknown product, invalid confirmation, OOS and final health. Changing facts can fail reference stability; investigate rather than force pass. Outputs only check names, booleans and scope summary under evaluation/fs_acceptance_local/<run>/summary.json. Never commit raw live catalog, responses, keys or unreviewed logs. Exact-ID checks establish fact parity, not live dense augmentation. A separate approved catalog candidate test, live refresh verification and FS website/team sign-off are needed; real-data Gemini generation requires explicit separate permission to send answer templates to Google. No such permission or live result is assumed. No runtime/deployment changes.

Execution pending.


### 3.6.2A actual live backend acceptance — 16 December 2026

Team-reported authorized read-only VPS acceptance, isolated loopback hybrid runtime, Gemini disabled. Initial run 20261216T094633902665Z: seven planned checks passed, price fact comparison failed once, discount-rules schema validation raised ValidationError before the remaining checks. Subsequent price diagnostic matched all seven direct provider fields in both /retrieve and /chat, with identical facts, correct identity/source and ready status; initial mismatch was not reproduced and root cause remains unknown. Discount-rules diagnostic identified 18 strict float_type errors across nine category records: both category percentage bounds were numeric strings, no nulls. Subsequent FS response passed existing strict validation with four customer rules and nine category limits; exact FS code change was not inspected.

Final run 20261216T100305118702Z: 16/16 checks passed, accepted=true, initial and final hybrid backend health passed. Approved active product, stable reference and matching facts for price/stock/discount, scoped discount rules, missing AI auth, disallowed AE branch/customer, unknown product, invalid confirmation and OOS all passed. No raw business values, URLs, IDs or credentials are included in the redacted summary. No AE runtime/schema relaxation required or production changes made in this step. Exact-ID tests do not establish live dense augmentation, catalog refresh behavior, website integration, real-data Gemini acceptance or formal team sign-off. Redacted local summary at evaluation/fs_acceptance_local/20261216T100305118702Z/summary.json; publication only after data-owner/team approval. Initial failure and successful recheck retained separately. No claim of independent live verification by reviewer.


### 3.6.2B — live catalog hybrid candidate acceptance

3.6.2A redacted summaries published and checked at commit 047a2a8 (evaluation/fs_acceptance_evidence/). Keep isolated backend hybrid server on loopback port 8004, Gemini disabled. Obtain approval for catalog-derived queries and candidate metadata processing in addition to prior exact-ID checks. The runner evaluation/run_live_catalog_hybrid.py builds a second real MiniLM/FAISS reference from active FS catalog metadata using the same runtime implementation, not an independent relevance oracle. Check available RAM first because staging and reference models coexist. HF_HUB_OFFLINE=1 required; no external LLM. Reuse existing approved environment variables.

```bash
HF_HUB_OFFLINE=1 AI_BASE_URL=http://127.0.0.1:8004 python evaluation/run_live_catalog_hybrid.py
```

Bounded up to 24 developer-generated probes from the approved product's brand/name tokens, prefiltered to unresolved local queries. Both /chat and /retrieve must agree with reference ordered candidates, metadata, lexical/dense counts and no facts/sources; verify validated lexical prefix, uniqueness, top-5 bound and eligibility. Nine checks include initial health, approved active product, local FAISS mapping, probe invariants and parity, three negative probes, catalog metadata stability and final health. Dense augmentation accepted only if at least one probe actually appends a dense candidate and all nine checks pass. Zero dense additions with all checks passing is INCONCLUSIVE (exit 2), not failure of initialization or proof of recall benefit. Other failure exits 1. No suitable unresolved probes means parity check fails; review probe design, not automatically a retrieval defect. Snapshot differences may cause parity failure; investigate. No forced changes to thresholds, catalog or production. No confirmed product fact requests intentionally issued; stop and investigate any unexpected ready result. Redacted evidence under evaluation/fs_catalog_local/<timestamp>/summary.json only; never publish raw live catalog or business values. Live catalog refresh behavior, user-confirmed dense candidate facts, website sign-off and real-data Gemini are separate checks. Execution pending.


#### 3.6.2B actual live catalog hybrid acceptance — 16 December 2026

Team-reported initial run 20261216T101127346720Z: 9/9 technical checks passed, eight probes had exact ordered candidate/metadata and trace parity against the separately constructed local reference. Six probes filled all five lexical slots; two had zero eligible candidates. No dense opportunity, zero additions, dense acceptance INCONCLUSIVE.

Expanded screening runner commit 5b350c053f3fffe39c93549abebfb6c2ecd97006 added bounded identity-derived variations and lexical opportunity screening, without modifying runtime or thresholds. Actual expanded run: 62 generated and screened, 19 direct resolver bypass, 14 no eligible, 7 lexical full, 17 all eligible already covered, 5 opportunities. All 9 technical checks passed; all five targeted probes passed local invariants and API parity (both endpoints). Four of five probes appended one dense candidate each; remaining probe had two lexical hits among three eligible, no addition. Dense acceptance PASS. Across five targeted probes there were 11 eligible candidate occurrences, six lexical and four additional dense occurrences, ten hybrid total (54.55% to 90.91% eligible-occurrence coverage, +36.36 percentage points; not Recall@K or unique product counts). These are opportunity-selected probes from one approved identity, not representative or independent relevance evaluation. No raw catalog, queries, IDs, facts or credentials included in submitted summary. No facts/sources before confirmation in the targeted probes; no candidate confirmation fact test in this phase. Initial/final backend hybrid health, local real FAISS mapping, unknown/unknown SKU/generic negatives, catalog metadata stability passed. Gemini disabled. No catalog mutation, refresh verification, real-data generation, production deployment or website/team sign-off. Expanded summary timestamp not shown in submitted output; retain exact local run directory when publishing approved redacted summaries. Evidence publication pending. Technical and dense functional acceptance met on team-reported runs; no independent live execution by assistant.


### 3.6.2C — catalog synchronization acceptance

3.6.2B redacted initial and expanded summaries published and verified at commit 7c8b8d7 (evaluation/fs_catalog_evidence/). Expanded run passed nine technical checks and four dense-positive probes; no independent relevance claim.

The new evaluation/run_catalog_sync_acceptance.py uses an isolated in-process FastAPI TestClient with the real CPU MiniLM/FAISS runtime and a controlled HTTP transport. Approved actual FS catalog GET requests are delegated to BackendAPIProvider; all other transport routes are blocked and counted. No operational facts requested intentionally, no FS writes, no external LLM, no socket or changes to existing staging/production. Obtain approval for local processing of catalog metadata and synthetic alterations of its in-memory copy. Reuse approved environment and check available RAM (a separate encoder and multiple snapshots may coexist with staging).

```bash
HF_HUB_OFFLINE=1 python evaluation/run_catalog_sync_acceptance.py
```

Fourteen checks: actual startup mapping and healthy backend hybrid; no fetch before expiry and actual catalog fetch at controlled expiry; refreshed mapping and encoder reuse; captured live snapshot mapping; unchanged reordered snapshot reuse; local metadata mutation rebuild; local deactivation removal from lexical/dense mapping; removed product confirmation denied; injected catalog HTTP 503 causes /chat and /retrieve to return HTTP 503 rather than expired facts; health refresh-failure flag; recovery with actual catalog and healthy mapping; no operational fact requests. The 300-second boundary is tested with a controlled cache clock, not an elapsed-time measurement. Modified/deactivated responses and outage are injected locally, not changes to real FS or its uptime. An actual catalog change between direct reads can affect parity; investigate rather than force passing results. Health status is local liveness, not an independent live FS probe. Summary reports whether the live refresh reused its snapshot; no requirement that actual FS metadata remain unchanged. Redacted outputs only under evaluation/fs_sync_local/<timestamp>/summary.json. No raw identifiers, catalog, facts, keys or URLs saved. Review and obtain publication approval before committing summaries. Execution pending; no new runtime or deployment changes.


#### 3.6.2C actual catalog synchronization acceptance — 16 December 2026

Team-reported VPS run 20261216T102147514743Z at evaluated branch commit d510f592cc1d3d74c6f9e09537a3954be5dfd850: runner syntax compilation succeeded, hybrid lifecycle regression 10/10 in 0.560 s and full regression 117/117 in 2.052 s (no reported skips). Actual catalog synchronization acceptance 14/14 passed, accepted=true, real MiniLM weights loaded and FAISS used. Live startup mapping, no fetch before controlled expiry, actual catalog fetch at expiry, live refresh mapping and encoder reuse, captured live mapping, reordered snapshot reuse, locally changed metadata rebuild, locally inactive product removal, denied confirmation of removed product, injected refresh failure HTTP 503 on both /chat and /retrieve, refresh failure health flag, recovery with live catalog and no operational fact requests all passed. Observations: live_refresh_snapshot_reused=true; catalog_transport_calls=9 (includes local/injected calls, not a count of direct FS requests). Available RAM before run 4.8 GiB, disk /data available 4.6G; no peak rebuild memory measurement. Controlled expiry is not wall-clock timing evidence; metadata changes, deactivation and outage were local transport injections, not actual FS mutations/outage. Separate in-process ASGI instance, not existing staging or production Docker. Gemini disabled. No actual operational fact requests, raw catalog, identifiers, business values, credentials or URLs saved in the summary. Local redacted evidence at evaluation/fs_sync_local/20261216T102147514743Z/summary.json; publication pending approved review. Technical acceptance met on team-reported output, not independently executed by assistant. No runtime, database or deployment change. Formal FS sign-off and authorized real-data generation remain separate.
