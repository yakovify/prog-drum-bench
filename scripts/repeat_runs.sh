#!/usr/bin/env bash
# Usage: scripts/repeat_runs.sh <model_id> <tag> <n_runs> <lane_budget_usd> [extra run args...]
# Runs n_runs full passes sequentially; each run is capped at the lane budget still remaining.
set -u
cd "$(dirname "$0")/.."; . .venv/bin/activate
test -n "${OPENROUTER_API_KEY:-}" || { echo "OPENROUTER_API_KEY not set"; exit 2; }
model=$1 tag=$2 n=$3 budget=$4; shift 4
spent=0
for i in $(seq 1 "$n"); do
  left=$(python -c "print(round($budget-$spent,4))")
  if python -c "import sys; sys.exit(0 if $left>0.05 else 1)"; then :; else echo "lane budget exhausted"; break; fi
  out="results/$(date +%Y%m%d-%H%M%S)_openrouter_${tag}_rep$i"
  python -m benchmark.cli run --model openrouter --model-id "$model" --out "$out" --max-cost "$left" "$@" | grep -E "^results|STOP|FAIL"
  c=$(python -c "import json;print(json.load(open('$out/run.json'))['total_cost_usd'])")
  spent=$(python -c "print($spent+$c)"); echo "$tag rep$i cost=$c lane_spent=$spent"
done
