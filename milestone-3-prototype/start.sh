#!/usr/bin/env bash
# Single reproducible cold-start command for the NIDH Milestone 3 Prototype
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT_DIR"

echo "=== NIDH Prototype Cold Start (k=10, ARM64 Docker Compose) ==="

# 1. Ensure mock .env exists (never commits secrets; copied from .env.example)
if [[ ! -f .env ]]; then
  cp .env.example .env
  echo "[init] Created local .env from .env.example (mock credentials only)"
fi

# 2. Ensure mock SMS log directory exists
mkdir -p logs data

# 3. Generate self-signed TLS certificates if absent (Annex B)
bash scripts/generate_certs.sh

# 4. Build & start the full multi-node stack
docker compose up -d --build

# 5. Wait for Nginx HTTPS gateway health
echo "[wait] Waiting for HTTPS gateway (https://localhost:8443/ingest/healthz)..."
for i in $(seq 1 40); do
  if curl -skf https://localhost:8443/ingest/healthz >/dev/null 2>&1 && \
     curl -skf https://localhost:8443/healthz >/dev/null 2>&1; then
    echo ""
    echo "=== NIDH Prototype is READY! ==="
    echo "  HTTPS Dashboard & API : https://localhost:8443/"
    echo "  Grafana Monitoring    : http://localhost:3000/  (nidh_admin / mock-grafana-pass-2026)"
    echo "  Prometheus Metrics    : http://localhost:9090/"
    echo "  CockroachDB Admin UI  : http://localhost:8080/"
    echo "  Mock SMS Log File     : $ROOT_DIR/logs/mock_sms.log"
    exit 0
  fi
  sleep 2
done

echo "[error] Services did not become healthy in time. Inspect logs with: docker compose logs --tail=50"
exit 1
