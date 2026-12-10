#!/usr/bin/env bash
# Runs Annex A E3 Concurrent Users: 200 VUs (70% hot summaries / 30% facility queries) for 10 min during E1 writes
set -euo pipefail
source "$(cd "$(dirname "$0")" && pwd)/common.sh"

K="${NIDH_SCALE_K:-10}"
DURATION=600
VUS=200
BASE_OUT="$M4_DIR/results"
if [[ "${FAST_DRY_RUN:-0}" == "1" ]]; then
  DURATION=45
  BASE_OUT="$M4_DIR/results/dry_run"
fi

ensure_stack_healthy
OUT_DIR="$BASE_OUT/e3_concurrent_users"
rm -rf "$OUT_DIR" && mkdir -p "$OUT_DIR"
reset_state_clean

# Seed initial records & wait 12s so CQRS views (mv_*) are populated before 200 VUs start
echo "[E3] Seeding initial data & waiting 12s for CQRS view warm-up..."
python3 "$M3_DIR/scripts/generator.py" --mode smoke --out-dir "$OUT_DIR/seed_tmp" >/dev/null
sleep 12

start_telemetry_samplers "$OUT_DIR"
trap stop_telemetry_samplers EXIT

echo "============================================================"
echo "  MILESTONE 4 — E3: $VUS Concurrent Read VUs during E1 Writes (${DURATION}s)"
echo "============================================================"
# Start E1 baseline writes in background
python3 "$M4_DIR/scripts/load_runner.py" \
  --mode e1 --k "$K" --duration "$DURATION" --batch-size 50 \
  --child-start 10000 --run-label "E3W" --out-dir "$OUT_DIR" &
WRITE_PID=$!

# Run 200 concurrent virtual dashboard users concurrently
python3 "$M4_DIR/scripts/load_runner.py" \
  --mode e3 --vus "$VUS" --duration "$DURATION" --out-dir "$OUT_DIR"

wait "$WRITE_PID"
run_reconciliation "$OUT_DIR"
stop_telemetry_samplers
trap - EXIT
echo "=== E3 complete! Compare $OUT_DIR/summary.json (writes) vs E1 baseline & check $OUT_DIR/e3_summary.json (reads) ==="
