#!/usr/bin/env bash
# Re-run evaluation for BOTH pipeline versions after any tuning / architecture change (stale-threshold guard).
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PY:-.venv/bin/python}
$PY -m eval.run_eval --version both --split tune
$PY -m eval.run_eval --version both --split heldout
$PY -m eval.validate_gate
$PY -m eval.charts
