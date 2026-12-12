"""Live rollback demo: v2 -> v1 -> v2 on the SAME queries, showing retrieval behaviour actually change.
   python scripts/demo_rollback.py [--api http://localhost:8000]"""
import argparse

from _common import Client, Tee

ap = argparse.ArgumentParser(); ap.add_argument("--api"); ap.add_argument("--fake", action="store_true"); a = ap.parse_args()
out, c = Tee("rollback_transcript.txt"), Client(a.api, a.fake)
QS = ["What does error E-4021 mean?", "How long do I hold the reset button on my NW-R200?",
      "The router's status light is red and I've no internet at all", "How many alert rules can I create on the Standard plan?"]


def show(label):
    out(f"\n===== {label}: active version = {c.active()} =====")
    for q in QS:
        r = c.ask(q, model="haiku")
        ret = r["retrieval"]
        out(f"Q: {q}\n   pipeline={r['pipeline_version']} retriever={ret['retriever']} top_score={ret['top_score']} conflicts={len(ret['conflicts'])}"
            f"\n   top3={[ (h['doc_id'], h['score']) for h in ret['hits'][:3]]}\n   answer: {r['answer'][:150]!r}")


out("MODE:", "SIMULATED LLM (no OpenRouter key)" if getattr(c, "simulated", False) else "live OpenRouter")
c.set_version("v2"); show("BEFORE (v2 in production)")
out("\n>>> ROLLBACK:", c.set_version("v1"))
show("AFTER ROLLBACK (v1)")
out("\n>>> ROLL FORWARD:", c.set_version("v2"))
show("RESTORED (v2)")
