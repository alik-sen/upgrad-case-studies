#!/usr/bin/env bash
# Clean-environment smoke test: fresh venv -> install -> build corpus+index -> start API -> known + unknown query -> UI AppTest.
# Runs WITHOUT an OpenRouter key (extractive answers), so it is free and deterministic.   bash scripts/smoke.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMP="$(mktemp -d)"; trap 'kill $API_PID 2>/dev/null || true; rm -rf "$TMP"' EXIT
unset OPENROUTER_API_KEY
python3 -m venv "$TMP/venv"; PY="$TMP/venv/bin/python"
"$PY" -m pip install -q -r "$ROOT/requirements.txt"
cd "$ROOT"
"$PY" data/build_corpus.py >/dev/null
rm -rf .index && "$PY" -m src.index >/dev/null
"$PY" -m uvicorn api:app --port 8765 --log-level warning & API_PID=$!
for i in $(seq 1 60); do curl -sf localhost:8765/health >/dev/null && break; sleep 1; done
curl -sf localhost:8765/health
KNOWN=$(curl -sf localhost:8765/ask -H 'content-type: application/json' -d '{"question":"What does error E-4021 mean?","version":"v2"}')
UNKNOWN=$(curl -sf localhost:8765/ask -H 'content-type: application/json' -d '{"question":"What is the capital of France?","version":"v2"}')
"$PY" - "$KNOWN" "$UNKNOWN" <<'PYEOF'
import json, sys
k, u = json.loads(sys.argv[1]), json.loads(sys.argv[2])
assert k["status"] in ("answered", "extractive") and k["citations"], "known query must be cited"
assert k["citations"][0]["doc_id"].startswith(("MAN-R200", "WIKI-R200", "TICKET-R200")), k["citations"][0]["doc_id"]
assert u["status"] == "abstained" and u["escalated"] and not u["citations"], "unknown query must abstain + escalate"
print("API OK: known ->", k["status"], [c["doc_id"] for c in k["citations"]], "| unknown ->", u["status"])
PYEOF
"$PY" -m pytest tests/integration/test_app_smoke.py -q
echo "SMOKE TEST PASSED"
