#!/usr/bin/env bash
# Applies CRDB_CLUSTER_ORG and CRDB_ENTERPRISE_LICENSE from local git-ignored .env to the running cluster
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
set -a
source "$ROOT_DIR/.env"
set +a

if [[ -z "${CRDB_CLUSTER_ORG:-}" || -z "${CRDB_ENTERPRISE_LICENSE:-}" ]]; then
  echo "[license] No CRDB_CLUSTER_ORG / CRDB_ENTERPRISE_LICENSE configured in .env; skipping."
  exit 0
fi

docker exec nidh-db-1 /cockroach/cockroach sql --insecure -e "SET CLUSTER SETTING cluster.organization = '${CRDB_CLUSTER_ORG}';"
docker exec nidh-db-1 /cockroach/cockroach sql --insecure -e "SET CLUSTER SETTING enterprise.license = '${CRDB_ENTERPRISE_LICENSE}';"
echo "[license] Verifying active cluster settings:"
docker exec nidh-db-1 /cockroach/cockroach sql --insecure -e "SHOW CLUSTER SETTING cluster.organization;"
docker exec nidh-db-1 /cockroach/cockroach sql --insecure -e "SELECT crdb_internal.active_enterprise_license_type();" 2>/dev/null || \
  docker exec nidh-db-1 /cockroach/cockroach sql --insecure -e "SELECT left(value, 24) || '...' AS license_prefix FROM crdb_internal.cluster_settings WHERE variable = 'enterprise.license';"
