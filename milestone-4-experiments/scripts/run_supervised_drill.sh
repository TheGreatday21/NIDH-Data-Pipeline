#!/usr/bin/env bash
# 20-minute supervised session practice drill (baseline + drawn fault + Annex C reconciliation).
set -euo pipefail
source "$(cd "$(dirname "$0")" && pwd)/common.sh"

FAULTS=("F1" "F2" "F3" "F5" "F6")
DRAWN="${1:-${FAULTS[$((RANDOM % ${#FAULTS[@]}))]}}"
OUT_DIR="$M4_DIR/results/supervised_drill_${DRAWN}_$(date +%H%M%S)"
mkdir -p "$OUT_DIR"

ensure_stack_healthy
reset_state_clean

echo "=== [SUPERVISED DRILL] Drawn fault: $DRAWN ($(fault_description "$DRAWN")) ==="
python3 "$M3_DIR/scripts/workload_harness.py" --mode e1 --k 10 --duration 180 --batch-size 50 --child-start 1 --run-label "DRILLBASE" --out-dir "$OUT_DIR/baseline"
run_reconciliation "$OUT_DIR/baseline" "--global-phantom-check"

python3 "$M3_DIR/scripts/workload_harness.py" --mode e1 --k 10 --duration 180 --batch-size 50 --child-start 50000 --run-label "DRILL$DRAWN" --out-dir "$OUT_DIR/fault" &
LPID=$!
sleep 45
inject_fault "$DRAWN"
if [[ "$DRAWN" == "F3" ]]; then
  sleep 30
elif [[ "$DRAWN" != "F6" ]]; then
  sleep 60
fi
recover_fault "$DRAWN"

wait "$LPID"
sleep 8
run_reconciliation "$OUT_DIR/fault"
echo "=== [SUPERVISED DRILL $DRAWN] PASSED (evidence in $OUT_DIR) ==="
