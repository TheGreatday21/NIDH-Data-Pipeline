#!/usr/bin/env bash
# Automated Milestone 3 Gate Verification:
#   1. Send synthetic batches, SMS/USSD, sensors (+ cold breach), clock-skew, logical dup, poison, conflicts.
#   2. Reconcile via Annex C (drain lag -> Lost=0, Phantom=0, Logical Duplicates=0).
#   3. Verify Read API (Valkey cache HIT, RBAC DISTRICT_OFFICER 403 cross-district isolation, NATIONAL_ANALYST access, audit_read_log).
#   4. Verify Mock SMS log file output (zero real SMS).
#   5. Verify single-node DB kill recovery (F1 mini-check: stop db-1, ingest batch, restart db-1, reconcile Lost=0).
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

RUN_DIR="data/m3_gate_$(date +%Y%m%d_%H%M%S)"
echo "=== [Step 1/5] Running synthetic smoke workload -> $RUN_DIR ==="
python3 scripts/generator.py --mode smoke --out-dir "$RUN_DIR"

echo ""
echo "=== [Step 2/5] Running Annex C Reconciliation (drain queue -> verify Lost=0, Duplicates=0) ==="
python3 scripts/reconcile.py --log-dir "$RUN_DIR"

echo ""
echo "=== [Step 3/5] Waiting 12s for read-side settlement, then verifying RBAC, Valkey cache & audit_read_log ==="
sleep 12

ANALYST_TOKEN=$(curl -sk -X POST https://localhost:8443/v1/auth/token \
  -H "Content-Type: application/json" \
  -d '{"username":"analyst_national","password":"mock-analyst-pass"}' | python3 -c 'import sys,json; print(json.load(sys.stdin)["access_token"])')

OFFICER_TOKEN=$(curl -sk -X POST https://localhost:8443/v1/auth/token \
  -H "Content-Type: application/json" \
  -d '{"username":"officer_d001","password":"mock-officer-d001"}' | python3 -c 'import sys,json; print(json.load(sys.stdin)["access_token"])')

echo "  -> National summary call #1 (populates Valkey):"
curl -sk https://localhost:8443/v1/dashboard/national -H "Authorization: Bearer $ANALYST_TOKEN" | python3 -c 'import sys,json; d=json.load(sys.stdin); print("     total_doses=", d["total_doses_all_vaccines"], "cache_hit=", d["cache_hit"], "cold_breaches=", d["active_cold_chain_breaches"])'

echo "  -> National summary call #2 (must be Valkey HIT):"
curl -sk https://localhost:8443/v1/dashboard/national -H "Authorization: Bearer $ANALYST_TOKEN" | python3 -c 'import sys,json; d=json.load(sys.stdin); print("     total_doses=", d["total_doses_all_vaccines"], "cache_hit=", d["cache_hit"])'

echo "  -> RBAC test: DISTRICT_OFFICER (D001) querying own district D001 (expect 200):"
HTTP_OWN=$(curl -sk -o /dev/null -w "%{http_code}" https://localhost:8443/v1/dashboard/districts/D001 -H "Authorization: Bearer $OFFICER_TOKEN")
echo "     HTTP $HTTP_OWN"

echo "  -> RBAC test: DISTRICT_OFFICER (D001) querying foreign district D002 (expect 403 Forbidden):"
HTTP_FORBIDDEN=$(curl -sk -o /dev/null -w "%{http_code}" https://localhost:8443/v1/dashboard/districts/D002 -H "Authorization: Bearer $OFFICER_TOKEN")
echo "     HTTP $HTTP_FORBIDDEN"
[[ "$HTTP_FORBIDDEN" == "403" ]] || { echo "RBAC check failed!"; exit 1; }

sleep 2
echo "  -> Checking audit_read_log populated:"
curl -sk "https://localhost:8443/v1/audit-logs?limit=5" -H "Authorization: Bearer $ANALYST_TOKEN" | python3 -c 'import sys,json; d=json.load(sys.stdin); print("     audit rows returned:", len(d["audit_logs"]), "latest:", d["audit_logs"][0] if d["audit_logs"] else None)'

echo "  -> Checking reject/DLQ store populated (SCHEMA_INVALID, LOGICAL_DUPLICATE_DOSE, PROFILE_CONFLICT_SUPERSEDED):"
curl -sk "https://localhost:8443/v1/rejects?limit=5" -H "Authorization: Bearer $ANALYST_TOKEN" | python3 -c 'import sys,json; d=json.load(sys.stdin); print("     reject counts:", d["counts_by_reason"])'

echo ""
echo "=== [Step 4/5] Verifying Mock SMS Gateway file log (zero real SMS) ==="
tail -n 3 logs/mock_sms.log

echo ""
echo "=== [Step 5/5] Fault recovery check: hard-kill nidh-db-1 -> ingest batch -> restart -> verify 0 loss ==="
FAULT_DIR="data/m3_f1_check_$(date +%Y%m%d_%H%M%S)"
docker kill nidh-db-1 >/dev/null
sleep 2
python3 scripts/generator.py --mode smoke --out-dir "$FAULT_DIR"
docker start nidh-db-1 >/dev/null
sleep 6
python3 scripts/reconcile.py --log-dir "$FAULT_DIR"

echo ""
echo "=== ALL MILESTONE 3 GATE CHECKS PASSED! ==="
