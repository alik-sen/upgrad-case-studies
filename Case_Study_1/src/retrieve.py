"""Retrieval pipelines (the versioned artefact).

v1: dense-only cosine retrieval + similarity cutoff (baseline)
v2: BM25 + dense -> Reciprocal Rank Fusion -> cross-encoder re-rank -> score gate -> conflict detection
Both apply a HARD access-tier filter *before* ranking (not a prompt instruction).
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass, field

import numpy as np

from .faults import Faults, InjectedFault, StageTimeout
from .index import Index, embed, tokenize
from .query import QueryInfo

_RERANK = {}


def get_reranker(name: str):
    if name not in _RERANK:
        from fastembed.rerank.cross_encoder import TextCrossEncoder
        _RERANK[name] = TextCrossEncoder(name)
    return _RERANK[name]


@dataclass
class Hit:
    chunk_idx: int
    chunk_id: str
    doc_id: str
    text: str
    score: float            # version-specific raw score (cosine for dense, logit for rerank)
    meta: dict
    sources: dict = field(default_factory=dict)   # per-stage ranks/scores for the trace


@dataclass
class RetrievalResult:
    version: str
    retriever: str                       # what actually ran (may differ after fallback)
    hits: list[Hit]
    top_score: float
    confidence: float                    # 0..1 display value
    passes_gate: bool
    conflicts: list[dict]
    stage_ms: dict
    degraded: bool = False
    coverage: float = 1.0                # share of the query's distinctive terms found in the top chunks (v2 gate)


def _allowed_mask(index: Index, tier: str, product: str | None) -> np.ndarray:
    ok = np.array([c.meta["tier"] == "public" or tier == "agent" for c in index.chunks])
    if product:
        ok &= np.array([c.meta["product"] == product for c in index.chunks])
    return ok


def dense_rank(index: Index, q: str, mask: np.ndarray, k: int, faults: Faults | None = None):
    if faults and faults.fail_dense:
        raise InjectedFault("dense index unavailable")
    qv = embed([q], index.embedding_model, query=True)[0]
    sims = index.dense @ qv
    sims = np.where(mask, sims, -1.0)
    order = np.argsort(-sims)[:k]
    return [(int(i), float(sims[i])) for i in order if mask[i]]


def bm25_rank(index: Index, q: str, mask: np.ndarray, k: int):
    s = index.bm25.get_scores(tokenize(q))
    s = np.where(mask, s, -1.0)
    order = np.argsort(-s)[:k]
    return [(int(i), float(s[i])) for i in order if mask[i] and s[i] > 0]


def rrf(rankings: list[list[tuple[int, float]]], k: int = 60) -> list[tuple[int, float]]:
    fused: dict[int, float] = {}
    for r in rankings:
        for rank, (i, _) in enumerate(r, 1):
            fused[i] = fused.get(i, 0.0) + 1.0 / (k + rank)
    return sorted(fused.items(), key=lambda x: -x[1])


def _hit(index: Index, i: int, score: float, **src) -> Hit:
    c = index.chunks[i]
    return Hit(i, c.chunk_id, c.doc_id, c.text, score, c.meta, src)


def sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-max(min(x, 30), -30)))


_STOPW = set("the a an and or to of in on is are be for with that this it as at by from you your can will if then when not do does "
             "should use using also which has have was were but into out up how what why where who i my me we our there here any "
             "get got need want would could please tell show give make way answer mean means meaning error fix issue problem help explain".split())
_BRAND = set("nw northwind r200 s50 link cloud router nas app dashboard mobile pro".split())


def topic_coverage(query: str, texts: list[str]) -> float:
    """Distinctive query terms (no stop/brand words) that appear (5-char prefix match) in the top chunks' text.
    Catches questions that name a real product but ask about something the docs never mention."""
    import re
    codes = re.findall(r"\b[elc]-\d{3,4}\b", query.lower())
    if codes and any(c in " ".join(texts).lower() for c in codes):
        return 1.0                      # an exact error code present in the evidence is the strongest support
    query = re.sub(r"\b[elc]-\d{3,4}\b", " ", query.lower())
    terms = [t for t in re.findall(r"[a-z0-9]+", query.lower()) if t not in _STOPW and t not in _BRAND and (len(t) > 2 or t.isdigit() is False and len(t) > 1)]
    terms = [t for t in terms if not t.isdigit()]
    if not terms:
        return 1.0
    vocab = set(re.findall(r"[a-z0-9]+", " ".join(texts).lower()))
    pref = {w[:5] for w in vocab}
    return sum(1 for t in terms if t[:5] in pref) / len(terms)


def find_conflicts(index: Index, hits: list[Hit], top_n: int = 3) -> tuple[list[dict], list[Hit]]:
    """For the top chunks, look up the same section in OTHER document versions of the same product/topic.
    If the text differs, report a conflict (instead of silently picking one) and attach the sibling chunk."""
    conflicts, extra, seen = [], [], set()
    in_hits = {h.chunk_idx for h in hits}
    for h in hits[:top_n]:
        m = h.meta
        if m["source_type"] != "manual":
            continue
        key = (m["product"], m["topic"], index.chunks[h.chunk_idx].section)
        if key in seen:
            continue
        seen.add(key)
        for j, c in enumerate(index.chunks):
            if (c.meta["product"], c.meta["topic"], c.section) == key and c.meta["doc_version"] != m["doc_version"] \
                    and c.meta["source_type"] == "manual":
                body_a = h.text.split("\n", 1)[-1].strip()
                body_b = c.text.split("\n", 1)[-1].strip()
                if body_a != body_b:
                    conflicts.append(dict(section=c.section, product=m["product"],
                                          docs=[dict(doc_id=h.doc_id, version=m["doc_version"], date=m["date"]),
                                                dict(doc_id=c.doc_id, version=c.meta["doc_version"], date=c.meta["date"])]))
                    if j not in in_hits:
                        extra.append(_hit(index, j, h.score - 0.01, sibling_of=h.chunk_id))
                        in_hits.add(j)
    return conflicts, extra


class Retriever:
    def __init__(self, index: Index, cfg: dict):
        self.index, self.cfg = index, cfg

    def retrieve(self, qi: QueryInfo, version: str | None = None, tier: str = "customer",
                 faults: Faults | None = None, force: str | None = None) -> RetrievalResult:
        """force: 'v1' | 'v2' | 'bm25' to execute a specific retriever (used by the fallback chain)."""
        version = version or self.cfg["active"]
        vcfg = self.cfg["versions"][version]
        kind = force or vcfg["retriever"]
        t0 = time.perf_counter()
        ms: dict[str, float] = {}
        # v1 baseline never uses the product filter (plain dense retrieval); v2 does when product is explicit
        use_prod = qi.product if (kind in ("hybrid_rerank", "bm25") and (qi.codes or qi.skus or qi.product)) else None
        mask = _allowed_mask(self.index, tier, use_prod)
        if mask.sum() == 0:
            mask = _allowed_mask(self.index, tier, None)
        q = qi.text

        if kind == "dense":
            t = time.perf_counter()
            r = dense_rank(self.index, q, mask, vcfg["top_k"], faults)
            ms["dense"] = (time.perf_counter() - t) * 1000
            hits = [_hit(self.index, i, s, dense=s) for i, s in r]
            top = hits[0].score if hits else 0.0
            thr = self.cfg["versions"]["v1"]["threshold"]
            return RetrievalResult(version, "dense", hits, top, max(0.0, min(1.0, top)), bool(hits) and top >= thr,
                                   [], {**ms, "total": (time.perf_counter() - t0) * 1000})

        if kind == "bm25":
            t = time.perf_counter()
            r = bm25_rank(self.index, q, mask, vcfg["top_k"])
            ms["bm25"] = (time.perf_counter() - t) * 1000
            hits = [_hit(self.index, i, s, bm25=s) for i, s in r]
            top = hits[0].score if hits else 0.0
            # BM25 scores are unbounded; require a meaningful lexical match as the "reduced confidence" gate
            return RetrievalResult(version, "bm25", hits, top, min(1.0, top / 20.0), bool(hits) and top >= 8.0,
                                   [], {**ms, "total": (time.perf_counter() - t0) * 1000}, degraded=True)

        # hybrid + rerank (v2)
        if faults and faults.fail_reranker:
            raise InjectedFault("hybrid/rerank stage failed")
        if faults and faults.slow_retriever:
            time.sleep(self.cfg["timeouts"]["retrieval_s"] + 0.5)
        n = vcfg["candidates"]
        t = time.perf_counter()
        d = dense_rank(self.index, q, mask, n, faults)
        ms["dense"] = (time.perf_counter() - t) * 1000
        t = time.perf_counter()
        b = bm25_rank(self.index, q, mask, n)
        ms["bm25"] = (time.perf_counter() - t) * 1000
        fused = rrf([d, b], vcfg["rrf_k"])[:n]
        dmap, bmap = dict(d), dict(b)
        t = time.perf_counter()
        rr = get_reranker(self.cfg["reranker_model"])
        scores = list(rr.rerank(q, [self.index.chunks[i].text for i, _ in fused]))
        ms["rerank"] = (time.perf_counter() - t) * 1000
        ranked = sorted(zip([i for i, _ in fused], scores), key=lambda x: -x[1])[:vcfg["top_k"]]
        hits = [_hit(self.index, i, float(s), dense=dmap.get(i), bm25=bmap.get(i)) for i, s in ranked]
        top = hits[0].score if hits else -99.0
        conflicts = []
        if vcfg.get("conflict_detection") and hits:
            conflicts, extra = find_conflicts(self.index, hits)
            hits += extra
        thr = vcfg["threshold"]
        cov = topic_coverage(q, [h.text for h in hits[:3]]) if hits else 0.0
        ok = bool(hits) and top >= thr and cov >= vcfg.get("min_coverage", 0.0)
        return RetrievalResult(version, "hybrid_rerank", hits, top, sigmoid(top), ok, conflicts,
                               {**ms, "total": (time.perf_counter() - t0) * 1000}, coverage=cov)
