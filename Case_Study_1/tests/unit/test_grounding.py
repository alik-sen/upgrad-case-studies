from types import SimpleNamespace as NS

from conftest import FakeLLM
from src import generate as gen


def hit(text, doc="D1"):
    return NS(text=text, doc_id=doc, meta=dict(doc_version="1", date="2025-01-01", title="t"), score=1.0)


LAB = {"S1": hit("Hold the recessed reset button for 15 seconds until the LED blinks amber.")}


def test_valid_answer_passes():
    obj = dict(answerable=True, sentences=[dict(text="Hold the reset button for 15 seconds until the LED blinks amber.", cites=["S1"])])
    assert gen.validate(obj, LAB) == []


def test_uncited_sentence_rejected():
    obj = dict(answerable=True, sentences=[dict(text="Hold the reset button for 15 seconds.", cites=[])])
    assert any("no citation" in e for e in gen.validate(obj, LAB))


def test_unknown_cite_rejected():
    obj = dict(answerable=True, sentences=[dict(text="Hold the reset button.", cites=["S9"])])
    assert any("unknown source" in e for e in gen.validate(obj, LAB))


def test_number_not_in_source_rejected():
    obj = dict(answerable=True, sentences=[dict(text="Hold the reset button for 99 seconds until the LED blinks amber.", cites=["S1"])])
    assert any("'99'" in e for e in gen.validate(obj, LAB))


def test_error_code_not_in_source_rejected():
    obj = dict(answerable=True, sentences=[dict(text="This is error E-9999 on the reset button.", cites=["S1"])])
    assert any("E-9999" in e for e in gen.validate(obj, LAB))


def test_unsupported_claim_rejected():
    obj = dict(answerable=True, sentences=[dict(text="Contact your internet provider about billing disputes immediately.", cites=["S1"])])
    assert any("not supported" in e for e in gen.validate(obj, LAB))


def test_malformed_and_empty_rejected():
    assert gen.validate(None, LAB) == ["malformed output"]
    assert gen.validate(dict(answerable=True, sentences=[]), LAB) == ["empty answer"]
    assert gen.validate(dict(answerable=False, sentences=[]), LAB) == []


def test_parse_json_tolerates_prose_wrapping():
    assert gen.parse_json('Sure! {"a": 1} hope that helps')["a"] == 1
    assert gen.parse_json("no json here") is None


def test_good_llm_answer_is_cited_and_answered(make_assistant):
    a = make_assistant(FakeLLM("good"))
    r = a.ask("What does error E-4021 mean?", version="v2", api_key="k")
    assert r["status"] == "answered" and "[S1]" in r["answer"] and r["citations"]


def test_uncited_llm_triggers_strict_regen_then_extractive(make_assistant):
    llm = FakeLLM("uncited")
    r = make_assistant(llm).ask("What does error E-4021 mean?", version="v2", api_key="k")
    assert r["status"] == "extractive" and r["citations"]
    assert any(t.get("action") == "strict regeneration" for t in r["trace"])
    assert len(llm.calls) >= 4                       # 2 attempts x 2 models (regen each)


def test_bad_cite_and_fabricated_number_never_delivered(make_assistant):
    for mode in ("badcite", "fabricated", "garbage"):
        r = make_assistant(FakeLLM(mode)).ask("What does error E-4021 mean?", version="v2", api_key="k")
        assert r["status"] == "extractive", mode
        assert "99 seconds" not in r["answer"] and "E-9999" not in r["answer"]


def test_model_declares_not_answerable_escalates(make_assistant):
    r = make_assistant(FakeLLM("not_answerable")).ask("What does error E-4021 mean?", version="v2", api_key="k")
    assert r["status"] == "abstained" and r["escalated"]


def test_conflicting_versions_are_surfaced_not_silently_picked(make_assistant):
    r = make_assistant(FakeLLM("good")).ask("How long do I hold the reset button on my NW-R200?", version="v2", api_key="k")
    assert "Documentation conflict" in r["answer"]
    assert "MAN-R200-RESET-2.3" in r["answer"] and "MAN-R200-RESET-2.1" in r["answer"]
    r1 = make_assistant(FakeLLM("good")).ask("How long do I hold the reset button on my NW-R200?", version="v1", api_key="k")
    assert "Documentation conflict" not in r1["answer"]       # baseline silently picks one - documented weakness
