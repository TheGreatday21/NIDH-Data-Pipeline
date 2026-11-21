# Milestone 1 — Supporting Architectural Justification (Max 4 Pages)

> **Scope:** Vendor-neutral distributed-systems justification for the National Immunisation Data Hub (NIDH) architecture. Specific software tools are deferred to Milestone 2. All numbers are labeled **[Assumed (Brief)]**, **[Assumed]**, or **[Calculated]**; **[Measured]** results begin in Milestone 4. Companion deliverables: [01-capacity-estimate.md](01-capacity-estimate.md), [02-data-model.md](02-data-model.md), [03-ack-and-dr-summary.md](03-ack-and-dr-summary.md), [04-diagrams-guide.md](04-diagrams-guide.md), and [05-failure-scenarios.md](05-failure-scenarios.md).

---

## 1. End-to-End Architecture & Stream Isolation

The NIDH ingests two workloads with opposite operational profiles:

1. **Vaccination records (high criticality, bursty, offline-first):** `500,000/day` (`~6/s`) normally, surging `6×` during four two-week national campaigns up to an evening sync plateau of **`815 records/s`** (`1.1M` records in 30 minutes across 2,240 tablets in batches of up to 500 records / 500 KB, plus occasional SMS/USSD reports) **[Assumed (Brief) / Calculated]**. Every acknowledged dose carries clinical and legal significance (**RPO = 0**).
2. **Cold-chain fridge sensors (high steady rate, lower per-message value):** `3,200` sensors emitting `120 B` readings every minute (`53.3/s`, `4.61M/day`, `553 MB/day`) **[Assumed (Brief) / Calculated]**. Normal sensor message frequency is **9× higher** than normal vaccination traffic, yet missing a single 1-minute temperature tick is far less critical than losing a child's immunisation record.

Putting both streams in one queue caused **Pilot Failure #3**. Our architecture therefore enforces **end-to-end physical and logical isolation** (bulkheading): separate edge rate-limiter token buckets, separate stateless ingestion endpoints/worker pools, separate message broker topics (`vaccination-events` vs. `sensor-readings`), separate stream processors, and separate storage tiers (operational distributed database vs. 90-day time-series sensor store with cold object archiving). Under severe overload, sensors are rate-limited (`429 Retry-After`) or downsampled before vaccination capacity is ever impacted.

---

## 2. Replication, Failure Domains & Safe Coordination

### Failure Domains & SPOF Elimination
To eliminate **Pilot Failure #1** (single DB disk-full crash, no failover, and downtime during maintenance), every tier in the production design spans **three independent Availability Zones (AZ-A, AZ-B, AZ-C)** with separate power, cooling, and network paths:
- **Edge & Stateless Tiers:** Redundant multi-AZ TLS load balancers route across ≥2–3 active Ingestion API, Read API, and Stream Processor instances. No stateful session is held in API memory.
- **Message Broker Tier:** 3 broker nodes (1 per AZ), `RF = 3`, `min_insync_replicas = 2`, producer `acks = all`.
- **Operational Database Tier:** 3 consensus-replicated nodes (1 per AZ) requiring a **strict majority (`2 of 3`)** to commit writes.

There is **no single point of failure** in either the write or read path. Planned upgrades use **rolling restarts** (draining connections and stepping down partition/DB leadership gracefully one node at a time) or **blue/green** stateless deployments, eliminating planned downtime (verified by Annex A `E5`).

### Safe Coordination & Consensus (Avoiding Quorum Shorthand Misuse)
We intentionally **do not** invoke Dynamo-style leaderless quorum shorthand (`R + W > N`) because our operational database and partitioned broker rely on **leader-based consensus / In-Sync Replica (ISR) replication** (such as Raft/Paxos or ISR commit logs), not sloppy leaderless quorums:
- **How split-brain is prevented (Pilot Failure #2 / Annex A `F5`):** Each replicated partition/shard has a single leader per monotonic election term, protected by bounded **leader leases** and heartbeats. Every write must be appended to a strict majority (`2 of 3` DB nodes or `≥ 2` ISR broker replicas) before committing. If a rack or AZ link splits `AZ-A` (1 node) from `AZ-B + AZ-C` (2 nodes), the majority elects a new leader in Term $T+1$ within seconds, while the isolated minority node's lease expires and it **fences/rejects all writes** (`503`). Neither side can ever commit conflicting work simultaneously.
- **Failure detection trade-off:** Aggressive heartbeat timeouts (e.g., 200 ms) risk false failovers under transient GC pauses or `F4` network jitter; overly loose timeouts (e.g., 60 s) prolong outages. A `5–10 s` election/heartbeat timeout **[Assumed]** balances rapid recovery (`< 60 s`, well inside the `30 min` RTO target) against stability during transient delays.

---

## 3. Exact Durability Barriers, Delivery Semantics & CAP/PACELC

### Two-Barrier Durability Handoff
A common mistake in distributed pipelines is either acknowledging too early (in API RAM → loses data on crash) or acknowledging too late (waiting for synchronous DB + analytical index updates → blows the `500 ms` latency SLA and couples ingestion availability to DB health).

Our design places two explicit durability barriers:
1. **Barrier #1 — Client Acknowledgement Point (Broker ISR Commit):** The Ingestion API validates authentication, schema, and the `SYN-` prefix, stamps `ingested_at_server`, publishes records to the `vaccination-events` topic with `acks = all`, and returns **`HTTP 202 Accepted`** **only after** `≥ 2` in-sync broker replicas in distinct failure domains confirm durable append. This satisfies both **`p95 ≤ 500 ms`** and **`RPO = 0`** under any single node/zone failure while decoupling ingestion availability from downstream DB failovers.
2. **Barrier #2 — Sink Durability Handoff (DB Majority Commit):** The stateless Vaccination Processor validates, deduplicates, merges child profile updates, writes to the operational DB (`2-of-3` majority commit), and commits its broker consumer offset **only after** the DB confirms commit.

### Honest Delivery Semantics
We explicitly describe the pipeline as **at-least-once delivery with idempotent processing**, NOT end-to-end "exactly-once". If a tablet times out after Barrier #1, or a processor is killed (`F3`) between DB commit and broker offset commit, the batch or message **will** be replayed. Because downstream writes are strictly idempotent (Section 5), replays produce zero duplicates and zero lost acknowledgements (`Lost = 0`, `Phantom = 0`, `Logical duplicates = 0` under Annex C).

### CAP & PACELC Trade-Offs
- **Vaccination Write Path (`CP` / `PC-EC`):** During a partition (**P**), consistency and durability (**C**) win over minority availability (isolated minority refuses writes to prevent split-brain). In normal operation (**E**), the system pays a few milliseconds of cross-AZ replication latency to maintain strong durability and linearizable/serializable single-child invariants (**C**).
- **Public Dashboard & Read Path (`AP` / `PA-EL` within bounded staleness):** Pre-aggregated summaries tolerate up to `60 s` eventual visibility lag, favoring low latency (`p95 ≤ 2 s`) and high availability (`99.9%`) via multi-tier caching (`15–30 s` TTL) even if background refresh pauses briefly.

---

## 4. Partitioning, Hot-Key Mitigation & Read/Write Isolation

### Operational Write Partition Key (`hash(child_id)`)
Annex A explicitly models **20% of all vaccination records targeting one dominant district** (`D001`), representing a **`37×` skew ratio** over the remaining 149 districts **[Calculated]**. Partitioning operational tables or stream topics by `district_id` recreates **Pilot Failure #4** by overloading a single shard.

Sharding both `children` and `vaccination_events` (and keying the `vaccination-events` broker topic) by **`hash(child_id)`** solves two hard problems simultaneously:
1. **Uniform load distribution:** Writes from `D001` scatter uniformly across all operational DB nodes and broker partitions.
2. **Single-shard ACID transaction scope:** Because all doses and profile rows for a given `child_id` reside on the **same shard** (and pass through the same ordered broker partition), enforcing `UNIQUE (child_id, vaccine_code, dose_no)` and merging concurrent edits require only a **local single-shard ACID transaction**—avoiding expensive distributed two-phase commit (2PC). To guard against buggy clients reusing a `record_id` across *different* children, Milestone 2 will verify global unique index support on `record_id` (or an auxiliary `record_id` idempotency table).

### Read Surge & Hot-Key Isolation (Pilot Failure #5)
During ongoing campaign writes, up to `20,000` public users (`~1,334 API req/s` **[Calculated]**) and `500` analysts (`~25 queries/s` **[Calculated]**) target hot national and major-district summary keys. Our CQRS read architecture prevents read/write interference completely:
- **Zero analytical queries on operational write shards.** An asynchronous view builder updates compact pre-aggregated tables (`mv_national_summary`, `mv_district_daily_coverage`, `mv_facility_activity`) within the `≤ 60 s` visibility target.
- **Hot-key caching with single-flight coalescing:** A `15–30 s` TTL cache absorbs `≥ 95%` of summary requests (`≤ 67 miss req/s`, or `~10 coalesced refreshes/s` **[Calculated]**). Single-flight locking guarantees that when a hot key expires, only one request refreshes the view while concurrent callers share the result—preventing cache stampedes.
- **Role-based access, pagination & audit:** The Read API enforces at least two roles (`DISTRICT_OFFICER` restricted via server-side predicate `district_id = token_claim` vs. `NATIONAL_ANALYST` viewing aggregates), bounds query cost via cursor pagination (`limit ≤ 100`) and statement timeouts, and records every read to an append-only `audit_read_log` (Annex B).

---

## 5. Idempotency, Deduplication, Conflict Resolution & Clocks

Aligned to Annex B's synthetic schema (`SYN-` + 10 digits, `F0001–F3200`, `D001–D150`, vaccines `{BCG, OPV, PENTA, PCV, ROTA, IPV, MCV}`, doses `1–3`):

1. **Idempotency (`record_id` UUID v4):** Replaying an already-committed `record_id` with an identical canonical `payload_hash` succeeds as a safe no-op (`vaccination_events` retains 1 row). Reusing a `record_id` with *different* clinical data routes to `rejected_records` (`CONFLICT_DIFF_PAYLOAD`).
2. **Logical Dose Deduplication (`(child_id, vaccine_code, dose_no)`):** Doses are immutable append-only facts. If a nurse re-enters a previously given dose on a second tablet with a new `record_id`, the database unique constraint blocks insertion (**first-commit-wins**) and logs the incoming event to `rejected_records` (`LOGICAL_DUPLICATE_DOSE`) with a pointer to the original `record_id`.
3. **Concurrent Child Profile Edits (No Silent Overwrites):** When two clinics edit the same child while offline (tested on ≥100 children in Annex A `E6`), blind row-level LWW silently discards one clinic's changes. Instead, the processor performs a **field-level merge** tracked per mutable attribute: disjoint edits (e.g., caregiver contact vs. home facility) both persist; same-field collisions resolve deterministically by later **`ingested_at_server`** (tie-broken lexicographically by `record_id`), while writing the superseded value to `rejected_records` (`PROFILE_CONFLICT_SUPERSEDED`) so zero clinical updates vanish silently.
4. **Clock Drift Handling (Pilot Failure #2):** Tablet clocks (`device_ts`) are never trusted for system ordering or conflict tie-breaks. However, rejecting old `device_ts` values outright would break offline-first clinics syncing after 5 days without internet. By requiring each batch header to include `device_send_ts` (tablet clock at upload time) and computing $\Delta_{\text{skew}} = \text{device\_send\_ts} - \text{ingested\_at\_server}$ against NTP-disciplined UTC, the API cleanly separates **legitimate offline delay** from **true clock drift**: skew `≤ ±300 s` **[Assumed]** is accepted as `VALID`; larger skew triggers deterministic correction (`administered_at = min(device_ts - Δ_skew, ingested_at_server)`), preserves raw `device_ts` for audit, and returns `server_utc` to warn the tablet; impossible timestamps (>24 h future post-adjust or pre-2000) quarantine to `rejected_records` (`CLOCK_OUT_OF_BOUNDS`).

---

## 6. Overload Control, Availability, DR & Production-vs-Prototype Boundary

- **Overload & Poison-Message Defenses:** Tablets use **capped exponential backoff with full jitter** to eliminate retry storms; malformed records route straight to `rejected_records` (DLQ) so poison payloads never block partition progress; horizontal autoscaling expands stateless APIs and stream processors on CPU and broker lag; back-pressure surfaces explicitly via `429 Retry-After` and monitoring lag curves during Annex A `E2` step-stress (`2×`/`3×` plateau).
- **Availability & Disaster Recovery:** Series-parallel modeling ([03-ack-and-dr-summary.md](03-ack-and-dr-summary.md)) yields **`99.98%`** (~105 min/yr **[Calculated]**) for both ingestion (target `99.95%` = 262.8 min/yr) and reads (target `99.9%` = 525.6 min/yr) because the operational DB is decoupled from the synchronous ingestion path. Single-AZ failure achieves **RPO = 0, RTO ≤ 30 min** via multi-AZ quorum replication. Full-region outage (design target only: **RPO ≤ 5 min, RTO ≤ 4 h**) uses continuous cross-region async WAL shipping to a warm-standby region plus daily encrypted snapshots and continuous WAL archiving to immutable (WORM) object storage. We acknowledge honestly that independent-failure math ignores correlated/common-mode faults and that short prototype runs cannot prove annual availability.
- **Production vs. Scaled Local Prototype (`k = 10` on MacBook Pro M1 Pro, 16 GB RAM):** The local Docker Compose prototype faithfully preserves every architectural invariant—2 independently stoppable brokers (`RF=2, min_insync=2`, ≥3 partitions/topic), 3 consensus DB nodes sharded by `hash(child_id)`, isolated vaccination/sensor paths, reject store, cache + RBAC/audit Read API, mock SMS file gateway, self-signed TLS where feasible, and Annex A/B/C load/fault/reconciliation tooling—while explicitly acknowledging that single-host containers simulate node/network failures (`F1–F6`, `D1`) rather than physical AZ power/hardware isolation. Next, **Milestone 2** selects concrete tools driven strictly by these invariants, our `≤ $8,000/month` production budget ceiling, ARM64 local feasibility, and Uganda Data Protection and Privacy Act (2019) compliance.
