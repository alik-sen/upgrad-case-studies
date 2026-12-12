# Evaluation summary (heldout)

config hash `6da1b873`, mode `offline-extractive`

| metric | v1 (heldout, thr=0.64) | v2 (heldout, thr=0.875) |
|---|---|---|
| precision_at_k | 0.413 | 0.494 |
| recall_at_k | 0.846 | 0.963 |
| mrr | 0.859 | 0.969 |
| hit_at_1 | 0.75 | 0.938 |
| false_idk | 2/32 | 8/32 |
| unsupported_answered | 5/8 | 0/8 |
| hallucination_proxy | 13/35 | 2/24 |
| access_leaks | 0 | 0 |
| answer_point_coverage | 0.562 | 0.531 |
| deflection_rate_sim | 0.562 | 0.531 |
| agent_override_rate_sim | 0.438 | 0.469 |
| conflict_surfaced | 0/3 | 3/3 |
| conflict_silent_pick | 3/3 | 0/3 |
| latency_p50_ms | 17.4 | 745.8 |
| latency_p95_ms | 23.5 | 827.7 |
