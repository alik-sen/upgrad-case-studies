import pytest

from conftest import FakeLLM


def test_unknown_version_rejected(asst):
    with pytest.raises(ValueError):
        asst.set_version("v9")
    with pytest.raises(ValueError):
        asst.ask("hello", version="v9")


def test_rollback_changes_executed_pipeline(asst):
    q = "What does error E-4021 mean?"
    asst.set_version("v2")
    r2 = asst.ask(q)
    prev = asst.set_version("v1")
    r1 = asst.ask(q)
    assert prev == "v2" and asst.version == "v1"
    assert r2["retrieval"]["retriever"] == "hybrid_rerank" and r1["retrieval"]["retriever"] == "dense"
    assert r2["pipeline_version"] == "v2" and r1["pipeline_version"] == "v1"
    assert [h["chunk_id"] for h in r1["retrieval"]["hits"]] != [h["chunk_id"] for h in r2["retrieval"]["hits"]]
    asst.set_version("v2")
    assert asst.ask(q)["retrieval"]["retriever"] == "hybrid_rerank"       # roll-forward works too


def test_rollback_leaves_index_intact(asst):
    n = len(asst.index)
    asst.set_version("v1")
    asst.set_version("v2")
    assert len(asst.index) == n
