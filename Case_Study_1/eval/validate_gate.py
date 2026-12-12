"""Out-of-sample check of the confidence gate on 24 fresh questions (12 answerable, 12 out-of-corpus) that were
never used for tuning.   python -m eval.validate_gate"""
import copy
import json

from src.index import Index, load_config
from src.query import analyze
from src.retrieve import Retriever

from .run_eval import RESULTS, ROOT


def run(min_cov):
    cfg = copy.deepcopy(load_config())
    cfg["versions"]["v2"]["min_coverage"] = min_cov
    idx = Index()
    r = Retriever(idx, cfg)
    recs = [json.loads(l) for l in open(ROOT / "eval" / "gate_validation.jsonl")]
    fi = ua = na = nr = 0
    for x in recs:
        res = r.retrieve(analyze(x["question"], None, idx.code_product), "v2")
        if x["must_refuse"]:
            nr += 1; ua += res.passes_gate
        else:
            na += 1; fi += (not res.passes_gate)
    return dict(min_coverage=min_cov, false_idk=f"{fi}/{na}", unsupported_answered=f"{ua}/{nr}")


if __name__ == "__main__":
    cur = load_config()["versions"]["v2"].get("min_coverage", 0.0)
    out = dict(score_gate_only=run(0.0), score_plus_coverage=run(cur))
    (RESULTS / "gate_validation.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))
