from src.query import analyze
from src.router import ALLOWED, other, route


def run(index, a, q):
    qi = analyze(q, None, index.code_product)
    ret = a.retriever.retrieve(qi, "v2")
    return route(qi, ret)


def test_config_exposes_exactly_two_models(cfg):
    assert set(cfg["models"]) == {"sonnet", "haiku"}
    assert cfg["models"]["sonnet"]["label"] == "Claude Sonnet 5.5" and cfg["models"]["haiku"]["label"] == "Claude Haiku 5.5"


def test_simple_code_lookup_goes_to_haiku(index, asst):
    d = run(index, asst, "What does error E-4021 mean?")
    assert d["model"] == "haiku" and "simple lookup" in d["reason"]


def test_high_risk_goes_to_sonnet(index, asst):
    d = run(index, asst, "How do I factory reset my NW-R200?")
    assert d["model"] == "sonnet" and "high_risk_action" in d["points"]


def test_multi_hop_and_conflict_goes_to_sonnet(index, asst):
    d = run(index, asst, "How do I set up the NAS initially and also what does a solid amber bay light mean?")
    assert d["model"] == "sonnet" and "multi_hop_or_long" in d["points"]


def test_manual_choice_overrides_policy(index, asst):
    qi = analyze("How do I factory reset my NW-R200?", None, index.code_product)
    assert route(qi, None, "haiku")["model"] == "haiku"
    assert route(qi, None, "sonnet")["policy"] == "override"


def test_only_allowed_models_ever_returned(index, asst, golden):
    for g in golden[:40]:
        qi = analyze(g["question"], g["history"], index.code_product)
        assert route(qi, asst.retriever.retrieve(qi, "v1"))["model"] in ALLOWED
    assert other("haiku") == "sonnet" and other("sonnet") == "haiku"


def test_route_reason_is_always_given(index, asst):
    assert run(index, asst, "wifi dropping")["reason"]
