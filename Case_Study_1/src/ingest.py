"""Corpus loading, profiling and source-type-aware chunking."""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "data" / "synthetic"

CODE_RE = re.compile(r"\b([ELC]-\d{3,4})\b")
SKU_RE = re.compile(r"\bNW-[A-Z0-9]+(?:-[A-Z0-9]+)+\b")
VER_RE = re.compile(r"\b(?:firmware|fw|version|release|app)\s*v?(\d+\.\d+(?:\.\d+)?)\b", re.I)


@dataclass
class Doc:
    meta: dict
    body: str

    @property
    def id(self) -> str:
        return self.meta["id"]


@dataclass
class Chunk:
    chunk_id: str
    doc_id: str
    text: str
    section: str
    meta: dict = field(default_factory=dict)


def load_docs(root: Path = CORPUS) -> list[Doc]:
    docs = []
    for p in sorted(Path(root).rglob("*.md")):
        raw = p.read_text()
        _, head, body = raw.split("---\n", 2)
        meta = dict(line.split(": ", 1) for line in head.strip().splitlines() if ": " in line)
        docs.append(Doc(meta, body.strip()))
    return docs


def extract_identifiers(text: str) -> dict:
    return dict(codes=sorted(set(CODE_RE.findall(text))), skus=sorted(set(SKU_RE.findall(text))),
                versions=sorted(set(VER_RE.findall(text))))


def _split_long(text: str, max_chars: int, overlap: int) -> list[str]:
    """Split an oversized section on line boundaries (never mid-step), with overlap."""
    if len(text) <= max_chars:
        return [text]
    lines, parts, cur = text.splitlines(), [], ""
    for ln in lines:
        if cur and len(cur) + len(ln) + 1 > max_chars:
            parts.append(cur)
            cur = cur[-overlap:] + "\n" + ln if overlap else ln
        else:
            cur = f"{cur}\n{ln}" if cur else ln
    if cur:
        parts.append(cur)
    return parts


def _sections(body: str, marker: str) -> list[tuple[str, str]]:
    """Split markdown body on lines starting with `marker` (e.g. '### '). Returns (heading, text)."""
    out, head, buf = [], "", []
    for ln in body.splitlines():
        if ln.startswith(marker):
            if buf:
                out.append((head, "\n".join(buf).strip()))
            head, buf = ln[len(marker):].strip(), [ln]
        else:
            buf.append(ln)
    if buf:
        out.append((head, "\n".join(buf).strip()))
    return [(h, t) for h, t in out if t.strip()]


def _pack(secs: list[tuple[str, str]], limit: int) -> list[tuple[str, str]]:
    """Greedily merge consecutive header sections while they fit in `limit` (split only at headers)."""
    out: list[tuple[str, str]] = []
    for h, t in secs:
        if out and len(out[-1][1]) + len(t) + 2 <= limit:
            out[-1] = (out[-1][0], out[-1][1] + "\n\n" + t)
        else:
            out.append((h, t))
    return out


def chunk_doc(doc: Doc, cfg: dict) -> list[Chunk]:
    """Source-type-aware chunking:
    - manual: one chunk per '### ' subsection (a whole procedure or ONE error entry) so steps stay intact
    - wiki:   one chunk per '## ' section header
    - ticket: the whole ticket (short; the resolution summary stays attached to the symptom)
    """
    c, m = cfg["chunking"], doc.meta
    st = m["source_type"]
    prefix = f"[{m['title']} | {m['product']} | v{m['doc_version']}]"
    if st == "manual":
        # every '##'/'###' block becomes its own chunk; '### ' blocks hold procedures / single errors
        secs = []
        for h2, t2 in _sections(doc.body, "## "):
            if "### " in t2:
                secs += [(h, t) for h, t in _sections(t2, "### ") if h]
            else:
                secs.append((h2, t2))
        limit = c["manual_max_chars"]
    elif st == "wiki":
        limit = c["wiki_max_chars"]
        secs = _pack(_sections(doc.body, "## ") or [("", doc.body)], limit)
    else:
        secs, limit = [("ticket", doc.body)], c["ticket_max_chars"]
    chunks = []
    for h, t in secs:
        if not h and st == "manual":
            continue  # title/preamble line only
        for j, part in enumerate(_split_long(t, limit, c["overlap_chars"])):
            cid = f"{doc.id}#{len(chunks)}"
            chunks.append(Chunk(cid, doc.id, f"{prefix} {h}\n{part}".strip(), h, dict(m)))
    return chunks


def chunk_fixed(doc: Doc, size: int, overlap: int) -> list[Chunk]:
    """Ablation baseline: one fixed character window for every source type."""
    m, text, out, i = doc.meta, doc.body, [], 0
    prefix = f"[{m['title']} | {m['product']} | v{m['doc_version']}]"
    step = max(size - overlap, 1)
    while i < len(text):
        out.append(Chunk(f"{doc.id}#{len(out)}", doc.id, f"{prefix}\n{text[i:i + size]}", "", dict(m)))
        i += step
    return out


def chunk_corpus(docs: list[Doc], cfg: dict, strategy: str = "type_aware", fixed_size: int = 500) -> list[Chunk]:
    out = []
    for d in docs:
        out += chunk_doc(d, cfg) if strategy == "type_aware" else chunk_fixed(d, fixed_size, cfg["chunking"]["overlap_chars"])
    return out


def profile(docs: list[Doc], chunks: list[Chunk]) -> dict:
    """Corpus profile - run before indexing (PDF hint)."""
    by = Counter(d.meta["source_type"] for d in docs)
    tiers = Counter(d.meta["tier"] for d in docs)
    lens = {t: [len(d.body) for d in docs if d.meta["source_type"] == t] for t in by}
    cl = {t: [len(c.text) for c in chunks if c.meta["source_type"] == t] for t in by}
    return dict(
        n_docs=len(docs), n_chunks=len(chunks), by_type=dict(by), by_tier=dict(tiers),
        doc_chars={t: dict(min=min(v), mean=round(sum(v) / len(v)), max=max(v)) for t, v in lens.items()},
        chunk_chars={t: dict(min=min(v), mean=round(sum(v) / len(v)), max=max(v), n=len(v)) for t, v in cl.items()},
        error_codes=len({code for d in docs for code in d.meta.get("error_codes", "").split(",") if code}),
        versions_per_product={p: sorted({d.meta["doc_version"] for d in docs if d.meta["product"] == p and d.meta["source_type"] == "manual"})
                              for p in sorted({d.meta["product"] for d in docs})},
    )


if __name__ == "__main__":
    import json
    import yaml
    cfg = yaml.safe_load(open(ROOT / "config" / "versions.yaml"))
    ds = load_docs()
    print(json.dumps(profile(ds, chunk_corpus(ds, cfg)), indent=2))
