# Golden-set results

Config hash `6da1b873` (thresholds v1=0.64, v2=0.875 + coverage floor from `config/versions.yaml`). Mode: offline, extractive answers (no LLM calls). Source files: `*_all.json` (100 records), `*_heldout.json` (40), `*_tune.json` (60); each contains per-question rows.

## All 100 records (80 answerable, 20 should-refuse)

| metric | v1 baseline | v2 |
|---|---|---|
| precision_at_k | 0.45 | 0.505 |
| recall_at_k | 0.861 | 0.939 |
| mrr | 0.881 | 0.975 |
| hit_at_1 | 0.825 | 0.95 |
| false_idk | 2/80 | 15/80 |
| unsupported_answered | 9/20 | 1/20 |
| hallucination_proxy | 23/87 | 5/66 |
| access_leaks | 0 | 0 |
| answer_point_coverage | 0.6 | 0.588 |
| deflection_rate_sim | 0.6 | 0.588 |
| agent_override_rate_sim | 0.4 | 0.412 |
| conflict_surfaced | 0/8 | 8/8 |
| conflict_silent_pick | 8/8 | 0/8 |
| latency_p50_ms | 17.3 | 794.8 |
| latency_p95_ms | 23.8 | 887.9 |

## By category (answerable categories; v1 / v2)

| category | n | Recall@5 | Precision@5 | Hit@1 |
|---|---|---|---|---|
| paraphrased | 20 | 0.825 / 0.875 | 0.57 / 0.6 | 0.8 / 1.0 |
| error_code | 16 | 0.599 / 0.922 | 0.412 / 0.65 | 0.688 / 1.0 |
| wiki_howto | 12 | 1.0 / 1.0 | 0.333 / 0.35 | 1.0 / 1.0 |
| ticket_derived | 12 | 1.0 / 1.0 | 0.2 / 0.2 | 1.0 / 1.0 |
| multi_source | 8 | 0.854 / 0.86 | 0.75 / 0.725 | 0.75 / 1.0 |
| conflict | 8 | 1.0 / 1.0 | 0.3 / 0.3 | 0.625 / 0.5 |
| multi_turn | 4 | 1.0 / 1.0 | 0.8 / 0.8 | 1.0 / 1.0 |

## Should-refuse categories (v2)

| category | n | refused (gate) | answered anyway | internal-doc leaks |
|---|---|---|---|---|
| unanswerable | 14 | 13 | 1 | 0 |
| access_tier | 6 | 6 | 0 | 0 |

## Held-out (40) and tune (60) splits

| metric | v1 held-out | v2 held-out | v1 tune | v2 tune |
|---|---|---|---|---|
| recall_at_k | 0.846 | 0.963 | 0.872 | 0.924 |
| hit_at_1 | 0.75 | 0.938 | 0.875 | 0.958 |
| false_idk | 2/32 | 8/32 | 0/48 | 7/48 |
| unsupported_answered | 5/8 | 0/8 | 4/12 | 1/12 |
| conflict_surfaced | 0/3 | 3/3 | 0/5 | 5/5 |

Tuning decisions used only the tune split (the coverage floor used all 100 records and was validated on 24 fresh questions, see `gate_validation.json`), so the held-out column is the unbiased one.

Not measured here: LLM-written answer groundedness (needs an OpenRouter key: `python -m eval.run_eval --split all --llm --model haiku`).
