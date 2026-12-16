# Sumber Urip AI Service — v0.7.0 Staging

Standalone FastAPI hasil ekspor Notebook 01–07 dan konsolidasi runtime dari feature/improved-product-resolution. Runtime lexical tidak memerlukan GPU, Colab, Google Drive atau FAISS. Gunakan artefak Joblib terpercaya. Mode default mock; bukan data operasional aktual.

## Quick start

Dari direktori service, gunakan Python 3.13 atau Docker Compose:

```bash
cp .env.example .env
chmod 600 .env
python3 -c 'import secrets; print(secrets.token_urlsafe(32))'
```

Isi AI_SERVICE_KEY minimal 32 karakter dengan key acak tersebut. Atur DATA_MODE=mock, AI_PORT sesuai port yang tersedia, dan ENABLE_DOCS=true hanya untuk pengujian lokal. GEMINI_API_KEY opsional; tanpa key, jawaban deterministik. Jangan commit .env atau membagikan key.

```bash
docker compose config --quiet
docker compose up -d --build
docker compose ps
curl --fail http://127.0.0.1:8000/health
```

Contoh memakai port default 8000. Compose bind loopback saja. Gunakan reverse proxy HTTPS/publish port yang disetujui untuk akses FS. Jangan membuka Uvicorn langsung ke internet atau menimpa service yang sudah berjalan.

### Tanpa Docker

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Set environment variable secara privat (Uvicorn tidak otomatis membaca .env). Jalankan:

```bash
DATA_MODE=mock GEMINI_API_KEY='' python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Pastikan AI_SERVICE_KEY tersedia di shell dan port belum dipakai. Untuk instance demo terpisah, gunakan port kosong dan key demo terpisah.

## API dan pengujian

Endpoint: GET /health; POST /chat, /predict-intent, /extract-entities, /retrieve. Seluruh POST memerlukan X-API-Key. Swagger /docs dan /openapi.json tersedia jika ENABLE_DOCS=true. /health bukan probe backend FS atau Gemini.

```bash
curl -X POST http://127.0.0.1:8000/chat \
  -H "X-API-Key: $AI_SERVICE_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"message":"stok OLI-0001 di paye","allowed_branch_ids":["BR03"]}'
```

Gunakan key dari shell terpercaya; Docker env_file tidak mengisi shell. Periksa status, facts, candidates, data_mode dan answer, bukan hanya HTTP 200.

```bash
python -m compileall -q app runtime tests experiments verify_fs.py
python -m unittest discover -s tests -v
```

Test suite berisi 64 test methods pada tests/test_api.py setelah penambahan regresi guardrails, menggunakan mock dan backend simulasi tanpa key Gemini. Runner evaluation/run_guardrails.py mencatat hasil aktual 22 kasus OOS dan satu kasus security pada instance staging. Pada 16 Desember 2026, tim melaporkan 64/64 test methods lulus dalam 1,104 detik pada VPS (mock dan backend simulasi, bukan FS live). Evaluasi staging mock menghasilkan 22/22 OOS dan 1/1 security terpilih; bukti [CSV aktual](evaluation/guardrails_oos_results.csv). Angka 29/29 adalah hasil historis Notebook 07. Jangan redeploy sebelum regresi lulus.

## Product resolution dan konteks

Mock dan backend mendukung exact alias/ID, partial token, urutan token berbeda, normalisasi liter/ml dan fuzzy suggestions. Produk ambigu memerlukan pilihan eksplisit. Kirim ulang pesan asli dengan confirmed_product_id yang dipilih, atau gunakan history untuk jawaban volume seperti "yang 1 liter". History maksimal 8 pesan; FastAPI stateless. Produk mock dan FS memiliki ID berbeda; jangan mencampurkannya. Lihat [docs/07–11](../../docs/).

## Mode backend dan discount rules

Set DATA_MODE=backend, FS_API_BASE_URL=https://HOST/api/v1/internal/ai/ dan FS_API_KEY terpisah dari AI_SERVICE_KEY. Katalog aktif diambil saat startup dan refresh lazy (CATALOG_REFRESH_INTERVAL_SECONDS default 300). Tidak ada fallback CSV jika FS gagal.

- /price, /stock, /discount: fakta produk spesifik.
- /discount-rules: aturan umum tipe pelanggan dan batas kategori tanpa product ID.
- /catalog: sinkronisasi katalog.

Otorisasi cabang dan pelanggan berasal dari Express server, bukan browser. customer_type adalah konteks default; allowed_customer_types opsional menentukan scope tambahan yang telah diotorisasi. Tanpa field tersebut, scope diskon pelanggan mengikuti kategori aktif. Pertanyaan kebijakan dirender deterministik; diskon efektif produk dari FS. Semantik persentase of_limit perlu dikonfirmasi bersama FS. Lihat [API contract](API_CONTRACT.md).

## Telegram dan eksperimen

[Telegram adapter](experiments/README.md#telegram-adapter) berjalan terpisah melalui long polling dan memanggil /chat. Default mock; backend membutuhkan persetujuan eksplisit dan scope admin yang sah. Pilihan kandidat bernomor dan history per pengguna tersedia. Dense RAG dan Ollama adalah eksperimen opsional, bukan runtime utama.

## Deployment dan acceptance

Lihat [DEPLOY_VPS.md](DEPLOY_VPS.md) untuk staging dan [FS_ACCEPTANCE.md](FS_ACCEPTANCE.md) untuk prosedur verifikasi live. Deployment VPS, respons diskon website, dan Telegram mock dasar telah dilaporkan/didemonstrasikan pada versi sebelumnya; hasil acceptance runtime konsolidasi belum dicatat. Jalankan verify_fs.py dengan kredensial staging yang disetujui, uji melalui website, dan catat hasil redacted serta sign-off.

Guardrails bukan audit keamanan lengkap. Terapkan rate limiting pada proxy/Express; jangan membuka API diagnostik kepada publik. Tidak ada transaksi write, klaim SLA, atau klaim release production. Rangkuman evaluasi dan reviewer quest terdapat pada [README utama](../../README.md).


### Dense engine — audit subfase 3.2

Lexical remains the default. The optional `runtime/retriever/dense_retriever.py` provides a CPU MiniLM encoder (2 threads, batch 16) and normalized FAISS IndexFlatIP snapshot, with duplicate ID, shape, finite values, norms and result mapping validation. `Retriever(..., dense_encoder=encoder)` accepts the same encoder for mock and backend catalog snapshots; `search(query, method="dense")` explicitly requests dense ranking. No hybrid fusion, API configuration, automatic refresh integration or production activation in this subphase. Errors propagate to callers; lexical fallback and health metadata will be addressed in subsequent integration. Dense scores are suggestions, not authorization to fetch facts.

Install optional dependencies in a staging virtual environment only:

```bash
python -m pip install --no-cache-dir torch==2.15.0+cpu --index-url https://download.pytorch.org/whl/cpu
python -m pip install --no-cache-dir -r requirements-dense.txt
python -m pip check
python -m unittest discover -s tests -v
GEMINI_API_KEY='' python experiments/dense_rag.py "harga Federal Oil Matic 1 liter"
```

The standalone demo now uses the reusable engine without monkey patching. Its dense candidate list is independent of the lexical chatbot response; this is not yet end-to-end hybrid RAG. New tests exercise real FAISS with fake deterministic embeddings and skip when FAISS is absent. Actual MiniLM inference is checked separately through the demo. Existing 64 regression tests passed on staging after dependency installation (1.448 s, team-reported); the expanded suite passed 72/72 in 1.124 s on staging (team-reported terminal output; dense subset 8/8 in 0.540 s, no skips).

Subfase 3.1 staging smoke test (team-reported, 16 December 2026): Python 3.13.5, torch 2.15.0+cpu, sentence-transformers 5.7.0, FAISS 1.16.1, 446 x 384 embeddings; model load 4.944 s, catalog encoding 8.396 s, single query encode/search 0.012 s. The correct SKU OLI-0006 ranked second behind OLI-0008 on "Federal Oil Matic 1 liter". This supports conservative candidate validation, not dense-only automatic selection. Peak memory and API latency have not been benchmarked.


Subfase 3.2 acceptance (team-reported VPS terminal output at source commit `72aa1f2`): pip check and compileall completed successfully; real MiniLM/FAISS standalone demo returned OLI-0008 (0.6669369), OLI-0005 (0.5747036), OLI-0006 (0.5715439), LNY-0002 (0.4983501), and OLI-0009 (0.4943398) for "harga Federal Oil Matic 1 liter". Target OLI-0006 ranked third. Independent lexical chatbot correctly resolved OLI-0006, mock selling price IDR 52500, deterministic generation. The timed repeat completed in 14.16 s wall time, 158% CPU, peak RSS 1032008 KiB (about 0.984 GiB), exit 0. These are standalone process measurements including model load/index build, not per-request API latency or concurrent container memory tests. Subfase 3.2 verified; hybrid fusion and API/catalog lifecycle integration remain pending.


### Hybrid candidate strategy — audit subfase 3.3

Opt-in via `ChatService(runtime_root, hybrid=True)` or `Retriever(..., dense_encoder=encoder, hybrid=True)`. FastAPI remains lexical by default; environment/API lifecycle wiring is deferred to 3.4. Existing resolved SKU/alias, resolver candidates and policy routes take priority. Only unresolved queries without resolver candidates use `hybrid_candidates`.

Candidate filtering requires explicit numeric specifications, recognized category/type tokens, and catalog identity anchors (at most one minor typo with another exact anchor). Queries without identity anchors or with conflicting specifications yield no hybrid candidates. This is conservative lexical-anchored semantic ranking, not general synonym understanding. Lexical candidates retain their order (min .25, relative .75); dense candidates can fill remaining slots (min .50, max total 5), deduplicated by product ID. Thresholds are provisional, not probabilities or benchmark-selected. Dense search exceptions log degradation and retain compatible lexical candidates; index startup/refresh failures are not yet handled by a hybrid fallback lifecycle. No dense result automatically authorizes facts. Explicit confirmation for unresolved queries is checked against recomputed current suggestions; existing history resolution remains separate.

Staging verification (no FS live or Gemini calls):

```bash
python -m compileall -q app runtime tests evaluation experiments
python -m unittest discover -s tests -p "test_hybrid_retrieval.py" -v
python -m unittest discover -s tests -v
python experiments/hybrid_rag.py
```

Expected 10 new tests (5 deterministic candidate-fusion tests, 5 mock-chat tests with real FAISS/fake encoder); 82 total methods with optional FAISS installed. Staging execution passed 10/10 hybrid tests in 1.548 s and 82/82 total methods in 1.228 s, without skips (team-reported terminal output, 16 December 2026). The real MiniLM demonstration runs opt-in mock chat and a separately labeled diagnostic candidate probe; inspect INFO hybrid_candidates counts and returned statuses, not just the existence of the probe. A nonzero dense_added count is evidence of candidate contribution, not proof of better recall. Full retrieval benchmark, concurrent resource tests, API activation, and Gemini end-to-end acceptance remain pending.


Subfase 3.3 verification (team-reported VPS output, 16 December 2026): all six mock chat scenarios behaved as expected (exact volume resolves OLI-0006, ambiguous variants retained, extra word and typo require confirmation, unknown product has no candidates/facts, flight-ticket question rejected). Initial demo logged lexical=2 dense_added=0. A follow-up direct diagnostic of 15 queries yielded one query with dense augmentation, six with lexical-only candidates, and eight with no candidates. For "Federal Oil", six IDs passed compatibility; final ranking retained lexical OLI-0006 (0.7556), OLI-0005 (0.7102), OLI-0008 (0.6389), OLI-0007 (0.5813), then appended dense OLI-0009 (0.5236). This establishes real model candidate fusion at component level, not necessarily dense contribution in the normal chat route (resolver candidates may bypass fusion). Six brand-plus-descriptor queries containing pelumas/mesin returned no compatible IDs; unknown xyzxyz and incompatible 2 L also returned none. The former illustrate restricted semantic coverage, the latter desirable conservative rejection. No thresholds were changed. Component strategy verified; actual dense contribution through the chat/API path, generalization/recall, and Gemini end-to-end remain to be demonstrated. No production activation.


### Hybrid API and catalog lifecycle — audit subfase 3.4

Set RETRIEVAL_MODE=hybrid for a staging instance with optional CPU dependencies installed. Default lexical; invalid values fail startup. One encoder per service instance, reused across successful catalog refreshes. The active catalog is sorted and fingerprinted using SHA-256 over normalized JSON metadata (not prices or stock). Unchanged snapshots are reused; changed snapshots are rebuilt under the cache lock before publication. Failed FS refresh does not serve expired data or mock fallback. Dense initialization/index failures retain lexical retrieval with hybrid compatibility and confirmation rules; backend degraded snapshots retry at refresh, mock startup degradation requires restart. Dense query failures are logged and reflected in last-search degradation state. Health does not force a refresh or probe FS/Gemini.

Staging only, with dependencies from subfase 3.1 and python-dotenv available:

```bash
python -m compileall -q app runtime tests evaluation experiments
python -m unittest discover -s tests -v
DATA_MODE=mock RETRIEVAL_MODE=hybrid GEMINI_API_KEY='' HF_HUB_OFFLINE=1 python -m uvicorn app.main:app --env-file .env --host 127.0.0.1 --port 8004 --workers 1
```

Second terminal: load AI_SERVICE_KEY privately from .env, set AI_BASE_URL=http://127.0.0.1:8004, then python evaluation/run_hybrid_api.py and python evaluation/run_guardrails.py. Runner saves hybrid_api_results.csv and reports real dense additions via retrieval_trace. Probe responses are exploratory, not labeled relevance benchmark. Required 12 cases must pass; dense contribution through the API must be inspected separately (not guaranteed by exit code). Initial lifecycle verification passed 10/10 in 0.480 s and 92/92 total in 1.380 s. After two additional preprocessing regression tests, the final suite passed 94/94 in 1.498 s (team-reported VPS terminal output). Backend tests use HTTPX MockTransport and fake encoder with real FAISS, not live FS. No Docker image modification or production activation; measure running API RSS and concurrent memory before production. Existing Dockerfile only installs lexical dependencies.

Health fields: retrieval_mode (requested), effective_retrieval_mode (index availability), dense_available, retrieval_degraded (startup/index unavailable or most recent dense search failed), catalog_refresh_failed (last attempted refresh failed). Health status ok remains local liveness, not backend readiness. Optional retrieval_trace on authenticated chat/retrieve describes candidate fusion only, with lexical_count, dense_added, dense_available and dense_search_failed; null/absent means the fusion path was not invoked. No product selection from dense scores alone.


Subfase 3.4 staging acceptance (team-reported, 16 December 2026; preprocessing commits `4163a6e` and `cae7156`): real MiniLM and FAISS initialized successfully in a one-worker FastAPI mock instance on loopback port 8004 with Gemini disabled. Health reported requested/effective hybrid, dense available, no retrieval degradation or catalog refresh failure. Before preprocessing, 12/12 required API cases passed and 0/22 exploratory responses added dense candidates. Diagnostic similarity for OLI-0009 was 0.5236 on "Federal Oil", 0.4420 with "motor", and 0.4198 with "mobil". Dense query preprocessing now removes STOP tokens, preserves token order/type/numeric specifications, and removes motor only when mobil is absent; compatibility checks retain the original query. Thresholds remain unchanged. After preprocessing, 94/94 unit methods passed in 1.498 s, required API cases passed 12/12, and 4/22 exploratory responses had lexical_count=4 and dense_added=1, representing two distinct queries ("harga Federal Oil motor" and "harga Federal Oil untuk motor") across /chat and /retrieve. Both remained needs_clarification with no facts (runner assertions). Guardrails passed 22/22 OOS plus 1/1 security. Earlier running-service RSS was 1024496 KiB (~0.977 GiB), host available RAM 4.7 GiB, swap used 403 MiB, /data available 4.6 GB. These are point-in-time measurements, not concurrent peak benchmarks. Backend synchronization and fallback tested with simulated FS transport; live FS, Gemini, container activation, labeled relevance and concurrency remain pending. Exploratory gains are not recall gains or independent held-out validation. CSV evidence uploaded and verified on the audit branch: guardrails_hybrid_results.csv 23/23, hybrid_api_before_preprocessing.csv 34/34 (0 dense additions), hybrid_api_results.csv 34/34 (4 dense additions). No production activation.


### Retrieval and API benchmark — audit subfase 3.5

Use historical Notebook 04 lexical rows as single-ID ground truth (official 598, grouped 351; do not count duplicate dense rows). These are synthetic historical queries, not an independent held-out set. Report each split separately. Four paired methods: raw lexical, raw dense, compatibility-filtered lexical, compatibility-filtered hybrid. The filtered lexical ablation isolates the incremental impact of dense augmentation from compatibility filtering. This is candidate-search evaluation, not end-to-end chat accuracy; exact resolver shortcuts are excluded. Recall@K is single-target hit rate; MRR@5 assigns zero to misses. Do not directly compare truncated MRR to historical MRR without confirming the historical definition. Record empty result rate, dense contribution rate, and per-query retrieval timings. No changes to thresholds or production routing.

Run in reviewer service directory, with optional dense dependencies installed and model cached:

```bash
python -m compileall -q app runtime tests evaluation experiments
python -m unittest discover -s tests -v
HF_HUB_OFFLINE=1 /usr/bin/time -v python evaluation/run_retrieval_benchmark.py
HF_HUB_OFFLINE=1 python evaluation/run_retrieval_negatives.py
```

Prefer stopping the staging instance before standalone benchmark to avoid duplicate models. Negative diagnostics distinguish unknown identities/wrong volumes from generic ambiguous requests (generic suggestions are not automatically false positives). Raw top-k always returns candidates even for unknown text; it is not a deployed decision policy.

For API latency, run one staging Uvicorn worker on loopback port 8004 in mock mode, Gemini disabled, with RETRIEVAL_MODE=lexical, then restart with hybrid. Keep same hardware, query mix and environment. In second terminal with AI_SERVICE_KEY privately loaded from .env:

```bash
AI_BASE_URL=http://127.0.0.1:8004 python evaluation/run_api_latency.py
```

Each run warms up six cases, then 60 measured requests at each concurrency 1, 2, 4 (180 per mode). Report P50/P95/P99, throughput, semantic/HTTP errors and per-request rows. Use /usr/bin/time -v on the server process and stop with Ctrl+C after evaluation to obtain peak RSS; these figures include startup and workload, not container cgroup memory. Repeat guardrails after hybrid restart; preserve historical CSV files. All benchmark scripts are pending execution on staging. No live FS or Gemini calls, no production load testing. Additional controlled real-world labels, container memory under backend catalog rebuild, and generation acceptance remain pending.


### Safe alias resolution — audit subfase 3.5.6A

Historical team-reported product resolution diagnostic (949 synthetic evaluation rows, forced price intent, mock provider) found lexical target coverage 587/598 official and 348/351 grouped; hybrid 304/598 and 188/351. Both modes had three official and one grouped wrong automatic resolutions. Of 457 hybrid misses, 455 had zero compatible IDs. Four wrong resolutions were associated with single-token aliases filter, karet and roller (incorrectly identifying SRV-0006, ACC-0008 and SRV-0015 respectively). These are historical labels, not independently adjudicated real-user cases.

The resolver now rejects its single-word alias fallback when the normalized query contains unexplained non-conversational tokens and the full ProductMatcher provides no candidates. It delegates to candidate search rather than preserving the misleading alias as an exclusive confirmation choice. Explicit SKU, existing full matcher results, specific multiword aliases and standalone service aliases retain their existing behavior. This is a narrow safety correction; bare single-word aliases can still resolve, and multiword alias ambiguity and hybrid candidate coverage remain separate work. No alias dictionary, thresholds or hybrid fusion changes. Shared resolver behavior changes for both lexical and hybrid modes.

Seven new regression methods in tests/test_safe_alias_resolution.py cover four historical errors, no provider price call, explicit IDs, service aliases, canonical/volume resolution, additional conflicting terms, and API responses. Verified on reviewer VPS (team-reported terminal output): 7/7 safe-alias methods in 0.828 s and 101/101 total methods in 1.736 s, with no failures, errors or skips. Re-run the same historical product-resolution diagnostic and preserve pre-revision evidence before overwriting metrics; this phase targets eliminating the four known automatic mistakes, not full recall recovery. No production activation.


Subfase 3.5.6A targeted acceptance: all four historical wrong resolutions became not_found with no resolved ID or facts, and lexical ContextBuilder recovered the expected target at rank 1 in every case. Returned candidate IDs: SPC-0007, SPC-0006, SPM-0012 for filter udaram obil; SPM-0037 for karet fotostep; SPM-0014 for roller set federa lparts; SPM-0016 for roller set aftermarekt. Safety diagnostic passed 4/4 using forced price intent and mock provider. This verifies the known alias failures and lexical candidate recovery, not full-dataset zero wrong resolutions or hybrid candidate recovery. Complete paired rebenchmark remains scheduled for 3.5.7. No production activation.


### Candidate validation revision — audit subfase 3.5.6B

Candidate eligibility is now separated into runtime/retriever/candidate_validation.py. The hybrid retriever imports compatible_ids from this module; fusion order, top-5, lexical minimum .25/relative .75, dense minimum .50, and dense query preprocessing remain unchanged. The revision recognizes a bounded conversational-noise vocabulary, exact alphabetic word-boundary repairs against adjacent canonical-name/brand tokens, explicit V/Ah/W spacing normalization, one alphabetic typo supported by another exact identity anchor, synthetic/sintetik equivalence, pelumas as an oil-category synonym, and exact model-code plus another numeric specification as positive evidence. Unknown residual identity terms remain conservative; no numeric fuzzy matching. This is candidate eligibility only, not automatic product resolution or vehicle-fitment verification. Some aliases, numeric spelling variants and conversational forms may remain unsupported. Per-candidate parsing currently scans the catalog and may increase latency; measure at post-revision benchmark.

Eight new test methods in tests/test_candidate_validation.py cover historical noisy tire cases, battery units, word-boundary/typo examples, volume/type conflicts, tire/battery conflicts, unknown and generic queries, pelumas identity evidence, and no automatic fact retrieval. Verified on reviewer VPS (team-reported): 8/8 candidate validation methods in 1.128 s and 109/109 total methods in 2.772 s.

evaluation/run_candidate_validation.py compares the frozen pre-revision eligibility rule from 4163a6e with the current validator using the same current resolver query preprocessing and 949 historical Notebook 04 evaluation rows. Report official/grouped separately, both all rows and rows with no resolver candidates; count target eligibility gained/lost and empty candidate sets. This is eligibility coverage before ranking, not Recall@5 or chatbot accuracy. No embedding model required. Run:

```bash
python -m compileall -q app runtime tests evaluation experiments
python -m unittest discover -s tests -p "test_candidate_validation.py" -v
python -m unittest discover -s tests -v
python evaluation/run_candidate_validation.py
HF_HUB_OFFLINE=1 python evaluation/run_retrieval_negatives.py
```

Preserve baseline negative results before rerunning. Output candidate_validation_predictions.csv and candidate_validation_metrics.csv. Inspect gains and losses before changing fusion. Historical labels are synthetic and not independent held-out validation; rules are provisional. No production activation.


Subfase 3.5.6B paired eligibility results (team-reported VPS output): official all 76/598 -> 422/598 (+346), grouped all 82/351 -> 276/351 (+194), official no_resolver_candidates 8/303 -> 222/303 (+214), grouped no_resolver_candidates 19/183 -> 143/183 (+124). No target eligibility losses in either split. Empty candidate sets official all 520 -> 171 and grouped all 269 -> 71; fallback subset official 295 -> 81 and grouped 164 -> 40. Negative evaluation using real MiniLM/FAISS mock hybrid: 5/5 unknown, 4/4 wrong-volume and 3/3 generic queries returned no candidates and no facts in hybrid chat. Paired validator benchmark wall time 18.29 s, max RSS 156256 KiB, zero process swaps, exit 0. This is validator eligibility, not Recall@5, ranking quality or chatbot accuracy. 121/486 fallback rows still exclude the labeled target; subsequent fusion cannot recover an ineligible target without additional evidence-based validation changes. No independent held-out set, live FS, or production deployment tested. CSV output exists locally; upload/row-level verification pending.


### Baseline-preserving hybrid fusion — audit subfase 3.5.6C

The revised hybrid_retriever preserves the primary lexical ranking under the 3.5.6B validator. Generate a lexical top-20 pool with the existing query preprocessing, retain only eligible IDs, and backfill from eligible IDs if a truncated pool lacks enough eligible hits. The relative cutoff is calculated from the best eligible lexical score. A secondary lexical view uses the revised noise and unit normalization, and appends only distinct eligible IDs into remaining top-5 slots. Dense top-10 retrieval runs only if slots remain; append distinct eligible dense hits, never evict lexical results. Lexical min .25, relative .75, dense min .50 remain unchanged. Dense failure returns the identical revised lexical list. No automatic product selection from ranking, no bypass of candidate eligibility, and no production activation. The top-20/top-10 pool sizes are provisional engineering choices, not calibrated optima.

Baseline preservation here means the validated primary lexical list under the same current validator; it does NOT guarantee preservation of every candidate from unrestricted lexical raw or the existing lexical service. The earlier eligibility audit still excludes the target in 121/486 fallback rows; fusion cannot repair that exclusion. The secondary view may consume slots previously available to dense, so dense augmentation must be measured rather than assumed. Candidate pool broadening alone is not necessarily a quality gain since the retriever scores the whole catalog.

Eight new deterministic test methods in tests/test_baseline_preserving_fusion.py cover primary order, secondary recovery, dense append, full lexical bypass, incompatible score cutoff, pool backfill, identical degraded fallback, unknown/spec protection and zero K (eight methods total, some combine checks). Verified on reviewer VPS (team-reported): 8/8 fusion methods in 0.004 s and 117/117 total methods in 2.084 s, no failures/errors/skips.

Run on reviewer VPS:

```bash
python -m compileall -q app runtime tests evaluation experiments
python -m unittest discover -s tests -p "test_baseline_preserving_fusion.py" -v
python -m unittest discover -s tests -v
HF_HUB_OFFLINE=1 /usr/bin/time -v python evaluation/run_fusion_benchmark.py
```

The paired fusion runner evaluates 949 historical rows x three methods (primary lexical, revised lexical, revised hybrid), all using the revised validator. It verifies lexical prefix preservation, no duplicate or ineligible candidates and top-5 size, counts secondary and dense target recovery separately, and reports Recall@K/MRR@5 per split. Output fusion_benchmark_metrics.csv, fusion_benchmark_predictions.csv and fusion_benchmark_checks.csv. It does not overwrite earlier retrieval benchmark CSVs. Per-row timing excludes shared eligibility for lexical views but includes it in hybrid, so do not compare those timings as fair end-to-end latency. API latency and full product resolution rebenchmark belong to 3.5.7. Historical synthetic labels used during development are not independent held-out validation. Negative regression and actual API dense contribution must be rechecked; no results claimed before execution.


Subfase 3.5.6C actual paired ablation (team-reported VPS output): 949 historical rows x 3 methods = 2847 evaluations, all lexical prefixes preserved, no duplicate/ineligible/top-K invariant violation. Official primary/revised lexical/revised hybrid all R@1 .6605351, R@3 .6872910, R@5 .6956522 (416/598), MRR@5 .6747213, empty rate .2892977. Grouped all R@1 .7407407, R@3 .7777778, R@5 .7863248 (276/351), MRR@5 .7599715, empty rate .2079772. Secondary target recovery 0/949, dense target recovery 0/949. Dense added candidates on 2 official rows and 1 grouped row (not target recovery). Target eligibility 422/598 and 276/351; primary lexical finds 692/698 eligible targets across both splits, with six eligible misses and 251 ineligible targets. Split aggregate is descriptive, not independent samples. Negative evaluation using actual MiniLM/FAISS mock hybrid returned zero candidates and facts on five unknown, four wrong-volume and three generic diagnostic queries. Benchmark wall 47.76 s, peak RSS 1010608 KiB, CPU 142%, zero process swaps, exit 0. This is technical fusion acceptance, not evidence of incremental target ranking benefit or production readiness. Improvements over original filtered retrieval arise primarily from revised eligibility, not secondary/dense fusion. Current evidence supports retaining lexical as the default; final full product resolution, API latency/peak RSS and guardrails rebenchmark remain pending for 3.5.7. Historical synthetic data were used during development; no independent held-out evaluation or live FS/Gemini acceptance. CSVs generated locally; remote verification pending. No production activation.


### Post-revision benchmark — audit subfase 3.5.7

No runtime algorithm changes. New runners preserve original benchmark evidence in evaluation/ and write new outputs to evaluation/post_revision/.

1. Compile and execute all 117 regression methods.
2. Stop only isolated staging port 8004 before standalone benchmarks. Run HF_HUB_OFFLINE=1 /usr/bin/time -v python evaluation/run_post_revision_resolution.py. Same historical forced-price ContextBuilder protocol as baseline: 949 rows x lexical/hybrid, mock BR03/umum, no Gemini. Output full predictions, errors, metrics, source/catalog SHA256 and Git HEAD metadata. Compare against the original product_resolution_metrics.csv or preserved before-alias-fix copy. Target coverage includes correctly resolved products and target in top five confirmation candidates. Wrong automatic resolutions must be separately counted; historical single-ID labels are not independently adjudicated.
3. Run HF_HUB_OFFLINE=1 python evaluation/run_new_query_diagnostics.py. Twelve newly authored positive queries and six negative queries per mode via ChatService.chat with mock data and LLM off. Report exact historical normalized-text overlap, coverage, wrong resolution, negative candidates and facts. This is a developer-authored diagnostic set, not independent real-user held-out validation. A nonzero exit indicates a wrong automatic resolution or negative facts; other misses remain in the CSV for review.
4. Start isolated one-worker Uvicorn loopback port 8004 with DATA_MODE=mock, RETRIEVAL_MODE=lexical, GEMINI_API_KEY='', HF_HUB_OFFLINE=1, --env-file .env. Wrap server in /usr/bin/time -v -o evaluation/post_revision/uvicorn_lexical_resources.txt. In a second terminal export AI_SERVICE_KEY privately from .env, inspect health, run AI_BASE_URL=http://127.0.0.1:8004 python evaluation/run_post_revision_latency.py. Stop only this staging server with Ctrl+C to obtain peak process RSS.
5. Repeat with RETRIEVAL_MODE=hybrid and uvicorn_hybrid_resources.txt. Same six workload cases, 60 measured requests each at concurrency 1/2/4, 180 per mode, one warmup per case. Nanosecond counter and clock diagnostics are recorded; clock resolution is not guaranteed to improve. Timing remains a bounded mock benchmark, not production capacity.
6. On healthy hybrid staging, run POST_REVISION=1 AI_BASE_URL=http://127.0.0.1:8004 python evaluation/run_hybrid_api.py and POST_REVISION=1 AI_BASE_URL=http://127.0.0.1:8004 python evaluation/run_guardrails.py. Separate output paths preserve existing CSVs. Require all 12 mandatory API cases and 23 guardrail cases to pass; dense contribution is measured, not assumed beneficial.
7. Stop staging with Ctrl+C; inspect resource files and git status. Keep prior evidence intact. Do not publish secrets or .env. Report before/after quality, safety and latency, actual clock anomalies, peak process RSS, and observed dense contribution. Suggested engineering bounds P95 <500ms, P99 <1000ms, peak process RSS <1.5GiB, no semantic/HTTP errors. These are not a formal SLA or proof of memory compliance in Docker.

All post-revision execution pending reviewer VPS. Retain lexical default unless evidence supports changing it. Historical synthetic data were used during rule development, mock facts only, no live FS/Gemini/container acceptance; production untouched.


#### Post-revision results — partial acceptance, reviewer VPS

Team-reported execution at db382a2332170a3de13189db81faa3b917890c5a: 117/117 regression methods in 2.456 s. Historical forced-price resolution, 1898 evaluations, zero wrong automatic resolutions (previously four per mode). Official lexical correct/wrong resolved, target in top5, wrong candidates, empty: 226/0/364/5/3; hybrid 226/0/287/3/82. Grouped lexical 107/0/242/1/1; hybrid 107/0/203/1/40. Coverage official lexical 590/598 (98.66%), hybrid 513/598 (85.79%); grouped lexical 349/351 (99.43%), hybrid 310/351 (88.32%). Hybrid coverage improved from 304/598 and 188/351, but misses lexical parity. Hybrid empty rows 449 -> 122. Source SHA256 9729e69229fce9996e74a1d8a1f1a1e69af944ba9cb9bd3f8b843d7757d90859; catalog SHA256 68c1a9dc5ead931f9c631b515d9cc78711b478bf66ffb04c049ec2c6bba001ad.

New developer-authored chat diagnostics: both modes 12/12 positive; hybrid 6/6 negative, lexical 1/6 negative. Lexical suggests incompatible candidates for impossible oil volume, tire size, battery voltage/capacity, unknown SKU and unknown residual identity; no facts automatically returned in these five cases. Exact historical normalized-text overlaps zero per mode; not independent held-out validation. This demonstrates a candidate-safety tradeoff, not a benefit attributable specifically to dense retrieval.

Post-revision API 360/360 semantic checks, 12/12 required hybrid acceptance, 22/22 exploratory responses pass, four dense additions across two query texts and two endpoints; 23/23 guardrails. Nominal lexical P95 at concurrency 1/2/4: 8.57/24.20/35.33 ms; hybrid 40.20/86.61/216.40 ms. P99 at concurrency 4: 39.58 and 227.58 ms. Throughput at concurrency 4: 200.00 and 88.24 req/s. Performance metrics provisional: nonpositive duration samples 25/180 lexical and 48/180 hybrid, despite advertised 1 ns clock resolution. Sleep diagnostic (200 samples per clock, requested 2 ms): perf_counter_ns zero negatives, monotonic_ns one negative, time_ns two negatives, CLOCK_MONOTONIC_RAW one negative; durations frequently quantized in roughly 4 ms increments. Root cause not verified; no clock demonstrated reliable per-request timing. Do not discard anomalous samples or claim SLA compliance. Lexical Uvicorn peak RSS 185236 KiB, no swaps; hybrid resource report remains empty. Hybrid peak RSS and reliable latency acceptance unresolved. Standalone fusion peak RSS is not a replacement. CSVs and metadata reported locally, remote evidence verification pending. No runtime changes or production activation. Before final architecture acceptance, consider validating lexical fallback with explicit identity/specification checks and binding confirmed IDs to offered candidates, rather than attributing validator benefits to MiniLM/FAISS.


#### Subfase 3.5.7 resource recheck and benchmark closure

Reviewer VPS team-reported resource evidence, 2026-12-16T09:22:27+00:00: staging Uvicorn PID 766778, loopback port 8004, one worker, after an additional 180/180 successful hybrid API workload requests. /proc/PID/status VmHWM=1038668 KiB (0.9905 GiB), VmRSS=1038668 KiB, VmSwap=0 KiB, VmSize=3953328 KiB, VmPeak=4018864 KiB, Threads=23; ps lifetime CPU 21.5%, host memory 12.7%. Peak process RSS below the provisional 1.5 GiB engineering target. Lexical prior peak RSS 185236 KiB (180.89 MiB); hybrid approximately 5.61x lexical. Measurements are from separate staging processes and not Docker cgroup memory compliance. VmSize/VmPeak are virtual memory, not physical RAM.

Additional hybrid recheck P95 concurrency 1/2/4: 28.20/100.14/229.71 ms; P99 40.92/116.20/236.01 ms; 180/180 semantic checks. These timing results remain provisional due to previously documented VPS clock anomalies. The original hybrid baseline latency CSVs were overwritten by the recheck before backup; the subsequent resource_recheck copies contain recheck data, not original baseline. Original aggregate metrics survive in prior terminal evidence, original per-request samples are not verified recoverable. Do not label overwritten files as pre-revision baseline.

Benchmark execution is complete with explicit limitations: historical resolution parity targets not achieved by hybrid; lexical negative diagnostics 1/6; reliable latency acceptance unresolved; both process memory targets met. No production readiness claim, no independent held-out generalization claim. Evidence remains team-reported and local CSV publication/verification pending for 3.5.8. No runtime or deployment changes.


### End-to-end RAG acceptance — audit subfase 3.6 (mock + live Gemini)

The evaluation runner `evaluation/run_e2e_rag.py` targets isolated HTTP loopback port 8004 only, requires healthy mock hybrid with LLM enabled, and never sends the AI service key to another host. It expects the known dense augmentation query "harga Federal Oil motor" to append OLI-0009, based on the published post-revision API evidence. Dense origin is inferred from the lexical-prefix ordering invariant and retrieval_trace counters. It first requires needs_clarification with no facts/sources and deterministic generation. Only if the observed dense candidate is present does the test client explicitly confirm it. It compares confirmed /retrieve (deterministic reference, LLM bypass) with confirmed /chat (live configured Gemini), requiring identical structured facts and sources and exact membership in approved answer templates, plus generation=llm_validated. Confirmation recomputes hybrid suggestions; this is a two-turn flow, not single-request automatic dense selection. Exact-SKU stock and discount controls exercise generation independently. Unknown, wrong volume, OOS and invalid confirmations must return no facts/candidates and deterministic generation.

Expected 12 checks: 3 dense suggestion/confirmation/generation, 4 stock/discount reference/live, 5 negative cases. Up to 3 external Gemini calls on the normal passing path. A validated fallback is safe behavior but fails the live-generation acceptance criterion; no quota or model availability assumptions. All output is timestamped under evaluation/e2e_rag/ with mock request/response JSON, health, CSV and summary; no key or headers saved. Execution pending. Do not publish live FS responses or credentials.

Run from the reviewer service directory using its existing CPU dense environment. Confirm GEMINI_API_KEY and GEMINI_MODEL in .env are configured privately for an available model; do not print values of keys. Clear inherited GEMINI_API_KEY/GEMINI_MODEL overrides so --env-file can load the intended settings. Start only the isolated staging process:

```bash
unset GEMINI_API_KEY GEMINI_MODEL
DATA_MODE=mock RETRIEVAL_MODE=hybrid HF_HUB_OFFLINE=1 \
python -m uvicorn app.main:app --env-file .env --host 127.0.0.1 --port 8004 --workers 1
```

In a second terminal with the same virtualenv and working directory, export AI_SERVICE_KEY privately from .env, inspect /health, then run:

```bash
AI_BASE_URL=http://127.0.0.1:8004 python evaluation/run_e2e_rag.py
```

Inspect results.csv and summary.json in the printed run directory. Record generation failures rather than treating deterministic fallback as proof of live Gemini. This is mock-data live generation acceptance only; no live FS, hybrid Docker deployment or reviewer sign-off. An authorized live FS acceptance must be scoped separately (including permission to send any relevant answer templates to Gemini). No production change.


#### 3.6.1 actual mock hybrid + live Gemini acceptance

Team-reported VPS run 20261216T093422750639Z: 12/12 checks passed, healthy before/after, mock data, effective hybrid, dense available, LLM enabled. Query "harga Federal Oil motor" returned four lexical candidates OLI-0006/0005/0008/0007 followed by dense-added OLI-0009; deterministic clarification, no facts or sources. Explicit simulated confirmation of OLI-0009 yielded ready deterministic /retrieve and ready llm_validated /chat with identical facts and sources: Federal Oil Full Synthetic 0.8 L, synthetic selling price IDR 76500, mock_products.csv. Actual answer: "Harga daftar Federal Oil Full Synthetic 0.8 L adalah Rp76.500. Data simulasi, bukan informasi aktual UMKM." Stock and discount exact-ID controls also passed deterministic reference and live validated generation (three successful live calls total, no fallback). Five negative checks (unknown, impossible volume, OOS, invalid and wrong confirmation) passed without facts/candidates or LLM generation. Dense origin inferred from lexical-prefix invariant and trace counters, not per-candidate provenance; no measured incremental target recall claim. This is a multi-request mock-data RAG acceptance with real configured Gemini and constrained answer selection, not free-form generation, live FS, Docker hybrid or production acceptance. Run artifacts local at evaluation/e2e_rag/20261216T093422750639Z/; publication pending. Previous 117/117 regression result remains historical; fresh post-pull regression output not shown in this run. Exact Gemini model identifier not shown in submitted terminal evidence. No runtime changes.
