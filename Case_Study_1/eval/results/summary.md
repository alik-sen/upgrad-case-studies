# Evaluation summary (all)

config hash `6da1b873`, mode `offline-extractive`

| metric | v1 (all, thr=0.64) | v2 (all, thr=0.875) |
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
