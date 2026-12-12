"""Model-router demo: policy decisions across simple / risky / multi-step / conflicting queries.
   python scripts/demo_router.py [--api URL]"""
import argparse

from _common import Client, Tee

ap = argparse.ArgumentParser(); ap.add_argument("--api"); ap.add_argument("--fake", action="store_true"); a = ap.parse_args()
out, c = Tee("router_transcript.txt"), Client(a.api, a.fake)
QS = ["What does error E-4021 mean?", "Fix for L-2010", "Which Wi-Fi channels should I use on 2.4 GHz?",
      "How do I factory reset my NW-R200?", "How do I update the firmware on my NAS?",
      "How do I set up the NAS initially and also what does a solid amber bay light mean?",
      "How long do I hold the reset button on my NW-R200?", "How many alert rules can I create on the Standard plan?"]
out("MODE:", "SIMULATED LLM (no OpenRouter key)" if getattr(c, "simulated", False) else "live OpenRouter")
out("Policy: score>=2 -> Sonnet 5.5 (high-risk action +2, multi-hop +2, conflicting versions +2, low margin +1, injection +1); else Haiku 5.5\n")
tally = {"haiku": 0, "sonnet": 0}
for q in QS:
    r = c.ask(q, model="auto", version="v2")
    m = r["route"]["model"] if r["route"] else "n/a"
    tally[m] = tally.get(m, 0) + 1
    out(f"{m.upper():<7} | {q}\n         reason: {r['route']['reason'] if r['route'] else 'abstained'}")
out("\nsplit:", tally)
out("\nManual override (dropdown) beats the policy:")
r = c.ask("How do I factory reset my NW-R200?", model="haiku")
out("  forced haiku ->", r["route"]["model"], "|", r["route"]["reason"])
