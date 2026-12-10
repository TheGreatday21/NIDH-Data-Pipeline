# Milestone 1 — Acknowledgement Durability Point, Availability Math & Disaster Recovery Summary

---

## 1. Exact Acknowledgement Durability Point

The Ingestion API returns **`HTTP 202 Accepted` (Acknowledged)** to a clinic tablet **ONLY AFTER** the following durability barrier completes:

```text
[Tablet Batch POST]
   │  (1) Auth + batch envelope check (≤500, valid device_send_ts) + stamp ingested_at_server & clock skew (UTC)
   ▼
[Stateless Ingestion API]
   │  (2) Publish vaccination records keyed by child_id to Vaccination Stream Topic
   │      (Production: RF=3 across 3 AZs, min_insync_replicas=2, acks=all)
   │      (Prototype:  RF=3 across 3 stoppable broker containers, min_insync=2, acks=all)
   ▼
[Durable Partitioned Broker — Quorum / ISR Commit Barrier #1] ◄── ★ ACKNOWLEDGEMENT POINT ★
   │  (3) Return 202 Accepted {batch_id, acked_record_ids, server_utc} to Tablet
   ▼
[Async Stream Processor] ──► Validate SYN-*/Schema, Clock Bounds, Dedup & Merge ──► [Operational DB Quorum Commit Barrier #2]
                                 └─► Bad single rows -> Reject Store (DLQ)           (3 nodes, majority consensus commit)
                                                                                     └─► Commit broker consumer offset ONLY AFTER DB commit
```

### Why This Exact Point Satisfies All Constraints
1. **RPO = 0 on Single Node or Zone Failure:** Once `202 Accepted` is returned, the batch exists synchronously on **at least two independent replicas in two separate failure domains** (two AZs in production; two separate broker containers in the prototype). If the API instance crashes, the broker leader crashes, a processor crashes, or an operational DB node crashes, the acknowledged records survive and are delivered downstream via **at-least-once delivery + idempotent DB upserts** (`record_id` and `(child_id, vaccine_code, dose_no)`).
2. **Latency (`p95 ≤ 500 ms`):** Decoupling ingestion ACK from operational DB indexing, conflict merging, and analytical view updates keeps ingestion fast and stable even during the `815 rec/s` campaign plateau or a DB failover.
3. **Two-Barrier End-to-End Safety (Honest Semantics):** The pipeline is **at-least-once with idempotent deduplication**, NOT mythical end-to-end "exactly-once". Broker consumer offsets are committed **only after** Barrier #2 (majority commit in the 3-node operational DB), so a processor crash mid-batch replays safely without loss or duplicate doses.
4. **Separate Sensor Semantics:** Cold-chain sensors use an isolated topic/endpoint (`sensor-readings`). Under extreme overload, sensors may be throttled or downsampled (`429 Too Many Requests` / edge aggregation) **before** vaccination ingestion is ever degraded.

### Prototype vs. Production Durability Distinction

| Dimension | Production Design | Scaled Local Prototype (M1 Pro, Docker) |
| :--- | :--- | :--- |
| **Failure domains** | 3 independent Availability Zones (separate power, network, cooling) | Separate containers on 1 laptop (simulates node/network faults, NOT host power loss) |
| **Broker durability** | `RF=3`, `min_insync_replicas=2`, `acks=all`, multi-AZ EBS/NVMe + WAL flush | `RF=3` (3 independently stoppable brokers), `min_insync=2`, `acks=all`, persistent volumes (3 nodes ensure `F2` single-broker kill keeps `2-of-3` write quorum live) |
| **Operational DB durability** | 3-node consensus/synchronous quorum across 3 AZs (`2-of-3` write majority) | 3-node replicated cluster in Docker (`2-of-3` write majority); survives stopping/partitioning 1 node |
| **What D1 proves** | Real multi-AZ survival of acknowledged records under single-node/zone crash | Reproducible survival of acknowledged records under single-container kill/restart (20/20 runs) |

---

## 2. CAP / PACELC Trade-Off Summary

- **Ingestion Tier (Broker + Operational DB):** **CP / PC-EC** for vaccination writes. Under a rack/zone network partition (**P**), only the majority partition (`≥ 2 of 3` nodes / ISR quorum) accepts writes; the isolated minority side **refuses writes** rather than allowing split-brain (directly preventing Pilot Failure #2). In normal operation (**E**), the system pays modest cross-AZ synchronous replication latency (~2–10 ms **[Assumed]**) to guarantee strong durability and consistency (**C**).
- **Public Dashboard & Read Views:** **AP / PA-EL** within a bounded staleness window (`≤ 60 s`). Cached summaries remain readable even if background view refresh pauses briefly during a partition, prioritizing low latency (`p95 ≤ 2 s`) and high availability (`99.9%`).

---

## 3. Availability Justification (Mathematical Model)

- **Targets [Assumed (Brief)]:**
  - **Ingestion:** `99.95%` → max **`262.8 minutes/year`** (`21.9 min/month`) total downtime **[Calculated]**.
  - **Dashboard / Read API:** `99.9%` → max **`525.6 minutes/year`** (`43.8 min/month`) total downtime **[Calculated]**.

- **Assumed Component Baselines [Assumed]:**
  - Single stateless/data node availability: $A_{\text{node}} = 0.995$ (43.8 h/yr downtime).
  - Redundant managed Load Balancer + DNS: $A_{\text{LB}} = 0.9999$ (52.6 min/yr downtime).

- **Tier Availability (Independent Failure Model [Calculated]):**
  - Stateless API Tier (2+ active instances across AZs; needs 1):
    $$A_{\text{API}} = 1 - (1 - 0.995)^2 = 0.999975 \quad (99.9975\%)$$
  - 3-Node Replicated Broker or Operational DB (needs $\ge 2$ of 3 nodes for quorum):
    $$A_{\text{quorum-3}} = 1 - \left[\binom{3}{2}(0.005)^2(0.995) + (0.005)^3\right] = 1 - 0.00007475 = 0.999925 \quad (99.9925\%)$$

- **End-to-End Critical Path Availability [Calculated]:**
  - **Ingestion Path** (LB × Ingestion API × Replicated Broker — *Operational DB is decoupled!*):
    $$A_{\text{ingest}} = 0.9999 \times 0.999975 \times 0.999925 = 0.99980 = \mathbf{99.98\%} \quad (\approx 105\text{ min/yr} < 262.8\text{ min/yr target})$$
  - **Dashboard / Read Path** (LB × Read API × Replicated Read Store/Cache fallback):
    $$A_{\text{read}} = 0.9999 \times 0.999975 \times 0.999925 = 0.99980 = \mathbf{99.98\%} \quad (\approx 105\text{ min/yr} < 525.6\text{ min/yr target})$$

- **Honest Limitations:** The model assumes independent failures and zero planned maintenance downtime (achieved via rolling/blue-green deployments). Real-world **common-mode failures** (bad deployments, TLS expiry, DNS bugs, operator errors) consume the `~158 min/yr` safety margin on ingestion. Short prototype runs (10 minutes) **cannot prove annual availability**; they only measure observed error rate and recovery time under specific injected faults.

---

## 4. Disaster Recovery (DR) & Backup/Restore Summary

| Failure Scope | Target RPO | Target RTO | Strategy & Mechanism | Prototype Tested? |
| :--- | :--- | :--- | :--- | :--- |
| **Single Node / Single AZ Failure** | **`0`** *(acknowledged records)* **[Assumed (Brief)]** | **`≤ 30 min`** **[Assumed (Brief)]** *(expected automated failover `< 60 s` **[Assumed]**)* | Multi-AZ active-active stateless tiers; 3-AZ quorum/ISR replication (`RF=3, min_insync=2`) for broker & operational DB; automated leader election and health-check routing; offline tablets buffer with exponential backoff + jitter if edge drops momentarily. | **Yes (single-node kill & partition in M4: E4, D1)** |
| **Full Region / Site Outage** | **`≤ 5 min`** **[Assumed (Brief)]** | **`≤ 4 hours`** **[Assumed (Brief)]** *(target `1–2 hours` **[Assumed]**)* | **Warm-standby / pilot-light DR region:** continuous async DB WAL shipping (`≤ 60 s` RPO window **[Assumed]**) + async broker checkpointing to encrypted cross-region object storage; IaC-provisioned standby compute promoted via low-TTL (`60 s`) DNS failover. | **No (design target only, per brief)** |
| **Logical Corruption / Accidental Delete** | **`≤ 5 min`** **[Assumed]** *(PITR)* | **`≤ 2 hours`** **[Assumed]** | Daily encrypted full DB snapshots + continuous WAL archiving to versioned, immutable (WORM / Object Lock) storage; 30-day hot retention + quarterly automated restore drills. | **Documented (backup/restore verification procedure)** |
