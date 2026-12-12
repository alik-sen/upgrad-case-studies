"""Shared helpers for the demo scripts: in-process assistant OR HTTP client against the running API, plus tee-to-evidence."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))


class Tee:
    def __init__(self, name):
        self.f = open(ROOT / "evidence" / name, "w")

    def __call__(self, *a):
        s = " ".join(str(x) for x in a)
        print(s)
        self.f.write(s + "\n")
        self.f.flush()


class Client:
    """Same interface whether talking to the API (--api URL) or the in-process pipeline."""

    def __init__(self, api: str | None, use_fake: bool):
        self.api, self.key = api, os.environ.get("OPENROUTER_API_KEY")
        self.simulated = False
        if api:
            import httpx
            self.http = httpx.Client(base_url=api, timeout=60)
        else:
            from src.pipeline import Assistant
            llm = None
            if not self.key or use_fake:
                from fakes import FakeLLM
                llm, self.simulated = FakeLLM("good"), True
            self.a = Assistant(llm=llm, log=True)

    def ask(self, q, model="auto", version=None, faults=None, history=None):
        if self.api:
            h = {"X-OpenRouter-Key": self.key} if self.key else {}
            return self.http.post("/ask", headers=h, json=dict(question=q, model=model, version=version, faults=faults or {},
                                                                history=history or [])).json()
        from src.faults import Faults
        return self.a.ask(q, history, api_key=self.key or "simulated-key", model_choice=model, version=version,
                          faults=Faults(**(faults or {})))

    def set_version(self, v):
        if self.api:
            return self.http.post(f"/version/{v}").json()
        return dict(previous=self.a.set_version(v), active=v)

    def active(self):
        return self.http.get("/version").json()["active"] if self.api else self.a.version
