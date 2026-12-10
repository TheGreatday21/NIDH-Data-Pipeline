#!/usr/bin/env bash
# Runs Annex A E5 Planned Downtime: 10-min E1 load while performing rolling restart of ingest-1 then ingest-2
set -euo pipefail
source "$(cd "$(dirname "$0")" && pwd)/common.sh"

K="${NIDH_SCALE_K:-10}"
DURATION=600
T1=180
T2=360
BASE_OUT="$M4_DIR/results"

if [[ "${FAST_DRY_RUN:-0}" == "1" ]]; then
  DURATION=60
  T1=18
  T2=38
  BASE_OUT="$M4_DIR/results/dry_run"
fi

ensure_stack_healthy
OUT_DIR="$BASE_OUT/e5_planned_downtime"
rm -rf "$OUT_DIR" && mkdir -p "$OUT_DIR"
reset_state_clean
start_telemetry_samplers "$OUT_DIR"
trap stop_telemetry_samplers EXIT

echo "============================================================"
echo "  MILESTONE 4 — E5 Planned Downtime (Rolling Restart under E1)"
echo "============================================================"
python3 "$M4_DIR/scripts/load_runner.py" \
  --mode e1 --k "$K" --duration "$DURATION" --batch-size 50 \
  --child-start 500000 --run-label "E5" --out-dir "$OUT_DIR" &
LOAD_PID=$!

sleep "$T1"
T_R1=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
echo "[E5] Rolling restart step 1/2 at $T_R1: restarting nidh-ingest-1 (nidh-ingest-2 remains live)..."
docker restart nidh-ingest-1 >/dev/null

sleep $((T2 - T1))
T_R2=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
echo "[E5] Rolling restart step 2/2 at $T_R2: restarting nidh-ingest-2 (nidh-ingest-1 is live)..."
docker restart nidh-ingest-2 >/dev/null

wait "$LOAD_PID"

cat > "$OUT_DIR/rolling_timeline.json" <<EOF
{
  "component": "ingest-api (nidh-ingest-1 then nidh-ingest-2)",
  "restart_1_utc": "$T_R1",
  "restart_2_utc": "$T_R2",
  "duration_sec": $DURATION
}
EOF

run_reconciliation "$OUT_DIR" "--global-phantom-check"
stop_telemetry_samplers
trap - EXIT
echo "=== E5 complete! Check $OUT_DIR/summary.json for acknowledged vs failed requests and reconciliation.json ==="
