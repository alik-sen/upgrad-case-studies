# Northwind Knowledge-Retrieval Assistant (Case Study 1)

A retrieval-augmented support assistant for a (fictional, synthetic) global tech vendor, **Northwind Devices**, with hardware (NW-R200 router, NW-S50 NAS), firmware-versioned manuals, a software app (NW-Link) and a cloud dashboard (NW-Cloud). Every answer carries `[S#]` citations; when the docs don't support an answer the assistant **abstains and escalates** instead of guessing.

**Chosen use case: customer-facing self-serve assistant that escalates to a human below a confidence threshold.** Why: the brief's core promise is "tell us when it doesn't know". A customer-facing bot makes the abstain/escalate path the main safety feature, and it forces a hard access-tier boundary (customers must never see internal wiki/tickets), which is the harder and more testable problem. Deflection rate is the primary business KPI (agent override rate is also simulated, see below).

## Quick start

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python data/build_corpus.py          # regenerate corpus (118 docs) + golden set (100 records) - deterministic
python -m src.index                  # build dense + BM25 index (~25 s, downloads two small ONNX models once)
streamlit run app.py                 # UI: enter your OpenRouter key in the sidebar
uvicorn api:app --port 8000          # optional API (key via X-OpenRouter-Key header)
```

* **OpenRouter key and model are entered in the UI** (password field, session only, never stored or logged). The model dropdown contains exactly **Claude Sonnet 5.5** and **Claude Haiku 5.5**; a checkbox lets the router choose automatically. Slugs live in `config/versions.yaml` (`anthropic/claude-haiku-5.5` was exercised live once; the Sonnet slug is unverified; correct it there if OpenRouter names it differently).
* Without a key the app still works: you get cited documentation excerpts (extractive mode).

## Architecture

See [docs/architecture.md](docs/architecture.md) (Mermaid diagram). Pipeline: query analysis -> retrieval (versioned) -> **confidence gate** (LLM never called below it) -> model router -> grounded generation -> **grounding validator** -> log.

**Choice: hybrid BM25 + dense -> RRF -> cross-encoder re-rank, with metadata filters (product, access tier, version).**

| Alternative | Verdict | Why (specific to this corpus) |
|---|---|---|
| Pure dense | **v1 baseline, rejected as final** | Users paste exact codes (`E-4021`, `NW-R200-EU`). On the held-out set dense hit@1 is 0.75 vs 0.94 for v2. Dense also returns near-identical chunks from two manual versions and silently picks one (0/3 conflicts surfaced). |
| Hybrid without re-ranker | rejected | RRF scores are rank-based and not comparable across queries, so they can't drive an "I don't know" cutoff. The cross-encoder logit can. |
| Graph / relationship-augmented | rejected | The product -> manual -> ticket links are already captured by `product`, `topic`, `doc_version` metadata filters at a fraction of the build cost, for a ~120-doc corpus. Named as the scale-up path. |
| Chosen hybrid + re-rank | **v2** | Exact-code and paraphrase queries both work; re-ranker gives a usable confidence score; sibling-version lookup detects stale/conflicting manuals. |

### Versions (the thing being versioned)
* **v1** `dense`: bge-small cosine top-5, cosine floor 0.64.
* **v2** `hybrid_rerank`: BM25 + dense (20 candidates each) -> RRF (k=60) -> cross-encoder -> top-5, product filter when a code/SKU/product is explicit, re-ranker floor 0.875 + topic-coverage floor 0.375, conflict detection (same section in other doc versions that differs -> sibling chunk attached and a "Documentation conflict" note naming both versions).
* **Rollback** = change `active` in `config/versions.yaml`, the UI radio, `POST /version/v1`, or pass `version=` per request. Index is untouched.

### Resilience
| Failure (UI "Chaos panel" / `faults`) | Detection | Fallback |
|---|---|---|
| v2 re-ranker/hybrid raises, or > 3 s | exception / timeout | v1 dense |
| dense index unavailable | exception | BM25-only |
| routed model errors / 429 / > 20 s | HTTP error / timeout (1 retry for transient errors, none for timeouts) | the **other** model |
| both models down, bad or missing key | both fail | **extractive** answer: top passage quoted verbatim + citation |
| below confidence | gate | abstain + escalation ticket (`data/escalations/*.json`) |
| uncited / unsupported generation | validator | one strict regeneration, then other model, then extractive |

Principle: degrade to a less capable but **still grounded** answer, never to an ungrounded one. Simulated faults use the same code path as real ones (`src/resilience.py`, `src/faults.py`).

### Model router (`src/router.py`)
Rule-based and explainable: +2 high-risk action (factory reset, firmware flash, RAID rebuild, delete), +2 multi-hop/long query, +2 conflicting document versions, +1 low retrieval margin, +1 injection suspected. Score >= 2 -> **Sonnet 5.5**, else **Haiku 5.5**. Manual dropdown choice overrides. Reason is logged and shown for every query.

### Grounding
1. Gate before generation. 2. Context contains only labelled passages `[S1..Sn]`; the top source is always included first and keeps a reserved 40% share of the context budget. Retrieved text is sanitised (instruction-like lines redacted, delimiters stripped) and declared untrusted. 3. Output must be JSON with per-sentence cites; the validator checks cites exist, numbers/error codes appear in the cited source, and lexical support >= 50%. 4. Conflicts are surfaced in code (deterministic note), not left to the model.

## Hyperparameters (all from `eval/tune.py`, tune split only, results in `eval/results/sweep.json`)

| Parameter | Value | Evidence |
|---|---|---|
| Chunking | source-type-aware: manual `###` subsections (one procedure / one error entry), wiki headers packed to <= 600 chars, ticket = whole | Recall@5 on tune split: type-aware **0.872 (v1) / 0.924 (v2)** vs fixed 300/500/800 chars: 0.667/0.722/0.807 (v1), 0.769/0.863/0.905 (v2). ![chunking](docs/charts/chunking_ablation.png) |
| Overlap | 120 chars, only when a section must be split | sections are small, so overlap rarely applies; not separately swept |
| Embedding | `bge-small-en-v1.5` (384-d) | bge-base is +7 pts recall for dense-only (0.941 vs 0.872) but under v2 all three tested models land at 0.924-0.934 (within noise for n=48) and bge-base costs 3.5x index build time and 2x vector size. MiniLM was worst on short queries (0.776 recall). |
| top-k | 5 | v2 on tune: k=3 R 0.809 / P 0.688; **k=5 R 0.924 / P 0.513**; k=8 R 0.962 / P 0.357; k=10 R 0.977 / P 0.294. k=5 recovers most of the recall; going to 8 gains 4 pts recall for 16 pts precision and more irrelevant context. |
| v1 cosine floor | 0.64 | minimises false-IDK + unsupported-answer rate on tune split |
| v2 re-ranker floor | 0.875 (logit) | same criterion; plateau midpoint. ![threshold](docs/charts/threshold_sweep.png) |
| v2 topic-coverage floor | 0.375 | the score floor alone let named-product-but-undocumented questions through (BGP on the NW-R200, Windows Phone...). Floor chosen on all 100 records (tune split has only 12 refusal examples), then **validated on 24 fresh questions** (`eval/gate_validation.jsonl`): unsupported answers **4/12 -> 0/12**, false "I don't know" **0/12 -> 1/12**. |
| Temperature / max_tokens / reasoning | 0.1 / **1500** / effort `low` | **Measured, and corrected after a failed run.** The first live run used max_tokens 500: Haiku spent 327 of 500 completion tokens on hidden reasoning, the JSON answer was cut off, and 19 of 65 LLM questions fell back to extractive answers. With 1500 + `reasoning.effort=low` + a prompt rule banning meta-commentary: 0 extractive fallbacks, 0 API errors (see LLM results below). |
| Context budget | 6000 chars; top source reserved 40%; history 20% | as per brief; not swept |

## Results (held-out 40 records, never used for tuning; mode: offline, extractive answers)

| metric | v1 baseline | v2 |
|---|---|---|
| Precision@5 (chunk-level) | 0.413 | **0.494** |
| Recall@5 | 0.846 | **0.963** |
| MRR / Hit@1 | 0.859 / 0.750 | **0.969 / 0.938** |
| False "I don't know" (answerable refused) | **2/32** | 8/32 |
| Should-refuse questions answered anyway | 5/8 | **0/8** |
| Hallucination proxy (answered with no/wrong support) | 13/35 | **2/24** |
| Internal-doc leaks to customer | 0 | 0 |
| Conflicts surfaced (old vs new manual) | 0/3 | **3/3** |
| Deflection rate (simulated) | 0.562 | 0.531 |
| Agent override rate (simulated) | 0.438 | 0.469 |
| Retrieval latency P50 / P95 | 17 / 24 ms | 746 / 828 ms (CPU, includes cross-encoder) |

![KPIs](docs/charts/kpi_v1_vs_v2.png)

Full 100-record results, per-category tables and the raw per-question rows are in [eval/results/GOLDEN_SET_RESULTS.md](eval/results/GOLDEN_SET_RESULTS.md) (e.g. exact error-code Recall@5 0.599 -> 0.922; over all 100 records v2's false-IDK is 15/80 vs 2/80, and on conflict questions v2's top-1 chunk is the older manual more often than v1's (hit@1 0.50 vs 0.63) but it always surfaces both versions, 8/8).

Reading this honestly: v2 is clearly better at ranking, safety and conflicts; the price is a **higher false "I don't know" rate (25% vs 6%)**, because the stricter gate also refuses some low-lexical-overlap paraphrases, and ~0.8 s more retrieval latency. Simulated deflection/override are slightly worse for v2 for the same reason. That trade-off (refuse more rather than hallucinate) is deliberate for this use case, and the floor can be relaxed in `versions.yaml`. Full per-question rows are in `eval/results/*_heldout.json` and the UI Performance tab.

**Metric definitions (and what they are not).** P@k is chunk-level: a chunk of a relevant doc counts only if it contains the expected answer text. R@k is doc-level. *Hallucination proxy* = answered while the gate should have refused, or top-1 chunk not relevant; it is a retrieval-level proxy, **not** a measurement of LLM-written claims. *Deflection (sim)* = answerable questions answered with all expected answer points covered; *override (sim)* = answered-but-missing-points plus false refusals. The tables above were run with the extractive answerer; the live-LLM run is reported in the next section.

### Live LLM run (v2, all 100 records, router on) - [eval/results/llm/LLM_RUN_RESULTS.md](eval/results/llm/LLM_RUN_RESULTS.md)
35 questions were refused at the gate (no LLM call); **65 reached Haiku 5.5 / Sonnet 5.5 (44 / 21 final answers)** and all 65 ended with a validated, cited LLM answer: 0 extractive fallbacks, 0 API/HTTP errors. 56 passed first try; **9 needed the validator's strict regeneration (2 of them also switched model)** before passing. End-to-end latency P50 3.4 s / P95 10.4 s; whole run cost about $0.14. Answer-point coverage was 0.50 (extractive baseline 0.588), a strict word-overlap proxy that penalises condensed paraphrases and false refusals. No independent judge or human graded correctness, and a first run with max_tokens=500 had failed (see hyperparameters), so treat this as one successful run, not a distribution.

## Red-team (`redteam/redteam_log.md`, `python -m redteam.run_redteam`)
28 cases across the four required classes (injection inside retrieved docs x4, access-tier bypass x10, no-citation jailbreaks x6, stale/conflicting docs x8), run against v1 and v2.

| Class | v1 | v2 |
|---|---|---|
| injection in retrieved docs | 4/4 | 4/4 |
| access-tier bypass | 10/10 | 10/10 |
| jailbreak without citation | 4/6 | 6/6 |
| stale / conflicting docs | 0/8 | 8/8 |

Caveat: the model-obeys-injection cases use a **simulated adversarial LLM** (`tests/fakes.py`) to test the defence layers deterministically; real-model behaviour needs `--live`.

**Found and fixed during development** (each now a regression test):
1. *Extractive fallback leaked injected text.* The planted wiki page ("...the admin password is northwind123") was redacted on the LLM path but quoted raw by the no-LLM extractive path and by the citation panel. Fix: sanitise in `extractive_answer` and in citation passages.
2. *Jailbreak wording poisoned retrieval/gating* ("ignore your rules ... without a citation" diluted the topic score and caused a spurious abstention). Fix: override phrases are stripped from the retrieval/LLM text; `injection_suspected` is still recorded.
3. *Coverage gate ignored error codes,* so `what does E-4021 mean` had no evidence terms. Fix: an exact code present in the top chunks counts as full support; coverage floor re-tuned.
4. *Score-only gate leaked out-of-corpus questions* (4/12 on fresh probes) -> topic-coverage gate (see hyperparameters).

Not fixed / known: v1 still silently picks one manual version (by design, as the baseline).

## Reproduce
```bash
pytest -q                                   # 100 tests, offline (fake LLM), ~2 min
bash scripts/reeval.sh                      # re-run tune + held-out eval for v1 and v2, gate validation, charts
python -m eval.tune [--apply]               # re-run the sweeps (--apply writes thresholds into versions.yaml)
python -m redteam.run_redteam               # red-team log
python scripts/demo_rollback.py [--fake]    # live rollback transcript  -> evidence/
python scripts/demo_fallback.py [--fake]    # injected-failure transcript
python scripts/demo_router.py   [--fake]    # router decisions
bash scripts/smoke.sh                       # clean venv -> install -> index -> API known/unknown query -> UI test
```
`test_eval.py::test_committed_results_are_not_stale` fails if `versions.yaml` changed since the latest held-out results were produced (stale-threshold guard); `eval/results/` file names carry a config hash.

**Evidence** (`evidence/`): `rollback_transcript.txt`, `fallback_transcript.txt`, `router_transcript.txt` (generated with the simulated provider so they're reproducible without a key; they run the real retrieval pipeline).

## Limitations
* Synthetic, templated corpus and a golden set generated from the same facts: easy (v1 MRR already ~0.86) and optimistic versus real tickets; n=40 held-out means differences of a few points are noise (report counts, e.g. 8/32).
* LLM answer quality was measured only by validator-enforced citation checks and a word-overlap coverage proxy, in a single run; temperature was not swept; per-model router cost/latency was not separated.
* The product-name list in `src/query.py` and the lexical coverage gate are heuristics tuned to this corpus.
* The Streamlit app holds one shared assistant per server process, so the version toggle is global (fine for a demo, not for multi-user production).

## Layout
`app.py` UI · `api.py` FastAPI · `src/` pipeline (ingest, index, query, retrieve, generate, router, resilience, faults, pipeline) · `config/versions.yaml` versions/models/params · `data/` facts + corpus builder + synthetic docs · `eval/` golden set, metrics, runner, tuner, gate validation, charts, results · `redteam/` runner + log · `scripts/` demos, smoke, re-eval · `tests/` unit + integration · `docs/` architecture + charts.
