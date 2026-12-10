# NIDH Milestone 3 — Reproducible Scaled Local Prototype

This folder contains the complete, reproducible Docker Compose prototype of the **National Immunisation Data Hub (NIDH)** pipeline built directly from the Milestone 1 architecture and Milestone 2 tool selection.

> **Data Integrity & Privacy (Annex B):** All data generated and stored by this prototype is **100% synthetic** (`SYN-` + 10 digits, `F0001`–`F3200`, `D001`–`D150`, mock credentials only, mock SMS written to `logs/mock_sms.log`). No real patient, caregiver, facility, or Ministry data is ever used.

---

## 1. Tested Host Environment (Measured)

- **Machine:** MacBook Pro (2021), Apple M1 Pro (`aarch64` / ARM64), 16 GB RAM, 512 GB SSD.
- **Measured Docker Runtime:** `Arch=aarch64`, `CPUs=8`, `MemTotal=7.75 GiB` (`8.32 GB`), `192 GiB` free disk.
- **Scale Divisor:** `k = 10` (Annex A default: `320` facilities/sensors, `224` tablets, `20%` hot district `D001`, E1 `61/s` vacc & `5/s` sensors, E2 `82/s` plateau).

---

## 2. Single Reproducible Cold-Start Command

From inside `milestone-3-prototype/`:

```bash
bash start.sh
```

**What `start.sh` does:**
1. Copies `.env.example` → `.env` if absent (mock credentials only; `.env` is git-ignored).
2. Generates a self-signed TLS 1.3 X.509 certificate in `certs/` via `scripts/generate_certs.sh` (Annex B).
3. Runs `docker compose up -d --build` to launch the ARM64 Docker Compose stack (16 steady-state containers + 2 one-shot init jobs):
   - **3× CockroachDB v24.1.7** (`nidh-db-1/2/3`, Raft `RF=3`, `2-of-3` majority quorum, `SERIALIZABLE` isolation, `PRIMARY KEY ... USING HASH(child_id)`).
   - **3× Apache Kafka 3.9.1 KRaft** (`nidh-broker-1/2/3`, `RF=3`, `min.insync.replicas=2`, `acks=all`, isolated topics `vaccination-events` [6 partitions] & `sensor-readings` [3 partitions]).
   - **Nginx TLS 1.3 Proxy + Dual-Pool Rate Limiter** (`https://localhost:8443`) load-balancing **2× FastAPI Ingestion API** containers (`nidh-ingest-1`, `nidh-ingest-2` — validating auth, batch envelope `≤500`, and clock skew).
   - **Isolated Stream Processors** (`nidh-vacc-processor` + `nidh-vacc-processor-2` validating per-event `SYN-*`/schema, quarantining single bad rows to `rejected_records`, updating incremental CQRS views, and committing Kafka offsets post-DB; `nidh-sensor-processor` evaluating WHO `2.0–8.0 °C` breaches) + embedded **Mock SMS file logger** (`logs/mock_sms.log`).
   - **Valkey 8 Cache** (`nidh-valkey`) + **FastAPI Read API** (`nidh-read-api`, JWT RBAC + `audit_read_log` + minimal live dashboard at `https://localhost:8443/`).
   - **Prometheus** (`http://localhost:9090`) + **Pre-provisioned Grafana** (`http://localhost:3000`).
4. Waits until health checks confirm the pipeline is live.

**Stopping & Annex B Secure Cleanup:**
- Stop containers (preserve volumes): `bash stop.sh`
- Delete all containers, volumes, synthetic logs, and certs (Annex B post-panel wipe): `bash stop.sh --wipe`

---

## 3. Automated Milestone 3 Gate Verification

Once `bash start.sh` finishes, run the full end-to-end verification script:

```bash
python3 -m unittest discover -s tests -t .
bash scripts/smoke_verify.sh
```

This verifies:
1. Synthetic batch sync (100 records, 20% `D001`), idempotent batch replay, logical duplicate dose, poison non-`SYN-` reject, `+3 h` drifted tablet clock (`SKEW_ADJUSTED`), concurrent field-level child profile merge, rural SMS/USSD upload, and cold-chain breach (`11.4 °C`).
2. Annex C reconciliation (`scripts/reconcile.py`): waits for Kafka lag = `0` and confirms **`Lost = 0`**, **`Phantom = 0`**, **`Logical duplicates = 0`**.
3. CQRS Read API: confirms Valkey cache **HIT**, enforces fail-closed RBAC (`DISTRICT_OFFICER` gets `200` on `D001` and **`403 Forbidden`** on `D002`; `PUBLIC_VIEWER` is restricted to aggregate national/district summaries), inspects `rejected_records`, and confirms allowed and denied `audit_read_log` entries.
4. Confirms Mock SMS reminders & cold-chain alerts are written exclusively to `logs/mock_sms.log`.
5. Hard-kills `nidh-db-1` (`F1`), ingests live batches during failure, restarts `nidh-db-1`, and reconciles **`Lost = 0`**.

---

## 4. Documented Departures from Milestone 1 Design

| Dimension | Milestone 1 Production Design | Milestone 3 Local Prototype | Reason for Departure |
| :--- | :--- | :--- | :--- |
| **Failure Domains** | 3 physical AWS Availability Zones (`af-south-1`) + `eu-west-1` warm-standby DR | Single-host Docker containers on 1 MacBook Pro (`nidh-net` bridge) | Annex A single-machine standard environment (`$0` cloud cost); simulates node/network faults (`F1–F6`, `D1`), not host power loss. |
| **Broker Count** | Initial M1 prototype sketch noted 2 brokers (`RF=2, min_insync=2`) | **Upgraded to 3 Kafka KRaft brokers (`RF=3, min_insync=2`)** | A 2-node Raft quorum (`quorum=2`) halts writes when 1 broker is hard-stopped (`F2`); 3 lightweight brokers (`-Xmx256m` each) sustain live writes with `RPO = 0`. |
| **Internal TLS** | Full mTLS between all internal tiers + AWS KMS AES-256 at rest | Self-signed TLS 1.3 at client→Nginx edge; internal Docker bridge plaintext; macOS FileVault at rest | Simplifies single-host container init & `F4`/`F5` fault injection while honoring Annex B ("TLS where feasible; document production controls"). |
| **Analytical Archive** | Amazon S3 Parquet + Amazon Athena for >90-day sensors & multi-year analytics | Pre-aggregated SQL summary tables (`mv_*`, updated incrementally per micro-batch in `vacc_processor`) + Valkey 8 cache | Demonstrates `≤ 60 s` freshness & `E3` read/write isolation without paid AWS services. |
| **Database Version** | CockroachDB Cloud Standard (managed) | Self-hosted `cockroachdb/cockroach:v24.1.7` (Core BSL; optional Enterprise Trial overlay via `.env`) | Avoids CockroachDB `v24.3+` CSL 7-day offline telemetry throttling during offline/supervised exams. |

---

## 5. Key Endpoints & Mock Credentials

- **Minimal Live Dashboard & API (HTTPS):** `https://localhost:8443/` *(accept self-signed cert warning in browser)*
- **Grafana Monitoring:** `http://localhost:3000/` (`nidh_admin` / `mock-grafana-pass-2026`)
- **Prometheus:** `http://localhost:9090/`
- **CockroachDB Admin UI (Raft ranges & live nodes):** `http://localhost:8080/`
- **Mock Read API Users (`POST /v1/auth/token`):**
  - National Analyst: `analyst_national` / `mock-analyst-pass`
  - District Officer (`D001` only): `officer_d001` / `mock-officer-d001`
  - District Officer (`D002` only): `officer_d002` / `mock-officer-d002`
  - Public Viewer: `public_viewer` / `mock-public-pass`

---

## 6. 5-Minute Demonstration Recording Outline (5 Marks — Due Day 7 with Tag `m3-prototype`)

1. **0:00–0:45 — Cold Start & Architecture Overview:** Show `bash start.sh` (or `docker compose ps` showing 3 CockroachDB + 3 Kafka KRaft + 2 Ingest + 3 Processors + Valkey + Read API + Nginx + Prometheus + Grafana).
2. **0:45–2:00 — End-to-End Ingestion, Durability Barrier & Rejects:** Run `python3 scripts/generator.py --mode smoke --out-dir data/demo`, explain Barrier #1 (`202 Accepted` only after Kafka `acks=all, min_insync=2`), show `logs/mock_sms.log`, and show `SCHEMA_INVALID` / `LOGICAL_DUPLICATE_DOSE` in `rejected_records`.
3. **2:00–3:15 — Read Path, Caching, RBAC & Audit:** Open `https://localhost:8443/` — show Valkey HIT, switch from **National Analyst** to **District Officer (D001)** proving cross-district `403` isolation, and display `audit_read_log`.
4. **3:15–4:30 — Live Fault Tolerance & Reconciliation:** Run `docker kill nidh-db-1`, show CockroachDB UI (`:8080`) + Grafana (`:3000`) while sending a batch, restart `nidh-db-1`, and run `python3 scripts/reconcile.py --log-dir data/demo` proving **`Lost = 0, Phantom = 0, Logical duplicates = 0`**.
5. **4:30–5:00 — Closing & Freeze Tag:** Confirm `git tag m3-prototype` and synthetic-only Annex B compliance.
