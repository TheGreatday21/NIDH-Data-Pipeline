# Milestone 4 — Execution, Measurement, Scaling Model & Optimization (20 Marks)

This folder contains the reproducible experiment harnesses, fault-injection scripts, summary measurement logs (`results/`, with raw per-event `*.jsonl` dumps git-ignored), charts (`charts/`), the Experiment Log, Scaling Model + Optimization study, and the 20-minute Supervised Session Runbook.

> **Honest Evidence Rule:** Every number reported in Milestone 4 is explicitly labeled **[Measured]**, **[Calculated]**, or **[Assumed]**. No benchmark results or fault outcomes are invented; all figures are populated directly from real logs generated on the host machine below.

---

## 1. Recorded Hardware, Software & Scale Divisor Justification

### Actual Test Environment (**[Measured]**)
- **Host Machine:** MacBook Pro (2021), Apple M1 Pro (`aarch64` / ARM64), 16 GB unified RAM, 512 GB SSD, macOS.
- **Docker Runtime:** `Arch=aarch64`, `CPUs=8`, `MemTotal=8,319,770,624 bytes` (`7.75 GiB` **[Measured]**), Disk Available `192 GiB` (`56%` of `460 GiB` **[Measured]**, exceeding Annex A's `40 GiB` floor).
- **Idle 15-Container Footprint:** `3,472.5 MiB` (`3.39 GiB` = `43.8%` of Docker RAM **[Measured]** during M3 Gate).
- **Pipeline Software Versions:** `cockroachdb/cockroach:v24.1.7` (3 nodes, Raft `RF=3`, `SERIALIZABLE`), `apache/kafka:3.9.1` (3 KRaft nodes, `RF=3`, `min.insync.replicas=2`, `acks=all`), `valkey/valkey:8-alpine`, `nginx:1.27-alpine`, `python:3.12-slim` (FastAPI `0.115.6`, `confluent-kafka 2.6.1`, `psycopg 3.2.3`), `prom/prometheus:v2.54.1`, `grafana/grafana:11.2.2`.

### Scale Divisor Justification: **`k = 10`** (Annex A Default)
From `k ∈ {20, 10, 5, 2, 1}`, **`k = 10`** is selected and justified from our measured host constraints:
- All 15 containers + the Python load generator run on **one single machine** with `7.75 GiB` Docker RAM and `8` vCPUs.
- At `k = 10`, the idle pipeline consumes `3.39 GiB` (`43.8%`), leaving `4.36 GiB` headroom for `E2` `3×` step-stress (`244.5 rec/s`), `E3` `200` concurrent virtual read users, and Raft/Kafka log compaction without hitting the Linux OOM killer.
- Choosing `k = 5` (`489 rec/s` at `3×` stress) on single-host shared storage risks host-CPU saturation of the load generator itself, distorting latency measurements; choosing `k = 20` under-exercises the 3-node CockroachDB and 3-broker Kafka clusters.
- **Scope Caveat:** Single-machine results measure relative per-node behavior, failover mechanics, and data integrity; they do **not** represent production multi-AZ throughput or prove annual 99.95% availability.

| Annex A Experiment | National Figure | Scaled Test Target (`k = 10`) **[Calculated]** | Script |
| :--- | :--- | :--- | :--- |
| **E1 Baseline (×3 runs)** | `611/s` vacc, `53/s` sensors | `61.1/s` vacc, `5.3/s` sensors for `10 min` (`~36,660` rec/run) × 3 | `bash scripts/run_e1.sh` |
| **E2 Campaign Burst + Step** | `1.1M` in `5/15/10m`, `815/s` peak | `110,000` rec (`81.5/s` plateau) + `5m` @ `2× (163/s)` + `5m` @ `3× (244.5/s)` | `bash scripts/run_e2.sh` |
| **E3 Concurrent Users** | `20,000` public + `500` analysts | `200` VUs (`70%` hot summaries / `30%` facility) for `10 min` during E1 | `bash scripts/run_e3.sh` |
| **E4 Fault Injection (3+ faults)** | Single-node / partition resilience | **`F1`** (DB kill), **`F5`** (DB 2-min partition), **`F2`** (Broker kill): `5m` steady + `2m` fault + `5m` recovery each | `bash scripts/run_e4_faults.sh` |
| **E5 Planned Downtime** | Zero-downtime rolling upgrade | `10 min` E1 load while sequentially restarting `nidh-ingest-1` then `nidh-ingest-2` | `bash scripts/run_e5_rolling.sh` |
| **E6 Duplicates & Conflicts** | Idempotency & field-level merge | `3%` batch resends + `1× 500-rec` batch replayed `3×` + `100` children concurrent edits | `bash scripts/run_e6_and_d1.sh` |
| **D1 Durability (Annex C)** | Zero acknowledged loss | `20×` iterations: `202 ACK` → immediate `docker kill nidh-broker-1` → restart → reconcile | `bash scripts/run_e6_and_d1.sh` |

---

## 2. Execution Order

Make sure the Milestone 3 prototype is running (`cd ../milestone-3-prototype && bash start.sh`), then run from inside `milestone-4-experiments/`:

```bash
# Quick start (~4 min): E6 Duplicates/Conflicts + D1 20x Durability Test
bash scripts/run_e6_and_d1.sh

# Individual full Annex A experiments (each resets DB cleanly and runs Annex C reconciliation):
bash scripts/run_e1.sh           # ~32 min (3 x 10 min)
bash scripts/run_e3.sh           # ~11 min (10 min concurrent reads + writes)
bash scripts/run_e5_rolling.sh   # ~11 min (10 min rolling restart)
bash scripts/run_e4_faults.sh    # ~38 min (F1, F5, F2 — 12 min each)
bash scripts/run_e2.sh           # ~42 min (30 min burst + 10 min 2x/3x step-stress)

# Or run the entire remaining suite unattended:
bash scripts/run_all_annex_a.sh

# Generate SVG charts, measured summary tables & scaling math from real logs:
python3 scripts/analyze_results.py
```

*Pass `FAST_DRY_RUN=1` to any script for a ~3-minute harness check; output goes to `results/dry_run/` and is excluded from final Annex A evidence.*
