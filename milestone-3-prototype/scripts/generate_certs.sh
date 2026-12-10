#!/usr/bin/env bash
set -euo pipefail

CERT_DIR="$(cd "$(dirname "$0")/.." && pwd)/certs"
mkdir -p "$CERT_DIR"

if [[ -f "$CERT_DIR/nidh.crt" && -f "$CERT_DIR/nidh.key" ]]; then
  echo "[certs] Existing self-signed TLS certificate found in $CERT_DIR"
  exit 0
fi

echo "[certs] Generating self-signed TLS certificate (Annex B prototype encryption in transit)..."
openssl req -x509 -nodes -days 365 \
  -newkey rsa:2048 \
  -keyout "$CERT_DIR/nidh.key" \
  -out "$CERT_DIR/nidh.crt" \
  -subj "/C=UG/ST=Central/L=Kampala/O=NIDH-Prototype-Synthetic/CN=localhost" \
  -addext "subjectAltName=DNS:localhost,IP:127.0.0.1" >/dev/null 2>&1

chmod 600 "$CERT_DIR/nidh.key"
chmod 644 "$CERT_DIR/nidh.crt"
echo "[certs] Generated $CERT_DIR/nidh.crt and $CERT_DIR/nidh.key"
