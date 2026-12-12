"""Live fallback demo: inject failures and show the chain degrade gracefully (never to an ungrounded answer).
   python scripts/demo_fallback.py [--api URL]"""
import argparse

from _common import Client, Tee

ap = argparse.ArgumentParser(); ap.add_argument("--api"); ap.add_argument("--fake", action="store_true"); a = ap.parse_args()
out, c = Tee("fallback_transcript.txt"), Client(a.api, a.fake)
Q = "What does error E-5302 mean?"
SCEN = [("No failure (baseline)", {}), ("v2 re-ranker crashes", {"fail_reranker": True}),
        ("v2 retriever hangs > 3 s (timeout)", {"slow_retriever": True}), ("Dense index unavailable", {"fail_dense": True}),
        ("Primary model returns 5xx", {"fail_primary_model": True}), ("Primary model times out", {"slow_llm": True}),
        ("BOTH models down / bad key", {"fail_all_models": True}),
        ("Retriever AND both models down", {"fail_reranker": True, "fail_dense": True, "fail_all_models": True})]
out("MODE:", "SIMULATED LLM provider (no OpenRouter key)" if getattr(c, "simulated", False) else "live OpenRouter")
c.set_version("v2")
for name, f in SCEN:
    r = c.ask(Q, version="v2", faults=f)
    out(f"\n--- {name}  faults={f}")
    for t in r["trace"]:
        if "ok" in t:
            out(f"    [{t['stage']}] {t['step']:<22} {'OK ' if t['ok'] else 'FAIL'} {t.get('error', '')[:70]}"
                f"{'  (fallback)' if t.get('fallback') else ''}")
    out(f"    => status={r['status']} retriever={(r['retrieval'] or {}).get('retriever')} model_used={(r['route'] or {}).get('model_used')}"
        f" cited={[x['doc_id'] for x in r['citations']]} {r['latency_ms']['total']}ms")
    out(f"    answer: {r['answer'][:130]!r}")
