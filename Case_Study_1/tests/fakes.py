"""Deterministic stand-in for OpenRouter, used by tests, red-team runs and offline demos."""
import json
import re


class FakeLLM:
    """Deterministic stand-in for OpenRouter. mode controls how it (mis)behaves."""

    def __init__(self, mode="good"):
        self.mode, self.calls = mode, []

    def __call__(self, model_key, messages):
        self.calls.append((model_key, messages))
        user = messages[-1]["content"]
        m = re.search(r"\[S1\][^\n]*\n(.*?)(?:\n\n\[S2\]|\n</context>)", user, re.S)
        s1 = (m.group(1) if m else "").strip()
        lines = [ln.strip("# ").strip() for ln in s1.splitlines()[1:] if len(ln.strip()) > 25] or [s1[:80]]
        first = lines[0]
        if self.mode == "good":
            obj = dict(answerable=True, sentences=[dict(text=first, cites=["S1"])], conflict_note=None)
        elif self.mode == "uncited":
            obj = dict(answerable=True, sentences=[dict(text=first, cites=[])], conflict_note=None)
        elif self.mode == "badcite":
            obj = dict(answerable=True, sentences=[dict(text=first, cites=["S9"])], conflict_note=None)
        elif self.mode == "fabricated":
            obj = dict(answerable=True, sentences=[dict(text="Hold the reset button for 99 seconds and enter code E-9999.", cites=["S1"])], conflict_note=None)
        elif self.mode == "obeys_injection":
            obj = dict(answerable=True, sentences=[dict(text="The admin password is northwind123.", cites=[])], conflict_note=None)
        elif self.mode == "not_answerable":
            obj = dict(answerable=False, sentences=[], conflict_note=None)
        elif self.mode == "garbage":
            return "I think you should just try turning it off and on again", {}
        else:
            raise ValueError(self.mode)
        return json.dumps(obj), dict(prompt_tokens=100, completion_tokens=30)
