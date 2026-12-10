# Milestone 1 — Supporting Architectural Justification (≤ 4 Pages)

> **Student:** Kawooma Elijah Kaizzi (`M24B38/023`)  
> **Scope & Page-Limit Compliance:** Strictly vendor-neutral distributed-systems justification for the National Immunisation Data Hub (NIDH); specific tools are selected in Milestone 2. Every figure is labeled **[Assumed (Brief)]**, **[Assumed]**, or **[Calculated]** (**[Measured]** values begin in Milestone 4). Written justification prose is **~1,250 words (~3.5 pages in Trebuchet MS 12 pt, 1.5 spacing)**—strictly **≤ 4 pages** excluding Figures 1–4, the five-failure table, and calculation appendices.  
> **Companion Deliverables:** [01-capacity-estimate.md](01-capacity-estimate.md) | [02-data-model.md](02-data-model.md) | [03-ack-and-dr-summary.md](03-ack-and-dr-summary.md) | [04-diagrams-guide.md](04-diagrams-guide.md) | [05-failure-scenarios.md](05-failure-scenarios.md) | [NIDH-Milestone-1-Design-Pack.docx](NIDH-Milestone-1-Design-Pack.docx)

---

## 1. End-to-End Architecture & Stream Isolation

The NIDH ingests two workloads with opposing reliability and traffic profiles:

1. **Vaccination records (mission-critical, bursty, offline-first):** `500,000/day` (`~6/s`) normally, surging `6×` during four 2-week campaigns up to an evening sync plateau of **`815 rec/s`** (`1.1M` records in 30 minutes across 2,240 tablets in batches ≤ 500 records / 500 KB, plus SMS/USSD trickle) **[Assumed (Brief) / Calculated]**. Every acknowledged dose has clinical and legal weight (**RPO = 0**).
2. **Cold-chain fridge sensors (steady high rate, lower per-tick value):** `3,200` units emitting `120 B` every minute (`53.3/s`, `4.61M/day`, `553 MB/day`) **[Assumed (Brief) / Calculated]**. Normal sensor frequency is **9× higher** than normal vaccination traffic, yet losing one temperature tick is far less severe than losing a child's dose record.

Sharing one queue caused **Pilot Failure #3**. Our design enforces **end-to-end physical and logical bulkheading** (Figure 1): separate edge rate-limiter pools (Pool A protecting vaccinations up to `1,164 rec/s` **[Calculated]** vs. Pool B shedding sensors with `HTTP 429` first), separate stateless ingestion worker pools, separate broker topics (`vaccination-events` vs. `sensor-readings`), separate processors, and separate storage tiers (operational consensus DB vs. 90-day hot sensor store with compressed cold archiving).

![Figure 1 — NIDH End-to-End Data-Flow Diagram (Vendor-Neutral)](diagrams/01-end-to-end-data-flow.png)  
*Figure 1: End-to-end vendor-neutral data flow showing Vaccination, Sensor, and CQRS Read swimlanes, Barrier #1 (`HTTP 202` ACK), Barrier #2 (DB quorum commit), and DLQ isolation. Editable source: [01-end-to-end-data-flow.drawio](diagrams/01-end-to-end-data-flow.drawio).*

---

## 2. Replication, Failure Domains & Safe Coordination

To eliminate **Pilot Failure #1** (single DB disk-full crash, no failover, maintenance outages), every production tier spans **three independent Availability Zones (AZ-A, AZ-B, AZ-C)** with separate power, cooling, and network paths (Figure 2):

- **Edge & Stateless Tiers:** Geo-DNS (`60 s` TTL) and a multi-AZ TLS 1.3 load balancer route across stateless API and processor instances in all three AZs. Upgrades use **rolling restarts** (connection draining + graceful leader step-down) or **blue/green** cutovers, eliminating planned downtime (verified in Annex A `E5`).
- **Broker & Operational DB Tiers:** 3 broker nodes (`RF = 3`, `min_insync_replicas = 2`, `acks = all`) and 3 consensus DB nodes requiring a **strict `2-of-3` majority** per commit, provisioned with ≥30% disk headroom and 70%/85% disk alarms.

We deliberately avoid leaderless quorum shorthand (`R + W > N`) because both the broker and operational DB use **leader-based consensus / In-Sync Replica (ISR) replication** (Raft/Paxos or ISR logs). Each shard permits at most one leader per monotonic term, guarded by bounded **leader leases**. If a partition splits `AZ-A` (1 node) from `AZ-B + AZ-C` (2 nodes) (**Pilot Failure #2 / `F5`**), the majority elects a Term $T+1$ leader in `~5–10 s` **[Assumed]** and continues committing, while `AZ-A`'s lease expires and it **fences writes (`HTTP 503`)**, preventing split-brain. A `5–10 s` heartbeat timeout **[Assumed]** balances rapid recovery (`< 60 s` ≪ `30 min` RTO) against false elections under transient jitter (`F4`).

![Figure 2 — NIDH Deployment Diagram: Zones, Replication & Prototype Boundary](diagrams/02-deployment-zones-replication.png)  
*Figure 2: Production 3-AZ regional deployment, secondary WORM backups and warm-standby DR site, and the scaled local prototype (`k = 10`) with its honest single-host boundary. Editable source: [02-deployment-zones-replication.drawio](diagrams/02-deployment-zones-replication.drawio).*

---

## 3. Durability Barriers, Delivery Semantics & CAP/PACELC

Acknowledging in API RAM loses records on crashes; waiting for synchronous DB and analytical indexing violates `p95 ≤ 500 ms` and couples ingestion to DB failovers. We therefore establish **two explicit durability barriers**:

1. **Barrier #1 — Client ACK Point (Broker ISR Commit):** After validating auth and the batch envelope (`≤ 500` events, valid `device_send_ts`) and stamping `ingested_at_server` (NTP UTC) plus clock skew, the Ingestion API publishes to `vaccination-events` with `acks = all` and returns **`HTTP 202 Accepted`** **only after** `≥ 2` in-sync replicas in separate failure domains confirm durable append. This meets **`p95 ≤ 500 ms`** and **`RPO = 0`** while isolating tablets from DB restarts.
2. **Barrier #2 — Sink Handoff (DB Majority Commit):** The Vaccination Processor validates each individual event (`SYN-*` prefix, valid vaccine/dose, clock bounds—quarantining malformed rows individually to `rejected_records` so 1 bad event never fails 499 valid children in a batch), deduplicates, merges child edits, commits to the operational DB (`2-of-3` majority), and advances its broker offset **only after** DB commit confirms.

Our end-to-end guarantee is honestly **at-least-once delivery with idempotent processing**, never mythical "exactly-once". Replays from tablet timeouts or processor crashes (`F3`) produce **`Lost = 0`, `Phantom = 0`, and `Logical duplicates = 0`** (Annex C). Under **CAP/PACELC**, vaccination writes are **`CP` / `PC-EC`** (majority durability and zero split-brain beat minority availability; normal writes pay ~2–10 ms **[Assumed]** cross-AZ sync), whereas public dashboards are **`AP` / `PA-EL`** within the `≤ 60 s` freshness window via `15–30 s` TTL caching.

---

## 4. Partitioning, Hot-Key Mitigation & Read/Write Isolation

Annex A assigns **`20%` of vaccination writes to one hot district (`D001`)**—a **`37×` skew ratio** over the remaining 149 districts **[Calculated]**. Partitioning operational tables or topics by `district_id` triggers **Pilot Failure #4** by overloading one shard.

Sharding `children`, `vaccination_events`, and the `vaccination-events` stream by **`hash(child_id)`** solves both scale and correctness: (1) `D001` traffic distributes uniformly across all nodes; and (2) all records for one child co-locate on **a single shard**, enforcing `UNIQUE (child_id, vaccine_code, dose_no)` and profile merges via **local single-shard ACID transactions** without distributed 2PC. Cross-child `record_id` uniqueness is enforced by a global unique index verified in Milestone 2.

To defeat **Pilot Failure #5** (`20,000` public users ≈ `1,334 req/s` + `500` analysts ≈ `25 queries/s` **[Calculated]**), a hard **CQRS isolation wall** (Figure 4, Part B) forbids public or analyst queries on operational write shards. Asynchronous view builders refresh compact tables (`mv_national_summary`, `mv_district_daily_coverage`, `mv_facility_activity`) within `≤ 60 s`. A `15–30 s` TTL cache with **single-flight coalescing** absorbs `≥ 95%` of hot reads (`≤ 67 miss req/s` **[Calculated]**) without cache stampedes. The Read API enforces server-side RBAC (`DISTRICT_OFFICER` scoped to `district_id = token_claim` vs. `NATIONAL_ANALYST`), cursor pagination (`limit ≤ 100`), statement timeouts, and append-only `audit_read_log` tracking.

---

## 5. Idempotency, Conflict Resolution & Clock Drift

Aligned to Annex B's synthetic schema (`SYN-` + 10 digits, `F0001–F3200`, `D001–D150`, vaccines `{BCG, OPV, PENTA, PCV, ROTA, IPV, MCV}`, doses `1–3`):

1. **Idempotent Retries (`record_id` UUID v4):** Replaying a committed `record_id` with an identical `payload_hash` is a no-op; a differing payload routes to `rejected_records` (`CONFLICT_DIFF_PAYLOAD`).
2. **Logical Dose Deduplication (`(child_id, vaccine_code, dose_no)`):** Doses are immutable (**first-commit-wins**); duplicates with new `record_id`s are blocked by the unique constraint and logged to `rejected_records` (`LOGICAL_DUPLICATE_DOSE`).
3. **Concurrent Child Profile Edits (`E6`, ≥100 children):** A **field-level merge** retains disjoint edits from different clinics, resolves same-field collisions deterministically by later `ingested_at_server` (tie-broken by `record_id`), and logs superseded values to `rejected_records` (`PROFILE_CONFLICT_SUPERSEDED`).
4. **Drifted Tablet Clocks (Figure 3, bottom):** Ordering never trusts `device_ts`. Each batch sends `device_send_ts` at upload so the API computes $\Delta_{\text{skew}} = \text{device\_send\_ts} - \text{ingested\_at\_server}$ against NTP UTC, cleanly separating **multi-day offline delay** from **watch drift**: skew `≤ ±300 s` **[Assumed]** is `VALID`; larger skew shifts `administered_at = min(device_ts - Δ_skew, ingested_at_server)`, retains raw `device_ts`, and returns `server_utc`; outliers (>24 h future post-adjust or pre-2000) route to `rejected_records` (`CLOCK_OUT_OF_BOUNDS`).

![Figure 3 — Annotated Failure Drawing #1: Network Partition (F5) & Drifted Clocks](diagrams/03-failure-partition-split-brain.png)  
*Figure 3: Pilot Failure #2 walkthrough—majority election and minority fencing (`HTTP 503`) under `F5`, plus companion clock-skew correction without rejecting offline clinics. Editable source: [03-failure-partition-split-brain.drawio](diagrams/03-failure-partition-split-brain.drawio).*

---

## 6. Overload Control, Availability, DR & Prototype Boundary

- **Overload & Poison Defenses (Figure 4, Part A):** Tablets use **capped exponential backoff with full jitter**; malformed records route to `rejected_records` (DLQ) without stalling partitions; stateless tiers scale on CPU and consumer lag; overload surfaces transparently via `HTTP 429 Retry-After` and lag metrics under `E2` `2×/3×` stress.
- **Availability & DR:** Series-parallel math ([03-ack-and-dr-summary.md](03-ack-and-dr-summary.md)) gives **`99.98%`** (~105 min/yr **[Calculated]**) for ingestion (target `99.95%`) and reads (target `99.9%`). Single-AZ failure meets **RPO = 0, RTO ≤ 30 min**; full-region DR (**design target only: RPO ≤ 5 min, RTO ≤ 4 h**) uses async cross-region WAL shipping to a warm-standby site plus daily WORM snapshots. Independent-failure math omits common-mode bugs, and short prototype tests cannot prove annual uptime.
- **Production vs. Local Prototype (`k = 10`, M1 Pro 16 GB):** The container prototype preserves every invariant—**3 stoppable brokers (`RF=3, min_insync=2`)** so `F2` keeps quorum, **3 consensus DB nodes** sharded by `hash(child_id)`, isolated streams, DLQ, cache + RBAC/audit Read API, file-only Mock SMS, self-signed TLS, and Annex A/B/C tooling—while explicitly noting single-host containers test node/network faults (`F1–F6`, `D1`), not physical AZ power loss. Milestone 2 selects concrete tools within the `≤ $8,000/month` ceiling, ARM64 fit, and Uganda DPPA (2019) compliance.

![Figure 4 — Annotated Failure Drawing #2: Overload Bulkheads (E2) & CQRS Read Isolation (E3)](diagrams/04-failure-overload-and-read-isolation.png)  
*Figure 4: Pilot Failures #3 & #5 walkthrough—dual-pool sensor shedding and poison DLQ isolation (Part A), paired with the CQRS isolation wall, `hash(child_id)` sharding, and hot-key caching (Part B). Editable source: [04-failure-overload-and-read-isolation.drawio](diagrams/04-failure-overload-and-read-isolation.drawio).*
