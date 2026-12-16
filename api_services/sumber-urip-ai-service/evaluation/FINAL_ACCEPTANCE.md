# Subfase 3.5 — Final acceptance & evidence

Status: benchmark execution complete; partial engineering acceptance; publication of raw VPS evidence pending. Results below are team-reported from 16 December 2026. This is not reviewer sign-off or production approval.

## Decision

Retain lexical as the existing default (no deployment change); hybrid is an optional staging mode. Do not promote either configuration as fully production-ready based on these results. Hybrid's safety gains are primarily validator gains, not demonstrated dense ranking gains. Before a new production rollout, investigate lexical candidate validation and bind confirmation to authorized, actually offered product candidates. Keep FS authorization and identity validation intact. Do not deploy changes merely to satisfy the audit.

## Results

| Check | Outcome | Acceptance |
|---|---|---|
| Regression methods | 117/117 | PASS |
| Historical product resolution | 1,898 paired evaluations | PASS |
| Wrong automatic resolution | 0/1,898, previously 8 across two modes | PASS |
| Hybrid official coverage | 513/598 (85.79%), target >=98.16% | FAIL |
| Hybrid grouped coverage | 310/351 (88.32%), target >=99.15% | FAIL |
| New positive diagnostics | 12/12 per mode | PASS |
| Hybrid negative diagnostics | 6/6 | PASS |
| Lexical negative diagnostics | 1/6 | FAIL |
| API correctness | 360/360 | PASS |
| Required hybrid API acceptance | 12/12 | PASS |
| Guardrails | 23/23 | PASS |
| Reliable latency measurement | 73/360 nonpositive samples | INCONCLUSIVE |
| Lexical peak RSS | 185236 KiB | PASS |
| Hybrid peak RSS | 1038668 KiB | PASS |

10 PASS, 3 FAIL, 1 INCONCLUSIVE. Counts are engineering checks, not a project score.

Historical coverage is correct resolved plus target among first five candidates, using fixed price intent with mock ContextBuilder; not end-to-end answer accuracy. Historical split rows may overlap. Source and catalog checksums are recorded in post_revision/product_resolution_metadata.json; runtime evaluated at db382a2332170a3de13189db81faa3b917890c5a. Newly authored diagnostics have zero exact historical normalized-text overlap but are not independently sampled real-user data. No live FS, Gemini generation or Docker hybrid acceptance in these runs.

## Evidence organization

Preserve original files and use explicit filenames. Existing root-level hybrid_api_results.csv, hybrid_api_before_preprocessing.csv, guardrails_hybrid_results.csv and guardrails_oos_results.csv are earlier committed evidence and must not be replaced.

Expected local files to publish (relative to evaluation/):
- retrieval_benchmark_metadata.json, retrieval_benchmark_metrics.csv, retrieval_benchmark_predictions.csv (original historical retrieval benchmark)
- product_resolution_before_alias_fix_metrics.csv, product_resolution_before_alias_fix_errors.csv (original resolution baseline)
- candidate_validation_metrics.csv, candidate_validation_predictions.csv (paired eligibility audit)
- fusion_benchmark_metrics.csv, fusion_benchmark_predictions.csv, fusion_benchmark_checks.csv (paired fusion ablation)
- retrieval_negative_before_validation.csv, retrieval_negative_before_fusion.csv, retrieval_negative_results.csv (negative diagnostic stages)
- api_latency_lexical_metrics.csv, api_latency_lexical_predictions.csv, guardrails_benchmark_results.csv (original lexical timing and guardrail benchmark)
- resource_recheck/api_latency_hybrid_metrics.csv, resource_recheck/api_latency_hybrid_predictions.csv (later recheck; NOT original baseline)
- post_revision/product_resolution_metrics.csv, product_resolution_predictions.csv, product_resolution_errors.csv, product_resolution_metadata.json, new_query_diagnostics.csv
- post_revision/api_latency_lexical_metrics.csv, api_latency_lexical_predictions.csv, api_latency_lexical_clock.json, api_latency_hybrid_metrics.csv, api_latency_hybrid_predictions.csv, api_latency_hybrid_clock.json
- post_revision/hybrid_api_results.csv, guardrails_oos_results.csv, uvicorn_lexical_resources.txt, uvicorn_hybrid_proc_resources.txt

All names in the last three bullets with a post_revision prefix belong inside post_revision/. Exclude the empty uvicorn_hybrid_resources.txt. Exclude overwritten root-level api_latency_hybrid_metrics.csv and api_latency_hybrid_predictions.csv; only the separately named resource_recheck copies should be published. Original hybrid baseline aggregates are preserved below, transcribed from earlier team terminal output, not reconstructed raw samples. Original per-request samples are not verified recoverable.

| Original hybrid concurrency | n | passed | req/s | P50 ms | P95 ms | P99 ms |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 60 | 60 | 98.6842 | 0 | 60.0000 | 65.6400 |
| 2 | 60 | 60 | 87.9703 | 12.0000 | 84.0000 | 85.7663 |
| 4 | 60 | 60 | 93.2607 | 13.9915 | 208.8967 | 215.2800 |

All latency metrics including the recheck are provisional because the VPS clocks returned nonpositive intervals. Do not discard anomalous samples or claim SLA compliance. Peak RSS is process-level only.

## Publication protocol

Run the evidence verifier from the service directory, review its output, inspect staged files for secrets, and commit only the explicit evidence allowlist and generated manifest. Do not commit .env, credentials, live business records, arbitrary logs or local dependencies. The manifest records byte sizes and SHA256 checksums; it does not prove authenticity or independent validation. After push, verify remote file content/row counts against the manifest. Publication and remote verification remain pending until performed.
