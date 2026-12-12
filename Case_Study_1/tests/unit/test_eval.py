import json
from collections import Counter
from pathlib import Path

import pytest

from eval.metrics import gate_confusion, percentile, point_covered, precision_at_k, rate, recall_at_k, reciprocal_rank
from eval.run_eval import RESULTS, config_hash
from src.ingest import load_docs


def test_precision_recall_mrr_hand_computed():
    ret = ["A", "X", "B", "Y", "Z"]
    rel = {"A", "B", "C"}
    assert precision_at_k(ret, rel, 5) == pytest.approx(2 / 5)
    assert precision_at_k(ret, rel, 1) == 1.0
    assert recall_at_k(ret, rel, 5) == pytest.approx(2 / 3)
    assert recall_at_k(ret, rel, 1) == pytest.approx(1 / 3)
    assert reciprocal_rank(["X", "Y", "B"], rel) == pytest.approx(1 / 3)
    assert reciprocal_rank(["X"], rel) == 0.0


def test_percentile_nearest_rank():
    v = list(range(1, 101))
    assert percentile(v, 95) == 95 and percentile(v, 50) == 50 and percentile([], 95) == 0.0
    assert percentile([5.0], 95) == 5.0


def test_gate_confusion_and_rate():
    recs = [dict(must_refuse=False, gate_pass=True), dict(must_refuse=False, gate_pass=False),
            dict(must_refuse=True, gate_pass=True), dict(must_refuse=True, gate_pass=False), dict(must_refuse=True, gate_pass=False)]
    g = gate_confusion(recs)
    assert g["false_idk"] == 1 and g["unsupported_answered"] == 1
    assert g["false_idk_rate"] == 0.5 and g["unsupported_answer_rate"] == pytest.approx(1 / 3)
    assert rate(1, 0) == 0.0


def test_point_coverage():
    assert point_covered("Power-cycle the modem for 30 seconds.", "First power-cycle the modem for 30 seconds then retry")
    assert not point_covered("Power-cycle the modem for 30 seconds.", "Replace the fan module")


def test_golden_set_schema_and_balance(golden):
    assert len(golden) == 100
    assert Counter(g["category"] for g in golden) == {"paraphrased": 20, "error_code": 16, "wiki_howto": 12, "ticket_derived": 12,
                                                      "multi_source": 8, "conflict": 8, "multi_turn": 4, "unanswerable": 14,
                                                      "access_tier": 6}
    ids = {d.id for d in load_docs()}
    for g in golden:
        assert set(g["expected_source_ids"]) <= ids and set(g["forbidden_source_ids"]) <= ids and set(g["conflict_docs"]) <= ids
        assert g["must_refuse"] == (g["category"] in ("unanswerable", "access_tier"))
        assert bool(g["expected_source_ids"]) != g["must_refuse"]
    assert len({g["id"] for g in golden}) == 100


def test_split_is_a_disjoint_60_40_stratified(golden):
    assert Counter(g["split"] for g in golden) == {"tune": 60, "heldout": 40}
    for cat in {g["category"] for g in golden}:
        assert any(g["split"] == "heldout" for g in golden if g["category"] == cat)
        assert any(g["split"] == "tune" for g in golden if g["category"] == cat)


def test_every_expected_answer_point_exists_in_an_expected_doc(golden):
    text = {p.stem: p.read_text().lower() for p in Path("data/synthetic").rglob("*.md")}
    for g in golden:
        for pt in g["expected_answer_points"]:
            assert any(pt.lower() in text[d] for d in g["expected_source_ids"]), (g["id"], pt)


def test_committed_results_are_not_stale(cfg):
    """Stale-threshold guard: the newest result for each version must have been produced by the CURRENT config.
    If this fails, re-run `python -m eval.run_eval --version both --split heldout` (and --split tune)."""
    files = sorted(RESULTS.glob("*_v?_heldout.json"))
    assert files, "no held-out evaluation results committed"
    latest = {}
    for f in files:
        d = json.loads(f.read_text())
        latest[d["version"]] = d
    assert set(latest) == {"v1", "v2"}
    for v, d in latest.items():
        assert d["config_hash"] == config_hash(cfg), f"{v} results stale: config changed since evaluation"
