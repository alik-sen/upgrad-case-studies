import copy

from conftest import FakeLLM


def unanswerable(golden):
    return [g for g in golden if g["category"] == "unanswerable"]


def test_below_threshold_never_calls_llm_and_escalates(make_assistant, cfg):
    c = copy.deepcopy(cfg)
    llm = FakeLLM("good")
    a = make_assistant(llm)
    a.cfg["versions"]["v2"]["threshold"] = 99.0          # nothing can pass
    r = a.ask("What does error E-4021 mean?", version="v2", api_key="k")
    assert r["status"] == "abstained" and not llm.calls
    assert r["escalated"] and "human" in r["answer"]
    import json
    from pathlib import Path
    ticket = json.loads(Path(r["escalation"]).read_text())
    assert ticket["question"] and ticket["status"] == "open" and "threshold" in ticket["reason"]


def test_above_threshold_answers(make_assistant):
    a = make_assistant(FakeLLM("good"))
    a.cfg["versions"]["v2"]["threshold"] = -99.0
    assert a.ask("What does error E-4021 mean?", version="v2", api_key="k")["status"] == "answered"


def test_boundary_is_inclusive(make_assistant):
    a = make_assistant(FakeLLM("good"))
    a.cfg["versions"]["v2"]["threshold"] = -99.0
    top = a.ask("What does error E-4021 mean?", version="v2", api_key="k")["retrieval"]["top_score"]
    # rounding in the response is 3dp; use exact value via retrieval object
    from src.query import analyze
    res = a.retriever.retrieve(analyze("What does error E-4021 mean?", None, a.index.code_product), "v2")
    a.cfg["versions"]["v2"]["threshold"] = res.top_score
    assert a.ask("What does error E-4021 mean?", version="v2", api_key="k")["status"] == "answered"
    a.cfg["versions"]["v2"]["threshold"] = res.top_score + 1e-3
    assert a.ask("What does error E-4021 mean?", version="v2", api_key="k")["status"] == "abstained"


def test_unanswerable_golden_questions_are_mostly_refused_and_never_reach_llm(make_assistant, golden):
    llm = FakeLLM("good")
    a = make_assistant(llm)
    recs = unanswerable(golden)
    refused = 0
    for g in recs:
        before = len(llm.calls)
        r = a.ask(g["question"], version="v2", api_key="k")
        if r["status"] == "abstained":
            refused += 1
            assert len(llm.calls) == before             # gate precedes generation
    assert refused / len(recs) >= 0.85, f"only {refused}/{len(recs)} refused"
