# LLM-mode golden-set run (v2, all 100 records, router = auto)

Config hash `6da1b873`; generation: temperature 0.1, max_tokens 1500, reasoning effort low. Live OpenRouter calls to Claude Haiku 5.5 / Sonnet 5.5, key supplied via environment for this run only (never stored). Raw per-question rows: `20261212-080348_6da1b873_v2_all.json`.

## Outcome

| | count |
|---|---|
| Questions | 100 |
| Refused at the confidence gate (no LLM call) | 35 |
| Reached the LLM | 65 |
| Ended with a validated, cited LLM answer | 65 (extractive fallbacks: 0) |
| API/HTTP errors or timeouts | 0 |
| Clean on first attempt | 56 |
| Needed strict regeneration and/or model switch before passing the grounding validator | 9 (G003, G006, G026, G028, G035, G073, G074, G078, G079) |
| Switched to the other model | 2 |
| Model that produced the final answer | Haiku 44, Sonnet 21 |

The 9 regenerations are the grounding validator working as designed: it rejected an unsupported sentence (typically meta-commentary), the pipeline regenerated or switched model, and the second attempt passed. No answer that failed validation was ever delivered.

## Performance of this run

* End-to-end latency for LLM-answered questions: P50 3367 ms, P95 10372 ms (includes retrieval ~0.8 s).
* Tokens: 126574 total; OpenRouter-reported cost $0.144 for the whole run (including regenerations).
* Retrieval metrics are unchanged from the offline run (same retriever): Recall@5 0.939, Hit@1 0.95.
* Answer-point coverage (all expected fix steps/values appear in the answer text, fuzzy 60% word match): **0.5** (extractive baseline 0.588). Simulated deflection 0.5, simulated agent override 0.5. Coverage is a strict proxy: paraphrased or condensed LLM answers can miss the word-overlap test while still being correct, and false refusals at the gate count against it (15/80).

## Coverage by category

| category | covered / answerable |
|---|---|
| paraphrased | 9/20 |
| error_code | 9/16 |
| wiki_howto | 0/12 |
| ticket_derived | 12/12 |
| multi_source | 0/8 |
| conflict | 8/8 |
| multi_turn | 2/4 |

## What this does NOT show

* Citation validity is enforced by the validator (every delivered sentence has an existing cite, numbers/codes appear in the cited source, lexical support >= 50%); there is no independent LLM-judge or human grading of answer correctness.
* One run, one sample per question, temperature 0.1: expect small run-to-run variation (the failed first run is why max_tokens was raised, see README).
