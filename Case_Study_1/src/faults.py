"""Failure-injection flags shared by the UI, API, tests and demo scripts.

Simulated failures take the SAME code path as real ones: each flag just makes the
corresponding stage raise / time out, and resilience.run_with_fallback handles it.
"""
from dataclasses import asdict, dataclass


@dataclass
class Faults:
    fail_reranker: bool = False        # v2 hybrid/rerank stage raises
    fail_dense: bool = False           # embedding/dense index unavailable
    slow_retriever: bool = False       # v2 stage exceeds the retrieval timeout
    fail_primary_model: bool = False   # first-choice LLM errors (HTTP 5xx style)
    slow_llm: bool = False             # first-choice LLM times out
    fail_all_models: bool = False      # both LLMs unavailable (or bad key / no network)

    def any(self) -> bool:
        return any(asdict(self).values())

    def active(self) -> list[str]:
        return [k for k, v in asdict(self).items() if v]


class InjectedFault(RuntimeError):
    """Raised by a stage when a simulated fault is active."""


class StageTimeout(TimeoutError):
    pass
