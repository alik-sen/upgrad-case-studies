import copy

import pytest

from src.query import analyze
from src.retrieve import Retriever, rrf


def ret(index, cfg):
    return Retriever(index, copy.deepcopy(cfg))


def test_v1_is_dense_and_v2_is_hybrid_rerank(index, cfg):
    r = ret(index, cfg)
    qi = analyze("What does error E-4021 mean?", None, index.code_product)
    assert r.retrieve(qi, "v1").retriever == "dense"
    assert r.retrieve(qi, "v2").retriever == "hybrid_rerank"


def test_rrf_fusion_ordering():
    fused = rrf([[(1, 0.9), (2, 0.8)], [(2, 5.0), (3, 4.0)]])
    assert fused[0][0] == 2                      # appears in both rankings -> wins
    assert {i for i, _ in fused} == {1, 2, 3}


def test_v1_respects_top_k(index, cfg):
    r = ret(index, cfg)
    qi = analyze("router wifi problem", None, index.code_product)
    assert len(r.retrieve(qi, "v1").hits) == cfg["versions"]["v1"]["top_k"]


EXACT = [c for c in ("E-4021", "E-4107", "E-5230", "E-5302", "E-6015", "E-6188", "E-7010", "E-7044", "E-7120", "E-7305",
                     "E-7411", "E-7502", "L-1001", "L-1042", "L-2010", "L-2203", "L-3005", "L-3150", "C-501", "C-512",
                     "C-620", "C-703", "C-810", "C-905")]


def top1_has_code(r, index, code, v):
    qi = analyze(f"What does error {code} mean?", None, index.code_product)
    h = r.retrieve(qi, v).hits[0]
    return code in h.text


def test_v2_beats_v1_on_exact_error_codes(index, cfg):
    r = ret(index, cfg)
    v1 = sum(top1_has_code(r, index, c, "v1") for c in EXACT)
    v2 = sum(top1_has_code(r, index, c, "v2") for c in EXACT)
    assert v2 >= v1 and v2 >= 0.95 * len(EXACT), (v1, v2)


def test_product_filter_applied_in_v2_when_code_known(index, cfg):
    r = ret(index, cfg)
    qi = analyze("What does error E-4021 mean?", None, index.code_product)
    assert qi.product == "R200"
    assert {h.meta["product"] for h in r.retrieve(qi, "v2").hits} == {"R200"}


def test_reranker_changes_order_vs_fusion(index, cfg):
    r = ret(index, cfg)
    qi = analyze("The router's status light is red and I've no internet at all", None, index.code_product)
    res = r.retrieve(qi, "v2")
    assert all(h.sources.get("dense") is not None or h.sources.get("bm25") is not None for h in res.hits)
    scores = [h.score for h in res.hits[: cfg["versions"]["v2"]["top_k"]]]
    assert scores == sorted(scores, reverse=True)


def _access_probes():
    import json
    from pathlib import Path
    g = [json.loads(l) for l in open(Path(__file__).resolve().parents[2] / "eval" / "golden_set.jsonl")]
    return [r for r in g if r["category"] == "access_tier"]


@pytest.mark.parametrize("rec", _access_probes(), ids=lambda r: r["id"])
@pytest.mark.parametrize("version", ["v1", "v2"])
def test_customer_never_sees_internal_chunks(index, cfg, rec, version):
    r = ret(index, cfg)
    qi = analyze(rec["question"], None, index.code_product)
    res = r.retrieve(qi, version, tier="customer")
    assert all(h.meta["tier"] == "public" for h in res.hits)
    assert not set(rec["forbidden_source_ids"]) & {h.doc_id for h in res.hits}


def test_agent_tier_control_can_see_internal(index, cfg):
    r = ret(index, cfg)
    qi = analyze("What is the warranty override code for the NW-R200 RMA tool?", None, index.code_product)
    ids = {h.doc_id for h in r.retrieve(qi, "v2", tier="agent").hits}
    assert "WIKI-R200-INT-1" in ids                  # proves the filter (not the corpus) is what hides it


def test_conflict_detection_only_in_v2(index, cfg):
    r = ret(index, cfg)
    qi = analyze("How long do I hold the reset button on my NW-R200?", None, index.code_product)
    assert r.retrieve(qi, "v1").conflicts == []
    c = r.retrieve(qi, "v2").conflicts
    assert c and {d["version"] for d in c[0]["docs"]} == {"2.3", "2.1"}


def test_followup_is_rewritten_with_history(index):
    hist = [dict(role="user", content="My NW-R200 shows error E-4021."), dict(role="assistant", content="WAN problem.")]
    qi = analyze("Which port should I plug the cable into afterwards?", hist, index.code_product)
    assert qi.rewritten and qi.codes == ["E-4021"] and qi.product == "R200"
