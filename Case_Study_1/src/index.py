"""Build and load the dense (numpy) + BM25 index. Run: python -m src.index"""
from __future__ import annotations

import json
import re
import sys
from dataclasses import asdict
from pathlib import Path

import numpy as np
import yaml

from .ingest import Chunk, chunk_corpus, load_docs, profile

ROOT = Path(__file__).resolve().parent.parent
INDEX_DIR = ROOT / ".index"
TOKEN_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9\-\.]*[A-Za-z0-9]|[A-Za-z0-9]")

_EMB = {}


def get_embedder(name: str):
    if name not in _EMB:
        from fastembed import TextEmbedding
        _EMB[name] = TextEmbedding(name)
    return _EMB[name]


def embed(texts: list[str], name: str, query: bool = False) -> np.ndarray:
    m = get_embedder(name)
    if query and "bge" in name:
        texts = [f"Represent this sentence for searching relevant passages: {t}" for t in texts]
    v = np.array(list(m.embed(texts)), dtype=np.float32)
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def tokenize(text: str) -> list[str]:
    """Lowercase tokens; hyphenated identifiers (E-4021, NW-R200-EU) are kept whole AND split into parts."""
    out = []
    for t in TOKEN_RE.findall(text):
        t = t.lower()
        out.append(t)
        if "-" in t:
            out += [p for p in t.split("-") if p]
    return out


def load_config() -> dict:
    return yaml.safe_load(open(ROOT / "config" / "versions.yaml"))


def build(cfg: dict | None = None, index_dir: Path = INDEX_DIR, strategy: str = "type_aware",
          fixed_size: int = 500, embedding_model: str | None = None, docs=None) -> dict:
    cfg = cfg or load_config()
    docs = docs or load_docs()
    chunks = chunk_corpus(docs, cfg, strategy, fixed_size)
    emb = embed([c.text for c in chunks], embedding_model or cfg["embedding_model"])
    index_dir.mkdir(parents=True, exist_ok=True)
    np.save(index_dir / "dense.npy", emb)
    (index_dir / "chunks.json").write_text(json.dumps([asdict(c) for c in chunks]))
    prof = profile(docs, chunks)
    (index_dir / "profile.json").write_text(json.dumps(prof, indent=2))
    return prof


class Index:
    """Loaded index: chunks + dense matrix + BM25."""

    def __init__(self, index_dir: Path = INDEX_DIR, embedding_model: str | None = None):
        from rank_bm25 import BM25Okapi
        cfg = load_config()
        self.embedding_model = embedding_model or cfg["embedding_model"]
        raw = json.loads((Path(index_dir) / "chunks.json").read_text())
        self.chunks = [Chunk(**r) for r in raw]
        self.dense = np.load(Path(index_dir) / "dense.npy")
        assert len(self.chunks) == self.dense.shape[0], "index corrupted: chunk/vector count mismatch"
        self.bm25 = BM25Okapi([tokenize(c.text) for c in self.chunks])
        # identifier -> product map used for query analysis
        self.code_product = {}
        for c in self.chunks:
            for code in filter(None, c.meta.get("error_codes", "").split(",")):
                self.code_product[code] = c.meta["product"]

    def __len__(self):
        return len(self.chunks)


if __name__ == "__main__":
    prof = build()
    print(json.dumps({k: prof[k] for k in ("n_docs", "n_chunks", "by_type", "by_tier")}))
    print("index written to", INDEX_DIR, file=sys.stderr)
