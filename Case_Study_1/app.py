"""Streamlit UI.   streamlit run app.py

Sidebar: OpenRouter key (entered here, never stored), model dropdown (Sonnet 5.5 / Haiku 5.5 only),
router toggle, pipeline version (live rollback), chaos switches (simulated failures).
Tabs: Chat | Performance.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import pandas as pd
import streamlit as st

from src.faults import Faults
from src.index import load_config
from src.logging_utils import read_log

ROOT = Path(__file__).resolve().parent
CFG = load_config()
MODEL_LABELS = {CFG["models"][k]["label"]: k for k in ("sonnet", "haiku")}   # exactly two models, nothing else

st.set_page_config(page_title="Northwind Knowledge Assistant", page_icon="🛠", layout="wide")


@st.cache_resource(show_spinner="Loading index and models...")
def get_assistant():
    from src.pipeline import Assistant
    return Assistant()


# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.header("Settings")
    api_key = st.text_input("OpenRouter API key", type="password", help="Used only for this session; never stored or logged.")
    model_label = st.selectbox("Model", list(MODEL_LABELS), index=0)
    auto_route = st.checkbox("Let the router choose the model", value=True,
                             help="Policy: high-risk, multi-step, conflicting-version or ambiguous questions -> Sonnet 5.5; simple lookups -> Haiku 5.5.")
    asst = get_assistant()
    st.subheader("Pipeline version")
    vlist = list(CFG["versions"])
    cur = st.radio("Active retrieval pipeline", vlist, index=vlist.index(asst.version), horizontal=True,
                   format_func=lambda v: f"{v}", help="Switch v2 -> v1 to roll back live.")
    if cur != asst.version:
        prev = asst.set_version(cur)
        st.toast(f"Pipeline switched {prev} -> {cur}")
    st.caption(CFG["versions"][cur]["description"])
    with st.expander("Chaos panel (simulate failures)"):
        f_rer = st.checkbox("Re-ranker / hybrid stage fails")
        f_slow = st.checkbox("Retriever times out (>3 s)")
        f_dense = st.checkbox("Dense index unavailable")
        f_pm = st.checkbox("Primary model errors")
        f_sl = st.checkbox("Primary model times out")
        f_all = st.checkbox("Both models down / bad key")
    faults = Faults(fail_reranker=f_rer, slow_retriever=f_slow, fail_dense=f_dense, fail_primary_model=f_pm,
                    slow_llm=f_sl, fail_all_models=f_all)
    if st.button("Clear chat"):
        st.session_state.pop("chat", None)
        st.rerun()

chat_tab, perf_tab = st.tabs(["Chat", "Performance"])

# ---------------------------------------------------------------- chat
with chat_tab:
    st.title("Northwind Support Assistant")
    st.caption("Answers come only from Northwind documentation, with a citation for every claim. "
               "If the answer isn't documented, I'll say so and hand you to a human agent.")
    if not api_key:
        st.info("Enter your OpenRouter API key in the sidebar for AI-written answers. Without it, you still get "
                "cited documentation excerpts.")
    chat = st.session_state.setdefault("chat", [])
    for i, m in enumerate(chat):
        with st.chat_message(m["role"]):
            st.markdown(m["content"])
            r = m.get("resp")
            if r:
                for c in r["citations"]:
                    with st.expander(f"[{c['label']}] {c['title']} - {c['doc_id']} (v{c['version']}, {c['date']})"):
                        st.write(c["passage"])
                if r["escalated"]:
                    st.warning(f"Escalated to a human agent ({Path(r['escalation']).name}).")
                cols = st.columns(4)
                cols[0].metric("Status", r["status"])
                cols[1].metric("Model", (r["route"] or {}).get("model_used") or "none (extractive)")
                cols[2].metric("Pipeline", f"{r['pipeline_version']} / {(r['retrieval'] or {}).get('retriever', '-')}")
                cols[3].metric("Latency", f"{r['latency_ms']['total']} ms")
                with st.expander("Trace (router, fallback, retrieval)"):
                    if r["route"]:
                        st.write(f"**Router:** {r['route']['reason']}")
                    st.json(r["trace"])
                    if r["retrieval"]:
                        st.dataframe(pd.DataFrame(r["retrieval"]["hits"]), use_container_width=True)
                if i == len(chat) - 1 and r["status"] != "abstained":
                    b1, b2, _ = st.columns([1, 1, 6])
                    for lab, val, col in (("Resolved", True, b1), ("Not resolved", False, b2)):
                        if col.button(lab, key=f"fb{i}{val}"):
                            fb = ROOT / "logs" / "feedback.jsonl"
                            fb.parent.mkdir(exist_ok=True)
                            with open(fb, "a") as f:
                                f.write(json.dumps(dict(ts=time.time(), resolved=val, question=m.get("q"))) + "\n")
                            st.toast("Thanks for the feedback")

    if q := st.chat_input("Describe your problem or paste an error code..."):
        chat.append(dict(role="user", content=q))
        hist = [dict(role=m["role"], content=m["content"]) for m in chat[:-1]][-6:]
        resp = asst.ask(q, hist, api_key=api_key or None, model_choice="auto" if auto_route else MODEL_LABELS[model_label],
                        version=cur, faults=faults)
        chat.append(dict(role="assistant", content=resp["answer"], resp=resp, q=q))
        st.rerun()

# ---------------------------------------------------------------- performance
with perf_tab:
    st.header("Evaluation results")
    res_dir = ROOT / "eval" / "results"
    files = sorted(res_dir.glob("*_v*_*.json")) if res_dir.exists() else []
    if not files:
        st.warning("No evaluation results yet. Run `python -m eval.run_eval --version both --split heldout`.")
    else:
        latest = {}
        for f in files:
            d = json.loads(f.read_text())
            latest[(d["version"], d["split"])] = d
        split = st.radio("Golden-set split", sorted({s for _, s in latest}, key=lambda s: s != "heldout"), horizontal=True)
        cur_hash = None
        rows = []
        for v in CFG["versions"]:
            d = latest.get((v, split))
            if d:
                m = d["metrics"]
                rows.append({"version": v, "threshold": d["threshold"], "P@5": m["precision_at_k"], "R@5": m["recall_at_k"],
                              "MRR": m["mrr"], "Hit@1": m["hit_at_1"], "False 'IDK'": m["false_idk"],
                              "Unsupported answered": m["unsupported_answered"], "Access leaks": m["access_leaks"],
                              "Conflicts surfaced": m["conflict_surfaced"], "Deflection (sim)": m["deflection_rate_sim"],
                              "Override (sim)": m["agent_override_rate_sim"], "P95 ms": m["latency_p95_ms"], "mode": m["mode"]})
        if rows:
            st.dataframe(pd.DataFrame(rows).set_index("version"), use_container_width=True)
            chart = pd.DataFrame(rows).set_index("version")[["P@5", "R@5", "MRR", "Hit@1"]].T
            st.bar_chart(chart)
        sweep = res_dir / "sweep.json"
        if sweep.exists():
            sw = json.loads(sweep.read_text())
            st.subheader("Threshold tuning (tune split)")
            for v in ("v1", "v2"):
                cv = pd.DataFrame(sw["threshold_curve"][v]).set_index("threshold")[["false_idk", "unsupported", "cost"]]
                st.caption(f"{v}: chosen threshold = {sw['chosen_threshold'][v]}")
                st.line_chart(cv)
        charts = ROOT / "docs" / "charts"
        if charts.exists():
            for p in sorted(charts.glob("*.png")):
                st.image(str(p), caption=p.stem)
        if split and (cur_d := next((d for (v, s), d in latest.items() if s == split and v == cur), None)):
            st.subheader(f"Per-question results ({cur}, {split})")
            df = pd.DataFrame(cur_d["rows"])[["id", "category", "question", "gate_pass", "top_score", "top1_relevant", "retrieved"]]
            only_fail = st.checkbox("Show only failures (answerable but wrong top-1, or refusals that passed the gate)")
            if only_fail:
                df = df[(~df["top1_relevant"] & df["category"].isin(["paraphrased", "error_code", "wiki_howto", "ticket_derived",
                                                                      "multi_source", "conflict", "multi_turn"]))
                        | (df["category"].isin(["unanswerable", "access_tier"]) & df["gate_pass"])]
            st.dataframe(df, use_container_width=True)
    st.subheader("Live session log")
    log = read_log()
    if log:
        df = pd.DataFrame(log)[["ts", "question", "version", "status", "model", "route_reason", "retriever", "confidence",
                                "faults", "latency_ms"]].tail(50)
        st.dataframe(df, use_container_width=True)
