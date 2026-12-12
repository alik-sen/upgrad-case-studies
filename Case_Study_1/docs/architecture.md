# Architecture

```mermaid
flowchart TD
  subgraph OFFLINE["Offline: python -m src.index"]
    C[Synthetic corpus: manuals / wiki / tickets] --> P[Profile + type-aware chunking]
    P --> M[Metadata: product, SKU, error code, version, date, tier]
    M --> IX[(Index: dense .npy + BM25 + chunk metadata)]
  end
  UI[Streamlit UI / FastAPI<br/>key + model + version + chaos] --> QA[1. Query analysis<br/>codes, product, risk, injection strip, follow-up rewrite]
  QA --> RT
  subgraph RT["2. Retriever (versions.yaml)  -  FALLBACK CHAIN: v2 -> v1 dense -> BM25-only"]
    V1[v1: dense top-k]:::v1
    V2[v2: BM25 + dense -> RRF -> cross-encoder rerank<br/>+ product filter + conflict detection]:::v2
  end
  IX -. hard tier filter .-> RT
  RT --> G{3. Confidence gate<br/>score >= threshold AND topic coverage >= floor}
  G -- no --> ESC[Abstain + escalation ticket JSON<br/>LLM never called]
  G -- yes --> R[4. Model router<br/>risk / complexity policy]
  R --> H[Haiku 5.5]
  R --> S[Sonnet 5.5]
  H & S --> GEN[5. Generation via OpenRouter<br/>sanitized context, S1..Sn, JSON with cites<br/>retry -> other model -> extractive]
  GEN --> VAL{6. Grounding validator<br/>cites exist, numbers/codes in source,<br/>lexical support}
  VAL -- fail --> REG[1 strict regen -> extractive answer]
  VAL -- pass --> OUT[Cited answer + conflict note]
  OUT --> LOG[(JSONL log: latency, sources, score, route, fallback)]
  LOG --> EV[Eval: golden set 100 -> KPIs -> Performance tab]
  classDef v1 fill:#257de0,color:#fff
  classDef v2 fill:#f47230,color:#000
```
