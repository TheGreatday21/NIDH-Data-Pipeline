#!/usr/bin/env bash
# Runs the entire Annex A & C Milestone 4 experiment suite sequentially, then generates charts & summary tables
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

bash "$SCRIPT_DIR/run_e6_and_d1.sh"
bash "$SCRIPT_DIR/run_e1.sh"
bash "$SCRIPT_DIR/run_e3.sh"
bash "$SCRIPT_DIR/run_e5_rolling.sh"
bash "$SCRIPT_DIR/run_e4_faults.sh"
bash "$SCRIPT_DIR/run_e2.sh"

python3 "$SCRIPT_DIR/analyze_results.py"
echo "=== FULL MILESTONE 4 SUITE COMPLETE! Inspect results/ and charts/ ==="
