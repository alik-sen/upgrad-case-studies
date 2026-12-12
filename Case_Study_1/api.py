"""Thin FastAPI wrapper over the same pipeline the UI uses.   uvicorn api:app --port 8000

The OpenRouter key is supplied per request in the `X-OpenRouter-Key` header; it is never stored or logged.
"""
from __future__ import annotations

from functools import lru_cache

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from src.faults import Faults
from src.pipeline import Assistant

app = FastAPI(title="Northwind Knowledge Assistant", version="1.0")


@lru_cache(maxsize=1)
def assistant() -> Assistant:
    return Assistant()


class AskBody(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    history: list[dict] = []
    model: str = Field("auto", pattern="^(auto|sonnet|haiku)$")
    version: str | None = None
    faults: dict = {}


@app.get("/health")
def health():
    a = assistant()
    return dict(status="ok", active_version=a.version, versions=list(a.cfg["versions"]), chunks=len(a.index))


@app.get("/version")
def get_version():
    return dict(active=assistant().version)


@app.post("/version/{v}")
def set_version(v: str):
    """Live rollback / roll-forward: switch the active pipeline version."""
    try:
        prev = assistant().set_version(v)
    except ValueError as e:
        raise HTTPException(404, str(e)) from e
    return dict(previous=prev, active=v)


@app.post("/ask")
def ask(body: AskBody, x_openrouter_key: str | None = Header(default=None)):
    # customer tier only through the API: internal documents can never be requested by a client
    try:
        f = Faults(**{k: bool(v) for k, v in body.faults.items() if k in Faults.__dataclass_fields__})
        return assistant().ask(body.question, body.history, api_key=x_openrouter_key, model_choice=body.model,
                               version=body.version, faults=f, tier="customer")
    except ValueError as e:
        raise HTTPException(400, str(e)) from e

