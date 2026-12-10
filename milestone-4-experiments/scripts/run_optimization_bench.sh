#!/usr/bin/env bash
# Milestone 4 optimization verification benchmark (E6 regression + 300 s @ 244.5 events/s step).
set -euo pipefail
source "$(cd "$(dirname "$0")" && pwd)/common.sh"
cd "$M4_DIR"

echo "=== [OPT Step 1/3] Restoring db-1 and starting processor replicas ==="
(
  cd "$M3_DIR"
  docker compose up -d --no-deps --force-recreate db-1
  sleep 8
  docker compose up -d --no-build --no-deps --force-recreate vacc-processor vacc-processor-2 prometheus
)
sleep 12
ensure_stack_healthy

echo "=== [OPT Step 2/3] E6 regression check ==="
OUT_REG="$M4_DIR/results/opt_e6_regression"
rm -rf "$OUT_REG" && mkdir -p "$OUT_REG"
reset_state_clean
python3 "$M3_DIR/scripts/workload_harness.py" --mode e6 --child-start 1 --out-dir "$OUT_REG"
run_reconciliation "$OUT_REG" "--global-phantom-check"

echo "=== [OPT Step 3/3] E2 3x step-stress (244.5/s x 300 s) ==="
OUT_OPT="$M4_DIR/results/opt_e2_step3x"
rm -rf "$OUT_OPT" && mkdir -p "$OUT_OPT"
reset_state_clean
start_telemetry_samplers "$OUT_OPT"
trap stop_telemetry_samplers EXIT

python3 "$M3_DIR/scripts/workload_harness.py" \
  --mode const --k 10 --rate 244.5 --duration 300 --batch-size 50 \
  --child-start 200000 --run-label OPT3X --phase-name opt_step_3x \
  --max-retries 2 --max-workers 32 --out-dir "$OUT_OPT"

run_reconciliation "$OUT_OPT" "--global-phantom-check"
stop_telemetry_samplers
trap - EXIT

python3 - "$OUT_OPT" <<'PYEOF'
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path("scripts").resolve()))
import analyze_results as ar
d = Path(sys.argv[1])
res = {
    "summary": json.loads((d / "summary.json").read_text(encoding="utf-8")),
    "reconciliation": json.loads((d / "reconciliation.json").read_text(encoding="utf-8")),
    "resources": ar.parse_docker_stats(d / "docker_stats.csv"),
    "lag_stats": ar.parse_max_lag(d / "kafka_lag.csv"),
}
(d / "opt_report.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
print(json.dumps(res, indent=2))
PYEOF
