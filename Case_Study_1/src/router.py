"""Model-router policy: send each query to Haiku 5.5 (fast) or Sonnet 5.5 (strong).

Policy (explainable, rule-based, risk/complexity tiered):
  +2 high-risk action (factory reset, firmware flash, RAID rebuild, delete/format)  -> wrong answer is costly
  +2 multi-hop / long query                                                         -> needs synthesis
  +2 conflicting document versions retrieved                                        -> needs careful reconciliation
  +1 low retrieval margin (top1 - top2 small)                                       -> ambiguous evidence
  +1 injection suspected                                                            -> be conservative with the stronger model
  score >= 2 -> Sonnet 5.5, else Haiku 5.5.  A manual dropdown choice always overrides the policy.
"""
from __future__ import annotations

from .query import QueryInfo
from .retrieve import RetrievalResult

ALLOWED = ("sonnet", "haiku")
THRESHOLD = 2


def route(qi: QueryInfo, ret: RetrievalResult | None, choice: str = "auto") -> dict:
    if choice in ALLOWED:
        return dict(model=choice, reason=f"manual selection ({choice})", points={}, policy="override")
    pts = {}
    if qi.high_risk:
        pts["high_risk_action"] = 2
    if qi.multi_hop:
        pts["multi_hop_or_long"] = 2
    if ret and ret.conflicts:
        pts["conflicting_versions"] = 2
    if ret and len(ret.hits) >= 2:
        margin = ret.hits[0].score - ret.hits[1].score
        small = 0.02 if ret.retriever == "dense" else 0.5
        if margin < small:
            pts["low_margin"] = 1
    if qi.injection_suspected:
        pts["injection_suspected"] = 1
    total = sum(pts.values())
    model = "sonnet" if total >= THRESHOLD else "haiku"
    why = ("score %d >= %d: " % (total, THRESHOLD) + ", ".join(pts)) if model == "sonnet" else \
        ("score %d < %d: simple lookup%s" % (total, THRESHOLD, " (exact code)" if qi.codes else ""))
    return dict(model=model, reason=why, points=pts, policy="auto")


def other(model: str) -> str:
    return "haiku" if model == "sonnet" else "sonnet"
