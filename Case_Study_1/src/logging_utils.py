"""Per-query JSONL logging (latency, sources, confidence, route, fallback). The API key is never logged."""
from __future__ import annotations

import json
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG = ROOT / "logs" / "queries.jsonl"
_lock = threading.Lock()


def log_query(rec: dict, path: Path = LOG) -> None:
    blob = json.dumps(rec, default=str)
    path.parent.mkdir(parents=True, exist_ok=True)
    with _lock, open(path, "a") as f:
        f.write(blob + "\n")


def read_log(path: Path = LOG) -> list[dict]:
    if not Path(path).exists():
        return []
    return [json.loads(line) for line in open(path) if line.strip()]
