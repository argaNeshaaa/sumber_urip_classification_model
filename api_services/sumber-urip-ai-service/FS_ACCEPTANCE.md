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
