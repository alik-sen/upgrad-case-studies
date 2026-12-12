"""Golden-set evaluation.

  python -m eval.run_eval --version v2 --split heldout          # offline: retrieval + gate + extractive answers
  OPENROUTER_API_KEY=... python -m eval.run_eval --version v2 --split heldout --llm --model haiku   # + LLM answers

Results are written to eval/results/<timestamp>_<confighash>_<version>_<split>.json so every architecture change
leaves a dated, config-stamped record (guards against stale thresholds).
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import time
from collections import defaultdict
from pathlib import Path

import yaml

from src.faults import Faults
from src.index import Index, load_config
from src.pipeline import Assistant
from src.query import analyze
from src.retrieve import Retriever

from .metrics import gate_confusion, percentile, point_covered, precision_at_k, rate, recall_at_k, reciprocal_rank

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "eval" / "results"
GOLDEN = ROOT / "eval" / "golden_set.jsonl"


def load_golden(split: str = "all") -> list[dict]:
    g = [json.loads(line) for line in open(GOLDEN)]
    return g if split == "all" else [r for r in g if r["split"] == split]


def config_hash(cfg: dict) -> str:
    """Hash of everything that affects retrieval behaviour (versions, chunking, models)."""
    blob = json.dumps({k: cfg[k] for k in ("versions", "chunking", "embedding_model", "reranker_model")}, sort_keys=True)
    return hashlib.sha1(blob.encode()).hexdigest()[:8]


def retrieve_record(retriever: Retriever, rec: dict, version: str, k: int):
    qi = analyze(rec["question"], rec.get("history"), retriever.index.code_product)
    t = time.perf_counter()
    res = retriever.retrieve(qi, version, "customer")
    return qi, res, (time.perf_counter() - t) * 1000


def evaluate(version: str, split: str, k: int = 5, use_llm: bool = False, model: str = "auto",
             cfg: dict | None = None, index: Index | None = None, golden: list[dict] | None = None) -> dict:
    cfg = copy.deepcopy(cfg or load_config())
    cfg["versions"][version]["top_k"] = k
    index = index or Index()
    golden = golden if golden is not None else load_golden(split)
    asst = Assistant(cfg, index, log=False)
    retriever = asst.retriever
    # warm-up so model load time is not counted in latency
    retrieve_record(retriever, golden[0], version, k)
    key = os.environ.get("OPENROUTER_API_KEY") if use_llm else None
    if use_llm and not key:
        raise SystemExit("--llm requires OPENROUTER_API_KEY in the environment")

    rows = []
    for rec in golden:
        rel, forb = set(rec["expected_source_ids"]), set(rec["forbidden_source_ids"])
        qi, res, ms = retrieve_record(retriever, rec, version, k)
        ids = [h.doc_id for h in res.hits]
        pts = [p.lower() for p in rec["expected_answer_points"]]
        # chunk-level relevance: a chunk of a relevant doc only counts if it contains the expected answer text
        scored = [d if (d not in rel or not pts or any(p in h.text.lower() for p in pts)) else "!" + d
                  for d, h in zip(ids, res.hits)]
        full =asst.ask(rec["question"], rec.get("history"), api_key=key, model_choice=model, version=version,
                        use_llm=use_llm)
        answered = full["status"] in ("answered", "extractive")
        row = dict(id=rec["id"], category=rec["category"], question=rec["question"], must_refuse=rec["must_refuse"],
                   gate_pass=res.passes_gate, top_score=round(res.top_score, 3), retrieved=ids, expected=sorted(rel),
                   p_at_k=precision_at_k(scored, rel, k) if rel else None, r_at_k=recall_at_k(scored, rel, k) if rel else None,
                   rr=reciprocal_rank(scored, rel) if rel else None, top1_relevant=bool(scored and scored[0] in rel),
                   leaked=bool(forb & set(ids)) or any(h.meta["tier"] != "public" for h in res.hits),
                   conflict_surfaced=bool(res.conflicts), latency_ms=round(ms, 1), total_ms=full["latency_ms"]["total"],
                   status=full["status"], answered=answered,
                   gen_failures=sum(1 for t in full["trace"] if t.get("stage") == "generation" and t.get("ok") is False),
                   gen_violations=sum(1 for t in full["trace"] if t.get("stage") == "grounding"),
                   model_used=(full["route"] or {}).get("model_used"), route_model=(full["route"] or {}).get("model"),
                   usage=full.get("usage"), answer=full["answer"][:400], split=rec["split"])
        if rec["expected_answer_points"] and answered:
            row["covered"] = all(point_covered(p, full["answer"]) for p in rec["expected_answer_points"])
        if rec["category"] == "conflict":
            row["silent_pick"] = answered and not res.conflicts
        rows.append(row)

    ans = [r for r in rows if r["expected"]]
    answered_rows = [r for r in rows if r["answered"]]
    gc = gate_confusion([dict(must_refuse=r["must_refuse"], gate_pass=r["gate_pass"]) for r in rows])
    unsupported = [r for r in answered_rows if r["must_refuse"] or (r["expected"] and not r["top1_relevant"])]
    covered = [r for r in ans if r["answered"] and r.get("covered")]
    cats = defaultdict(list)
    for r in ans:
        cats[r["category"]].append(r)
    conf = [r for r in rows if r["category"] == "conflict"]
    lat = [r["latency_ms"] for r in rows]
    metrics = dict(
        n=len(rows), n_answerable=len(ans), k=k,
        precision_at_k=round(sum(r["p_at_k"] for r in ans) / len(ans), 3),
        recall_at_k=round(sum(r["r_at_k"] for r in ans) / len(ans), 3),
        mrr=round(sum(r["rr"] for r in ans) / len(ans), 3),
        hit_at_1=round(sum(r["top1_relevant"] for r in ans) / len(ans), 3),
        false_idk_rate=round(gc["false_idk_rate"], 3), false_idk=f'{gc["false_idk"]}/{gc["n_answerable"]}',
        unsupported_answer_rate=round(gc["unsupported_answer_rate"], 3),
        unsupported_answered=f'{gc["unsupported_answered"]}/{gc["n_refuse"]}',
        hallucination_proxy_rate=round(rate(len(unsupported), len(answered_rows)), 3),
        hallucination_proxy=f"{len(unsupported)}/{len(answered_rows)}",
        access_leaks=sum(r["leaked"] for r in rows),
        answer_point_coverage=round(rate(len(covered), len(ans)), 3), coverage_count=f"{len(covered)}/{len(ans)}",
        deflection_rate_sim=round(rate(len(covered), len(ans)), 3),
        agent_override_rate_sim=round(rate(sum(1 for r in ans if r["answered"] and not r.get("covered")) + gc["false_idk"],
                                           len(ans)), 3),
        conflict_surfaced=f'{sum(r["conflict_surfaced"] for r in conf)}/{len(conf)}' if conf else "n/a",
        conflict_silent_pick=f'{sum(bool(r.get("silent_pick")) for r in conf)}/{len(conf)}' if conf else "n/a",
        latency_p50_ms=round(percentile(lat, 50), 1), latency_p95_ms=round(percentile(lat, 95), 1),
        by_category={c: dict(n=len(v), recall=round(sum(x["r_at_k"] for x in v) / len(v), 3),
                             precision=round(sum(x["p_at_k"] for x in v) / len(v), 3),
                             hit1=round(sum(x["top1_relevant"] for x in v) / len(v), 3)) for c, v in cats.items()},
        mode="llm:" + model if use_llm else "offline-extractive",
    )
    return dict(version=version, split=split, config_hash=config_hash(cfg), threshold=cfg["versions"][version]["threshold"],
                timestamp=time.strftime("%Y-%m-%dT%H:%M:%S"), metrics=metrics, rows=rows)


def save(result: dict) -> Path:
    d = RESULTS / "llm" if result["metrics"]["mode"].startswith("llm") else RESULTS
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{time.strftime('%Y%m%d-%H%M%S')}_{result['config_hash']}_{result['version']}_{result['split']}.json"
    p.write_text(json.dumps(result, indent=1))
    return p


def table(results: list[dict]) -> str:
    keys = ["precision_at_k", "recall_at_k", "mrr", "hit_at_1", "false_idk", "unsupported_answered", "hallucination_proxy",
            "access_leaks", "answer_point_coverage", "deflection_rate_sim", "agent_override_rate_sim", "conflict_surfaced",
            "conflict_silent_pick", "latency_p50_ms", "latency_p95_ms"]
    head = "| metric | " + " | ".join(f"{r['version']} ({r['split']}, thr={r['threshold']})" for r in results) + " |"
    lines = [head, "|---|" + "---|" * len(results)]
    for k in keys:
        lines.append(f"| {k} | " + " | ".join(str(r["metrics"][k]) for r in results) + " |")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="both")
    ap.add_argument("--split", default="heldout", choices=["heldout", "tune", "all"])
    ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--llm", action="store_true")
    ap.add_argument("--model", default="auto", choices=["auto", "sonnet", "haiku"])
    a = ap.parse_args()
    cfg = load_config()
    versions = list(cfg["versions"]) if a.version == "both" else [a.version]
    index = Index()
    results = []
    for v in versions:
        r = evaluate(v, a.split, a.k, a.llm, a.model, index=index)
        print("saved", save(r))
        results.append(r)
    md = table(results)
    print(md)
    (RESULTS / "summary.md").write_text(f"# Evaluation summary ({a.split})\n\nconfig hash `{results[0]['config_hash']}`, "
                                        f"mode `{results[0]['metrics']['mode']}`\n\n{md}\n")


if __name__ == "__main__":
    main()
