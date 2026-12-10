#!/usr/bin/env bash
# Stop NIDH prototype cleanly. Pass `--wipe` to delete ALL volumes, generated data & logs (Annex B cleanup).
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT_DIR"

if [[ "${1:-}" == "--wipe" ]]; then
  echo "[cleanup] Stopping containers and permanently deleting all synthetic data, volumes, logs & certs..."
  docker compose down -v --remove-orphans
  rm -rf logs/* data/* certs/*
  echo "[cleanup] Full Annex B local wipe complete."
else
  echo "[stop] Stopping NIDH containers (volumes preserved; use './stop.sh --wipe' to delete synthetic data)..."
  docker compose down --remove-orphans
fi
