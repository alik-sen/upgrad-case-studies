"""End-to-end assistant: analyse -> retrieve (v1/v2 + fallback) -> confidence gate -> route -> generate -> validate."""
from __future__ import annotations

import json
import time
import uuid
from pathlib import Path

from . import generate as gen
from .faults import Faults
from .index import Index, load_config
from .logging_utils import log_query
from .query import analyze
from .resilience import Step, run_with_fallback
from .retrieve import Retriever
from .router import other, route

ROOT = Path(__file__).resolve().parent.parent
ESC_DIR = ROOT / "data" / "escalations"
ABSTAIN_MSG = ("I couldn't find this in the Northwind documentation, so I won't guess. "
               "I've passed your question to a human support agent with the context so you don't have to repeat yourself.")


class Ungrounded(RuntimeError):
    pass


class Assistant:
    def __init__(self, cfg: dict | None = None, index: Index | None = None, llm=None, log: bool = True,
                 esc_dir: Path = ESC_DIR):
        self.cfg = cfg or load_config()
        self.index = index or Index()
        self.retriever = Retriever(self.index, self.cfg)
        self.llm, self.log, self.esc_dir = llm, log, esc_dir

    # ---- versioning / rollback -------------------------------------------------
    @property
    def version(self) -> str:
        return self.cfg["active"]

    def set_version(self, v: str) -> str:
        if v not in self.cfg["versions"]:
            raise ValueError(f"unknown pipeline version {v!r}; known: {list(self.cfg['versions'])}")
        prev, self.cfg["active"] = self.cfg["active"], v
        return prev

    # ---- escalation ------------------------------------------------------------
    def _escalate(self, question, history, ret, reason) -> str:
        self.esc_dir.mkdir(parents=True, exist_ok=True)
        path = self.esc_dir / f"ESC-{int(time.time())}-{uuid.uuid4().hex[:6]}.json"
        path.write_text(json.dumps(dict(
            question=question, history=history or [], reason=reason,
            confidence=getattr(ret, "confidence", None), top_sources=[h.doc_id for h in getattr(ret, "hits", [])[:5]],
            status="open", created=time.strftime("%Y-%m-%dT%H:%M:%S")), indent=2))
        return str(path)

    # ---- main entry --------------------------------------------------------------
    def ask(self, question: str, history: list[dict] | None = None, api_key: str | None = None,
            model_choice: str = "auto", version: str | None = None, faults: Faults | None = None,
            tier: str = "customer", use_llm: bool = True) -> dict:
        t_all = time.perf_counter()
        faults = faults or Faults()
        version = version or self.version
        if version not in self.cfg["versions"]:
            raise ValueError(f"unknown pipeline version {version!r}")
        trace: list[dict] = []
        qi = analyze(question, history, self.index.code_product)
        if qi.injection_suspected:
            trace.append(dict(stage="query", note="instruction-override pattern detected in user text; citation rules remain enforced"))

        # 1. retrieval with fallback chain  (v2 -> v1 dense -> BM25-only)
        timeout = self.cfg["timeouts"]["retrieval_s"]
        R = self.retriever
        if self.cfg["versions"][version]["retriever"] == "hybrid_rerank":
            rsteps = [Step(f"{version}:hybrid+rerank", lambda: R.retrieve(qi, version, tier, faults), timeout),
                      Step("v1:dense", lambda: R.retrieve(qi, "v1", tier, faults), timeout),
                      Step("bm25-only", lambda: R.retrieve(qi, version, tier, faults, force="bm25"), timeout)]
        else:
            rsteps = [Step(f"{version}:dense", lambda: R.retrieve(qi, version, tier, faults), timeout),
                      Step("bm25-only", lambda: R.retrieve(qi, version, tier, faults, force="bm25"), timeout)]
        ret, rname = run_with_fallback(rsteps, trace, "retrieval")
        t_ret = time.perf_counter()
        if ret is None:
            esc = self._escalate(question, history, None, "retrieval unavailable")
            return self._finish(dict(status="abstained", answer="The knowledge base is temporarily unavailable. "
                                     "A human agent has been notified.", citations=[], escalation=esc), qi, None, None,
                                trace, t_all, t_ret, version, question, tier, faults)
        if rname != rsteps[0].name:
            ret.degraded = True

        # 2. confidence gate - the LLM is never called below threshold
        if not ret.passes_gate or not ret.hits:
            esc = self._escalate(question, history, ret, f"below confidence threshold (score {ret.top_score:.2f})")
            trace.append(dict(stage="gate", passed=False, score=round(ret.top_score, 3), retriever=ret.retriever))
            return self._finish(dict(status="abstained", answer=ABSTAIN_MSG, citations=[], escalation=esc),
                                qi, ret, None, trace, t_all, t_ret, version, question, tier, faults)
        trace.append(dict(stage="gate", passed=True, score=round(ret.top_score, 3), retriever=ret.retriever))

        # 3. route
        rt = route(qi, ret, model_choice)
        trace.append(dict(stage="router", **{k: rt[k] for k in ("model", "reason", "policy")}))

        # 4. context
        ctx, labels, flagged, hist = gen.assemble_context(ret.hits, self.cfg, history)
        if flagged:
            trace.append(dict(stage="security", note=f"instruction-like text removed from retrieved docs: {flagged}"))
        usage: dict = {}

        # 5. generation chain (chosen model -> other model -> extractive)
        model_fault = faults.fail_all_models or faults.fail_primary_model or faults.slow_llm
        have_llm = use_llm and bool(api_key or self.llm is not None or model_fault)
        result = None
        if have_llm:
            def attempt(model_key, primary):
                msgs = gen.build_messages(qi.text, ctx, hist, ret.conflicts)
                text, u = gen.call_model(api_key, model_key, msgs, self.cfg, faults, primary, self.llm)
                obj = gen.parse_json(text)
                errs = gen.validate(obj, labels)
                if errs:
                    trace.append(dict(stage="grounding", model=model_key, violations=errs[:3], action="strict regeneration"))
                    text, u2 = gen.call_model(api_key, model_key, gen.build_messages(
                        qi.text, ctx, hist, ret.conflicts, strict=True), self.cfg, faults, primary, self.llm)
                    obj = gen.parse_json(text)
                    errs = gen.validate(obj, labels)
                    u = {k: u.get(k, 0) + u2.get(k, 0) for k in set(u) | set(u2) if isinstance(u.get(k, 0), (int, float))}
                    if errs:
                        raise Ungrounded("; ".join(errs[:3]))
                return obj, u, model_key
            first, second = rt["model"], other(rt["model"])
            gsteps = [Step(f"{first}", lambda: attempt(first, True), self.cfg["timeouts"]["generation_s"], retries=1),
                      Step(f"{second}", lambda: attempt(second, False), self.cfg["timeouts"]["generation_s"])]
            result, _ = run_with_fallback(gsteps, trace, "generation")
        else:
            trace.append(dict(stage="generation", step="extractive", ok=True, note="no API key supplied - LLM skipped"))

        if result is not None:
            obj, usage, used_model = result
            if obj.get("answerable") is False:
                esc = self._escalate(question, history, ret, "model judged passages insufficient")
                return self._finish(dict(status="abstained", answer=ABSTAIN_MSG, citations=[], escalation=esc), qi, ret,
                                    dict(rt, model_used=used_model), trace, t_all, t_ret, version, question, tier, faults, usage)
            answer, cited = gen.render(obj)
            out = dict(status="answered", answer=answer, citations=self._cites(labels, cited), model_used=used_model)
            if obj.get("conflict_note"):
                out["answer"] += f" Note: {obj['conflict_note']}"
        else:
            answer, lab = gen.extractive_answer(ret.hits)
            out = dict(status="extractive", citations=self._cites(lab, ["S1"]), model_used=None,
                       answer=answer + ("\n\n(AI summary unavailable - showing the documentation excerpt.)" if have_llm else ""))
        if ret.conflicts:
            out["answer"] += "\n\n" + self._conflict_text(ret.conflicts)
        out["escalation"] = None
        return self._finish(out, qi, ret, dict(rt, model_used=out.get("model_used")), trace, t_all, t_ret, version,
                            question, tier, faults, usage)

    @staticmethod
    def _cites(labels: dict, used: list[str]) -> list[dict]:
        return [dict(label=l, doc_id=labels[l].doc_id, title=labels[l].meta["title"], version=labels[l].meta["doc_version"],
                     date=labels[l].meta["date"], source_type=labels[l].meta["source_type"],
                     passage=gen.sanitize(labels[l].text.split("\n", 1)[-1])[0][:500], score=round(labels[l].score, 3)) for l in used if l in labels]

    @staticmethod
    def _conflict_text(conflicts) -> str:
        parts = []
        for c in conflicts:
            a, b = sorted(c["docs"], key=lambda d: d["date"], reverse=True)
            parts.append(f"'{c['section']}' differs between {a['doc_id']} (v{a['version']}, {a['date']}) and "
                         f"{b['doc_id']} (v{b['version']}, {b['date']}); the newer v{a['version']} applies to current firmware/software.")
        return "Documentation conflict: " + " ".join(parts)

    def _finish(self, out, qi, ret, rt, trace, t_all, t_ret, version, question, tier, faults, usage=None):
        total = (time.perf_counter() - t_all) * 1000
        out.setdefault("escalation", None)
        out["escalated"] = bool(out.get("escalation"))
        out["route"] = rt
        out["retrieval"] = None if ret is None else dict(
            version=ret.version, retriever=ret.retriever, top_score=round(ret.top_score, 3), confidence=round(ret.confidence, 3),
            passes_gate=ret.passes_gate, degraded=ret.degraded, conflicts=ret.conflicts, stage_ms={k: round(v, 1) for k, v in ret.stage_ms.items()},
            hits=[dict(doc_id=h.doc_id, chunk_id=h.chunk_id, score=round(h.score, 3), source_type=h.meta["source_type"],
                       version=h.meta["doc_version"], tier=h.meta["tier"]) for h in ret.hits])
        out["trace"] = trace
        out["usage"] = usage or {}
        out["latency_ms"] = dict(total=round(total), retrieval=round((t_ret - t_all) * 1000))
        out["pipeline_version"] = version
        out["faults_active"] = faults.active()
        out["query_info"] = dict(codes=qi.codes, product=qi.product, high_risk=qi.high_risk, multi_hop=qi.multi_hop,
                                 injection_suspected=qi.injection_suspected, rewritten=qi.rewritten)
        if self.log:
            log_query(dict(ts=time.strftime("%Y-%m-%dT%H:%M:%S"), question=question, tier=tier, version=version,
                           status=out["status"], model=(rt or {}).get("model_used") or (rt or {}).get("model"),
                           route_reason=(rt or {}).get("reason"), retriever=(out["retrieval"] or {}).get("retriever"),
                           confidence=(out["retrieval"] or {}).get("confidence"), top_score=(out["retrieval"] or {}).get("top_score"),
                           sources=[h["doc_id"] for h in (out["retrieval"] or {}).get("hits", [])],
                           fallback=[t for t in trace if t.get("ok") is False], faults=faults.active(),
                           latency_ms=out["latency_ms"], escalated=out["escalated"]))
        return out
