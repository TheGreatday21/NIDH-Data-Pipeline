#!/usr/bin/env bash
# Shared experiment helpers for Milestone 4 (topology discovery, reset, telemetry, faults, reconciliation)
set -euo pipefail

M4_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
M3_DIR="$(cd "$M4_DIR/../milestone-3-prototype" && pwd)"

get_core_containers() {
  local discovered
  discovered=$(docker compose -f "$M3_DIR/docker-compose.yml" config --services 2>/dev/null \
    | grep -Ev '^(db-init|kafka-init|prometheus|grafana)$' \
    | sed 's/^/nidh-/' || true)
  if [[ -n "$discovered" ]]; then
    printf '%s\n' "$discovered"
    return 0
  fi
  printf '%s\n' \
    nidh-db-1 nidh-db-2 nidh-db-3 \
    nidh-broker-1 nidh-broker-2 nidh-broker-3 \
    nidh-ingest-1 nidh-ingest-2 \
    nidh-vacc-processor nidh-vacc-processor-2 nidh-sensor-processor \
    nidh-read-api nidh-valkey nidh-nginx
}

ensure_stack_healthy() {
  local c
  while IFS= read -r c; do
    [[ -z "$c" ]] && continue
    if [[ "$(docker inspect -f '{{.State.Running}}' "$c" 2>/dev/null || echo false)" != "true" ]]; then
      echo "[common] Starting stopped container $c..."
      docker start "$c" >/dev/null
    fi
  done < <(get_core_containers)
  docker network connect --alias db-1 nidh-net nidh-db-1 >/dev/null 2>&1 || true

  for _ in $(seq 1 30); do
    if curl -skf https://localhost:8443/ingest/healthz >/dev/null 2>&1 && \
       curl -skf https://localhost:8443/healthz >/dev/null 2>&1; then
      return 0
    fi
    sleep 2
  done
  echo "[common] ERROR: NIDH stack is not healthy. Run 'cd ../milestone-3-prototype && bash start.sh' first." >&2
  exit 1
}

reset_state_clean() {
  echo "[common] Resetting CockroachDB tables & Valkey cache for a clean experiment..."
  sleep 2
  local sql="TRUNCATE TABLE nidh.vaccination_events, nidh.children, nidh.ingestion_batches, nidh.rejected_records, nidh.sensor_readings, nidh.cold_chain_alerts, nidh.outbox_notifications, nidh.audit_read_log, nidh.mv_national_summary, nidh.mv_district_daily_coverage, nidh.mv_facility_activity;"
  for db in nidh-db-1 nidh-db-2 nidh-db-3; do
    if docker exec "$db" /cockroach/cockroach sql --insecure -e "$sql" >/dev/null 2>&1; then
      break
    fi
  done
  docker exec nidh-valkey valkey-cli FLUSHALL >/dev/null 2>&1 || true
  echo "[common] Clean state ready (0 rows in DB, empty Valkey cache)."
}

fault_description() {
  case "$1" in
    F1) echo "Hard-stop one CockroachDB node (nidh-db-1)" ;;
    F2) echo "Hard-stop one Apache Kafka KRaft broker (nidh-broker-1)" ;;
    F3) echo "Hard-stop one Vaccination Batch processor replica (nidh-vacc-processor)" ;;
    F5) echo "Network-partition CockroachDB node (nidh-db-1) from nidh-net" ;;
    F6) echo "Restart one ingestion replica (nidh-ingest-1)" ;;
    *) echo "Unknown fault ID: $1" >&2; return 1 ;;
  esac
}

inject_fault() {
  case "$1" in
    F1) docker kill nidh-db-1 >/dev/null ;;
    F2) docker kill nidh-broker-1 >/dev/null ;;
    F3) docker kill nidh-vacc-processor >/dev/null ;;
    F5) docker network disconnect nidh-net nidh-db-1 ;;
    F6) docker restart nidh-ingest-1 >/dev/null ;;
    *) echo "Unknown fault ID: $1" >&2; return 1 ;;
  esac
}

recover_fault() {
  case "$1" in
    F1) docker start nidh-db-1 >/dev/null ;;
    F2) docker start nidh-broker-1 >/dev/null ;;
    F3) docker start nidh-vacc-processor >/dev/null ;;
    F5) docker network connect --alias db-1 nidh-net nidh-db-1 ;;
    F6) true ;;
    *) echo "Unknown fault ID: $1" >&2; return 1 ;;
  esac
}

run_one_fault() {
  local fault_id="$1"
  local child_start="$2"
  local base_out="$3"
  local k="$4"
  local steady_pre="$5"
  local fault_hold="$6"
  local observe_post="$7"
  local total_dur=$((steady_pre + fault_hold + observe_post))
  local desc
  desc="$(fault_description "$fault_id")"

  local out_dir="$base_out/e4_${fault_id}"
  rm -rf "$out_dir" && mkdir -p "$out_dir"
  ensure_stack_healthy
  reset_state_clean
  start_telemetry_samplers "$out_dir"
  trap stop_telemetry_samplers EXIT

  echo "=== [E4-$fault_id] $desc (${steady_pre}s pre / ${fault_hold}s fault / ${observe_post}s post) ==="
  local t_start t_inject t_recover t_end
  t_start=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
  python3 "$M3_DIR/scripts/workload_harness.py" \
    --mode e1 --k "$k" --duration "$total_dur" --batch-size 50 \
    --child-start "$child_start" --run-label "E4${fault_id}" --out-dir "$out_dir" &
  local load_pid=$!

  sleep "$steady_pre"
  t_inject=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
  echo "[E4-$fault_id] Injecting fault at $t_inject"
  inject_fault "$fault_id"

  sleep "$fault_hold"
  t_recover=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
  echo "[E4-$fault_id] Recovering fault at $t_recover"
  recover_fault "$fault_id"

  wait "$load_pid"
  t_end=$(date -u +"%Y-%m-%dT%H:%M:%SZ")

  cat > "$out_dir/fault_timeline.json" <<EOF
{
  "fault_id": "$fault_id",
  "description": "$desc",
  "t_start_utc": "$t_start",
  "t_inject_utc": "$t_inject",
  "t_recover_utc": "$t_recover",
  "t_end_utc": "$t_end",
  "steady_pre_sec": $steady_pre,
  "fault_hold_sec": $fault_hold,
  "observe_post_sec": $observe_post
}
EOF

  sleep 8
  run_reconciliation "$out_dir" "--global-phantom-check"
  stop_telemetry_samplers
  trap - EXIT
}

start_telemetry_samplers() {
  local out_dir="$1"
  mkdir -p "$out_dir"
  local stats_csv="$out_dir/docker_stats.csv"
  local lag_csv="$out_dir/kafka_lag.csv"
  echo "ts_utc,container,cpu_pct,mem_mib" > "$stats_csv"
  echo "ts_utc,vacc_lag,sensor_lag,live_db_nodes" > "$lag_csv"

  local containers=()
  while IFS= read -r c; do
    [[ -n "$c" ]] && containers+=("$c")
  done < <(get_core_containers)

  (
    while true; do
      ts=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
      docker stats --no-stream --format "{{.Name}},{{.CPUPerc}},{{.MemUsage}}" "${containers[@]}" \
        2>/dev/null | python3 -c '
import sys, re
ts = sys.argv[1]
for line in sys.stdin:
    parts = line.strip().split(",")
    if len(parts) < 3: continue
    name, cpu, mem_raw = parts[0], parts[1].replace("%","").strip(), parts[2].split("/")[0].strip()
    m = re.match(r"([0-9.]+)\s*([A-Za-z]+)", mem_raw)
    mib = 0.0
    if m:
        val, unit = float(m.group(1)), m.group(2).lower()
        if "gib" in unit or "gb" in unit: mib = val * 1024.0
        elif "kib" in unit or "kb" in unit: mib = val / 1024.0
        else: mib = val
    print(f"{ts},{name},{cpu},{mib:.2f}")
' "$ts" >> "$stats_csv" || true
      sleep 10
    done
  ) &
  STATS_PID=$!

  (
    while true; do
      ts=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
      python3 -c '
import urllib.request, json, sys
ts = sys.argv[1]
def q(expr):
    try:
        url = "http://localhost:9090/api/v1/query?query=" + urllib.request.quote(expr)
        with urllib.request.urlopen(url, timeout=2) as r:
            res = json.loads(r.read())["data"]["result"]
            return float(res[0]["value"][1]) if res else -1
    except Exception:
        return -1
vlag = q("sum(nidh_kafka_total_lag{topic=\"vaccination-events\"})")
slag = q("sum(nidh_kafka_total_lag{topic=\"sensor-readings\"})")
dbn  = q("max(liveness_livenodes)")
print(f"{ts},{int(vlag)},{int(slag)},{int(dbn)}")
' "$ts" >> "$lag_csv" || true
      sleep 5
    done
  ) &
  LAG_PID=$!
}

stop_telemetry_samplers() {
  if [[ -n "${STATS_PID:-}" ]]; then kill "$STATS_PID" 2>/dev/null || true; wait "$STATS_PID" 2>/dev/null || true; fi
  if [[ -n "${LAG_PID:-}" ]]; then kill "$LAG_PID" 2>/dev/null || true; wait "$LAG_PID" 2>/dev/null || true; fi
}

run_reconciliation() {
  local out_dir="$1"
  local extra_flag="${2:-}"
  echo "[common] Running Annex C reconciliation on $out_dir..."
  python3 "$M3_DIR/scripts/reconcile.py" --log-dir "$out_dir" --drain-timeout 300 $extra_flag
}
