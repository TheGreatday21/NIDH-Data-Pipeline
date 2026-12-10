#!/usr/bin/env bash
# Runs Annex A E4 fault injection (pass fault IDs as arguments; defaults to F1 F5 F2).
set -euo pipefail
source "$(cd "$(dirname "$0")" && pwd)/common.sh"

K="${NIDH_SCALE_K:-10}"
STEADY_PRE=300
FAULT_HOLD=120
OBSERVE_POST=300
BASE_OUT="$M4_DIR/results"

if [[ "${FAST_DRY_RUN:-0}" == "1" ]]; then
  STEADY_PRE=20
  FAULT_HOLD=20
  OBSERVE_POST=20
  BASE_OUT="$M4_DIR/results/dry_run"
fi

FAULTS=("$@")
if [[ ${#FAULTS[@]} -eq 0 ]]; then
  FAULTS=("F1" "F5" "F2")
fi

child_start=600000
for fault_id in "${FAULTS[@]}"; do
  run_one_fault "$fault_id" "$child_start" "$BASE_OUT" "$K" "$STEADY_PRE" "$FAULT_HOLD" "$OBSERVE_POST"
  child_start=$((child_start + 100000))
done

echo "=== E4 fault experiments (${FAULTS[*]}) complete ==="
