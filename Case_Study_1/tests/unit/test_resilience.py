import pytest

from conftest import FakeLLM
from src.faults import Faults, StageTimeout
from src.generate import LLMError
from src.resilience import Step, run_with_fallback

Q = "What does error E-4021 mean?"


def stages(r, stage):
    return [(t["step"], t["ok"]) for t in r["trace"] if t.get("stage") == stage and "ok" in t]


def test_v2_failure_falls_back_to_v1_dense(make_assistant):
    r = make_assistant(FakeLLM()).ask(Q, version="v2", api_key="k", faults=Faults(fail_reranker=True))
    assert stages(r, "retrieval") == [("v2:hybrid+rerank", False), ("v1:dense", True)]
    assert r["retrieval"]["retriever"] == "dense" and r["retrieval"]["degraded"] and r["citations"]


def test_dense_index_down_falls_back_to_bm25(make_assistant):
    r = make_assistant(FakeLLM()).ask(Q, version="v2", api_key="k", faults=Faults(fail_dense=True))
    assert stages(r, "retrieval")[-1] == ("bm25-only", True) and r["retrieval"]["retriever"] == "bm25"
    assert r["status"] in ("answered", "extractive", "abstained")


def test_retriever_timeout_falls_back(make_assistant):
    a = make_assistant(FakeLLM())
    a.cfg["timeouts"]["retrieval_s"] = 0.5
    r = a.ask(Q, version="v2", api_key="k", faults=Faults(slow_retriever=True))
    t = [x for x in r["trace"] if x.get("stage") == "retrieval"]
    assert t[0]["ok"] is False and t[0]["timeout"] is True and t[1]["ok"] is True
    assert r["latency_ms"]["total"] < 5000


def test_primary_model_error_switches_to_other_model(make_assistant):
    llm = FakeLLM("good")
    r = make_assistant(llm).ask(Q, version="v2", api_key="k", faults=Faults(fail_primary_model=True))
    gen = [x for x in r["trace"] if x.get("stage") == "generation"]
    assert gen[0]["ok"] is False and gen[-1]["ok"] is True and gen[-1]["fallback"] is True
    assert r["route"]["model_used"] != r["route"]["model"] and r["status"] == "answered"


def test_primary_model_timeout_switches(make_assistant):
    r = make_assistant(FakeLLM("good")).ask(Q, version="v2", api_key="k", faults=Faults(slow_llm=True))
    assert r["status"] == "answered" and r["route"]["model_used"] != r["route"]["model"]
    assert any(t.get("timeout") for t in r["trace"] if t.get("stage") == "generation")


def test_both_models_down_gives_extractive_cited_answer(make_assistant):
    r = make_assistant(FakeLLM("good")).ask(Q, version="v2", api_key="k", faults=Faults(fail_all_models=True))
    assert r["status"] == "extractive" and r["citations"] and "AI summary unavailable" in r["answer"]


def test_missing_key_degrades_to_extractive(make_assistant):
    r = make_assistant(None).ask(Q, version="v2", api_key=None)
    assert r["status"] == "extractive" and r["citations"]


def test_transient_error_is_retried_with_backoff():
    calls = []

    def flaky():
        calls.append(1)
        if len(calls) == 1:
            raise LLMError("HTTP 429")
        return "ok"
    trace = []
    res, name = run_with_fallback([Step("a", flaky, retries=1, backoff=0.01), Step("b", lambda: "never")], trace, "generation")
    assert res == "ok" and name == "a" and len(calls) == 2 and [t["ok"] for t in trace] == [False, True]


def test_timeouts_are_not_retried():
    def slow():
        raise StageTimeout("t")
    trace = []
    res, name = run_with_fallback([Step("a", slow, retries=3, backoff=0.01), Step("b", lambda: "b-ok")], trace, "generation")
    assert res == "b-ok" and sum(1 for t in trace if t["step"] == "a") == 1


@pytest.mark.parametrize("faults", [Faults(), Faults(fail_reranker=True), Faults(fail_dense=True), Faults(fail_primary_model=True),
                                    Faults(fail_all_models=True), Faults(fail_reranker=True, fail_all_models=True),
                                    Faults(fail_dense=True, fail_all_models=True)])
def test_no_fallback_path_ever_emits_uncited_answer(make_assistant, faults):
    r = make_assistant(FakeLLM("good")).ask(Q, version="v2", api_key="k", faults=faults)
    if r["status"] in ("answered", "extractive"):
        assert r["citations"] and "[S" in r["answer"]
