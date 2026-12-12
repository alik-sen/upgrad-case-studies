"""v1 and v2 must produce REAL, distinct behaviour on the same fixture (not a cosmetic version bump)."""
import json
from pathlib import Path

from conftest import FakeLLM
from src.query import analyze

FIX = ["What does error E-4021 mean?", "What does error E-7044 mean?", "Fix for L-2010", "C-512 on my NW-CLOUD-STD, how do I fix it?",
       "How long do I hold the reset button on my NW-R200?", "The router's status light is red and I've no internet at all"]


def run(asst, q, v):
    return asst.retriever.retrieve(analyze(q, None, asst.index.code_product), v)


def test_same_fixture_different_rankings_and_scores(asst):
    diffs = 0
    for q in FIX:
        a, b = run(asst, q, "v1"), run(asst, q, "v2")
        assert a.retriever == "dense" and b.retriever == "hybrid_rerank"
        diffs += [h.chunk_id for h in a.hits] != [h.chunk_id for h in b.hits]
        assert a.top_score != b.top_score
    assert diffs >= 3


def test_v2_ranks_the_right_error_chunk_first_where_v1_does_not(asst):
    wins = losses = 0
    for code in ("E-4021", "E-4107", "E-5302", "E-7010", "E-7305", "L-1001", "L-2203", "C-501", "C-703", "C-905"):
        q = f"What does error {code} mean?"
        t1 = code in run(asst, q, "v1").hits[0].text
        t2 = code in run(asst, q, "v2").hits[0].text
        wins += (t2 and not t1)
        losses += (t1 and not t2)
    assert wins >= losses and wins >= 1, (wins, losses)


def test_v2_flags_conflicts_v1_silently_picks(asst):
    q = "How many alert rules can I create on the Standard plan?"
    assert run(asst, q, "v1").conflicts == []
    c = run(asst, q, "v2").conflicts
    assert c and any(d["version"] == "6.9" for d in c[0]["docs"]) and any(d["version"] == "7.2" for d in c[0]["docs"])


def test_rollback_sequence_restores_v1_output_exactly(asst):
    q = "What does error E-4021 mean?"
    before = [h.chunk_id for h in run(asst, q, "v1").hits]
    asst.set_version("v2"); asst.ask(q)
    asst.set_version("v1")
    after = [h.chunk_id for h in asst.retriever.retrieve(analyze(q, None, asst.index.code_product), asst.version).hits]
    assert before == after


def test_end_to_end_answers_differ_in_trace_between_versions(make_assistant):
    q = "How long do I hold the reset button on my NW-R200?"
    r1 = make_assistant(FakeLLM("good")).ask(q, version="v1", api_key="k")
    r2 = make_assistant(FakeLLM("good")).ask(q, version="v2", api_key="k")
    assert r1["retrieval"]["conflicts"] == [] and r2["retrieval"]["conflicts"]
    assert "Documentation conflict" in r2["answer"] and "Documentation conflict" not in r1["answer"]
