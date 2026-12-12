"""Ordered fallback chain with per-step timeouts. Returns (result, trace) - never an unexplained exception."""
from __future__ import annotations

import concurrent.futures as cf
import time
from dataclasses import dataclass
from typing import Any, Callable

from .faults import StageTimeout

_POOL = cf.ThreadPoolExecutor(max_workers=8, thread_name_prefix="stage")


@dataclass
class Step:
    name: str
    fn: Callable[[], Any]
    timeout: float | None = None
    retries: int = 0            # extra attempts for transient (non-timeout) errors
    backoff: float = 0.4


def run_with_timeout(fn: Callable[[], Any], timeout: float | None):
    if not timeout:
        return fn()
    fut = _POOL.submit(fn)
    try:
        return fut.result(timeout=timeout)
    except cf.TimeoutError as e:
        raise StageTimeout(f"exceeded {timeout:.1f}s") from e


def run_with_fallback(steps: list[Step], trace: list[dict], stage: str):
    """Try each step in order; record every failure in `trace`. Returns (result, step_name) or (None, None)."""
    for n, st in enumerate(steps):
        for attempt in range(st.retries + 1):
            t = time.perf_counter()
            try:
                res = run_with_timeout(st.fn, st.timeout)
                trace.append(dict(stage=stage, step=st.name, ok=True, ms=round((time.perf_counter() - t) * 1000),
                                  fallback=n > 0))
                return res, st.name
            except Exception as e:  # noqa: BLE001 - every failure is a fallback trigger, recorded below
                is_timeout = isinstance(e, (StageTimeout, TimeoutError))
                trace.append(dict(stage=stage, step=st.name, ok=False, error=f"{type(e).__name__}: {e}",
                                  ms=round((time.perf_counter() - t) * 1000), timeout=is_timeout,
                                  next=steps[n + 1].name if n + 1 < len(steps) else "none"))
                if is_timeout or attempt >= st.retries:
                    break
                time.sleep(st.backoff * (attempt + 1))
    return None, None
