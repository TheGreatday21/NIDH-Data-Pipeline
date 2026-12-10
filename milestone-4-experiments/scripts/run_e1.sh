#!/usr/bin/env bash
# Runs Annex A E1 Baseline: 611/k vacc/s + 53/k sensor/s for 10 min, repeated 3 times (report spread)
set -euo pipefail
source "$(cd "$(dirname "$0")" && pwd)/common.sh"

K="${NIDH_SCALE_K:-10}"
DURATION=600
BASE_OUT="$M4_DIR/results"
if [[ "${FAST_DRY_RUN:-0}" == "1" ]]; then
  DURATION=45
  BASE_OUT="$M4_DIR/results/dry_run"
fi

ensure_stack_healthy

for RUN in 1 2 3; do
  echo "============================================================"
  echo "  MILESTONE 4 — E1 Baseline Run $RUN / 3 (k=$K, duration=${DURATION}s)"
  echo "============================================================"
  OUT_DIR="$BASE_OUT/e1_run${RUN}"
  rm -rf "$OUT_DIR" && mkdir -p "$OUT_DIR"
  reset_state_clean
  start_telemetry_samplers "$OUT_DIR"
  trap stop_telemetry_samplers EXIT

  CHILD_START=$(( (RUN - 1) * 100000 + 1 ))
  python3 "$M4_DIR/scripts/load_runner.py" \
    --mode e1 --k "$K" --duration "$DURATION" --batch-size 50 \
    --child-start "$CHILD_START" --run-label "E1R${RUN}" --out-dir "$OUT_DIR"

  run_reconciliation "$OUT_DIR" "--global-phantom-check"
  stop_telemetry_samplers
  trap - EXIT
done

echo "=== All 3 E1 baseline runs complete! ==="
