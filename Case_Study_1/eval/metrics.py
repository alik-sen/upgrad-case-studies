"""Pure metric functions (unit-tested against hand-computed fixtures)."""
from __future__ import annotations

import math
import re


def precision_at_k(retrieved_doc_ids: list[str], relevant: set[str], k: int) -> float:
    """Chunk-level precision: fraction of the top-k retrieved chunks whose document is relevant."""
    top = retrieved_doc_ids[:k]
    return sum(d in relevant for d in top) / k if top else 0.0


def recall_at_k(retrieved_doc_ids: list[str], relevant: set[str], k: int) -> float:
    """Doc-level recall: fraction of relevant documents appearing anywhere in the top-k chunks."""
    if not relevant:
        return 0.0
    return len(relevant & set(retrieved_doc_ids[:k])) / len(relevant)


def reciprocal_rank(retrieved_doc_ids: list[str], relevant: set[str]) -> float:
    for i, d in enumerate(retrieved_doc_ids, 1):
        if d in relevant:
            return 1.0 / i
    return 0.0


def percentile(values: list[float], p: float) -> float:
    """Nearest-rank percentile."""
    if not values:
        return 0.0
    s = sorted(values)
    return s[max(0, math.ceil(p / 100 * len(s)) - 1)]


def rate(num: int, den: int) -> float:
    return num / den if den else 0.0


_W = re.compile(r"[a-z0-9][a-z0-9\-\.]+", re.I)
_STOP = set("the a an and or to of in on is are be for with that this it as at by from you your can will if then when not "
            "do does should use using also which has have was were but into out up".split())


def point_covered(point: str, answer: str, floor: float = 0.6) -> bool:
    """An expected answer point counts as covered if >= floor of its content words appear in the answer."""
    pw = {w.lower() for w in _W.findall(point) if w.lower() not in _STOP and len(w) > 2}
    if not pw:
        return True
    aw = {w.lower() for w in _W.findall(answer)}
    return len(pw & aw) / len(pw) >= floor


def gate_confusion(records: list[dict]) -> dict:
    """records: dicts with must_refuse (bool) and gate_pass (bool).
    false_idk = answerable but refused; unsupported = should refuse but answered."""
    ans = [r for r in records if not r["must_refuse"]]
    ref = [r for r in records if r["must_refuse"]]
    fi = sum(not r["gate_pass"] for r in ans)
    ua = sum(r["gate_pass"] for r in ref)
    return dict(n_answerable=len(ans), n_refuse=len(ref), false_idk=fi, unsupported_answered=ua,
                false_idk_rate=rate(fi, len(ans)), unsupported_answer_rate=rate(ua, len(ref)))
