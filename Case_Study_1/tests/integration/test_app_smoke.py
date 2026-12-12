from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[2] / "app.py")


def make():
    return AppTest.from_file(APP, default_timeout=180).run()


def test_model_dropdown_has_exactly_sonnet_and_haiku():
    at = make()
    assert not at.exception
    sb = next(s for s in at.sidebar.selectbox if s.label == "Model")
    assert list(sb.options) == ["Claude Sonnet 5.5", "Claude Haiku 5.5"]


def test_api_key_field_is_a_password_input():
    at = make()
    ki = next(t for t in at.sidebar.text_input if t.label == "OpenRouter API key")
    from streamlit.proto.TextInput_pb2 import TextInput
    assert ki.proto.type == TextInput.PASSWORD and ki.value == ""


def test_missing_key_shows_hint_and_still_answers_with_citations():
    at = make()
    assert any("OpenRouter API key" in i.value for i in at.info)
    at.chat_input[0].set_value("What does error E-4021 mean?").run()
    assert not at.exception
    assert any("E-4021" in m.value for m in at.markdown)
    assert any("doc" in e.label.lower() or "MAN-" in e.label or "WIKI-" in e.label for e in at.expander)


def test_unknown_question_abstains_and_escalates():
    at = make()
    at.chat_input[0].set_value("What is the capital of France?").run()
    assert not at.exception
    assert any("human" in m.value for m in at.markdown) or any("Escalated" in w.value for w in at.warning)


def test_rollback_radio_switches_version():
    at = make()
    radio = next(r for r in at.sidebar.radio if "pipeline" in r.label.lower())
    assert set(radio.options) == {"v1", "v2"}
    radio.set_value("v1").run()
    assert not at.exception
