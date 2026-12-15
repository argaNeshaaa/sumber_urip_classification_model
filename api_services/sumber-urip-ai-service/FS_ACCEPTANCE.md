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
