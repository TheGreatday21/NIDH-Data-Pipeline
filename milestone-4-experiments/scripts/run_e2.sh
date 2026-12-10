#!/usr/bin/env bash
# Runs Annex A E2 Campaign Burst (5/15/10 min trapezoid @ 815/k plateau) + 2x & 3x 5-min step-stress
set -euo pipefail
source "$(cd "$(dirname "$0")" && pwd)/common.sh"

K="${NIDH_SCALE_K:-10}"
TIME_SCALE="1.0"
BASE_OUT="$M4_DIR/results"
if [[ "${FAST_DRY_RUN:-0}" == "1" ]]; then
  TIME_SCALE="0.05"
  BASE_OUT="$M4_DIR/results/dry_run"
fi

ensure_stack_healthy
OUT_DIR="$BASE_OUT/e2_campaign_burst"
rm -rf "$OUT_DIR" && mkdir -p "$OUT_DIR"
reset_state_clean
start_telemetry_samplers "$OUT_DIR"
trap stop_telemetry_samplers EXIT

echo "============================================================"
echo "  MILESTONE 4 — E2 Campaign Burst + 2x/3x Step-Stress (k=$K)"
echo "============================================================"
python3 "$M4_DIR/scripts/load_runner.py" \
  --mode e2 --k "$K" --batch-size 50 --time-scale "$TIME_SCALE" \
  --child-start 350000 --out-dir "$OUT_DIR"

run_reconciliation "$OUT_DIR" "--global-phantom-check"
stop_telemetry_samplers
trap - EXIT
echo "=== E2 complete! Evidence saved under $OUT_DIR ==="
