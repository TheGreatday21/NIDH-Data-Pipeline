#!/usr/bin/env bash
# Runs Annex A E6 (Duplicates & 100 Conflicts) and Annex C D1 (20x Post-ACK Durability Kills)
set -euo pipefail
source "$(cd "$(dirname "$0")" && pwd)/common.sh"

BASE_OUT="$M4_DIR/results"
if [[ "${FAST_DRY_RUN:-0}" == "1" ]]; then
  BASE_OUT="$M4_DIR/results/dry_run"
fi

ensure_stack_healthy

# --- E6: Duplicates & 100 Concurrent Child Conflicts ---
echo "============================================================"
echo "  MILESTONE 4 — E6: Duplicates & 100 Concurrent Edits"
echo "============================================================"
OUT_E6="$BASE_OUT/e6_duplicates_conflicts"
rm -rf "$OUT_E6" && mkdir -p "$OUT_E6"
reset_state_clean
start_telemetry_samplers "$OUT_E6"
trap stop_telemetry_samplers EXIT

python3 "$M4_DIR/scripts/load_runner.py" --mode e6 --child-start 1 --out-dir "$OUT_E6"
run_reconciliation "$OUT_E6" "--global-phantom-check"
stop_telemetry_samplers

# --- D1: 20x Post-ACK Hard-Kill Durability Test ---
echo ""
echo "============================================================"
echo "  MILESTONE 4 — D1: Durability Test (20x ACK -> SIGKILL)"
echo "============================================================"
OUT_D1="$BASE_OUT/d1_durability"
rm -rf "$OUT_D1" && mkdir -p "$OUT_D1"
reset_state_clean
start_telemetry_samplers "$OUT_D1"

D1_RUNS=20
[[ "${FAST_DRY_RUN:-0}" == "1" ]] && D1_RUNS=5

python3 "$M4_DIR/scripts/load_runner.py" --mode d1 --runs "$D1_RUNS" --kill-container nidh-broker-1 --child-start 50000 --out-dir "$OUT_D1"
run_reconciliation "$OUT_D1" "--global-phantom-check"
stop_telemetry_samplers
trap - EXIT

echo "=== E6 and D1 complete! Evidence saved under $OUT_E6 and $OUT_D1 ==="
