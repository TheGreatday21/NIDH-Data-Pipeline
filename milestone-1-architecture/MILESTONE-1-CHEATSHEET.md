# NIDH Pipeline

## 1. What It Is
The **National Immunisation Data Hub (NIDH)** is a fault-tolerant, offline-first distributed data pipeline for Uganda's **3,200 health facilities** and **150 districts (`D001`–`D150`)**. It handles two opposite write streams—bursty, clinical **Vaccination Batches** (`RPO = 0`, up to `815 events/s` peak) and steady **Cold-Chain Readings** (`3,200` fridges, `53.3/s`, `2–8 °C` WHO band)—plus **20,000 public viewers** and **500 analysts**, designed to eliminate **5 pilot failures** (disk-full/downtime, split-brain & drifted clocks, retry storms & shared-queue starvation, duplicate doses/silent overwrites/district hotspots, and dashboard queries freezing writes). All data and SMS logs are **100% synthetic (`SYN-*`)**.

---

## 2. Architecture & Key Numbers
```text
[2,240 Offline Tablets (≤500/batch, backoff+jitter)] ──┐
[Rural SMS/USSD]                                       ├─► [TLS Edge + Dual-Pool Limiter]
[3,200 Fridge Sensors (53.3/s, 120 B)] ────────────────┘     ├─ Pool A (Protected) ─► Ingest API ─► Broker (RF=3, minISR=2, acks=all)
                                                             │                          ★ BARRIER #1: HTTP 202 (RPO=0, p95 ≤ 500ms) ★
                                                             │                          └─► Vacc Processor ─► 3-Node Consensus DB (2-of-3)
                                                             │                              (SYN- / Skew / Dedup / Field Merge / Reject Store)
                                                             │                              ★ BARRIER #2: Commit offset ONLY after DB commit ★
                                                             ├─ Pool B (Shed 429 1st) ─► Sensor Stream ─► Sensor Processor ─► 90d Hot Store
                                                             └─ CQRS READ WALL (AP/PA-EL, ≤60s stale) ─► Valkey Cache (15–30s TTL + Single-Flight)
                                                                                                         └─► Pre-Aggregated Coverage Views + RBAC + Audit Log
```
* **Rates:** Normal `5.8/s` (`500k/day`); 30-min evening avg `611/s` (`E1`); 5/15/10-min trapezoid peak **`815/s`** (`1.1M ÷ 1,350 s`, `E2`); `+30%` headroom (`÷ 0.70`) = **`1,164/s`**; Sensors `53.3/s` (`6.4 KB/s`, target `76/s`); Dominant district `D001` = **`20%` (`37×` skew)**.
* **Storage (Yr 1):** `322.5 GB` raw vacc (`×2.5` index/WAL/MVCC = `806 GB` → `2.42 TB` at `RF=3`) + `90d` hot sensors (`300 GB` at `RF=3`) + broker/audit/views = `~3.27 TB` replicated → **`~4.7 TB` provisioned** (`+30%` disk headroom).
* **CAP / PACELC:** Vaccination Writes = **`CP / PC-EC`** (minority refuses `503`, zero split-brain); Dashboard Reads = **`AP / PA-EL`** (`≤ 60 s` freshness, `p95 ≤ 2 s`).
* **Availability & DR:** Modeled **`99.98%`** (`~105 min/yr`) vs. `99.95%` ingest / `99.9%` read targets (decoupled from DB). Single-AZ: **`RPO = 0, RTO ≤ 30 min`** (automated `< 60 s`). Full-Region DR (design only): **`RPO ≤ 5 min, RTO ≤ 4 h`**. Local prototype scales by **`k = 10`** (`$0/mo`); production AWS `af-south-1` + `eu-west-1` DR budgets at **`$6,810/mo < $8,000`**.

---

## 3. Key Files
| File | Role |
| :--- | :--- |
| `GLOSSARY.md` & `docs/adr/0001`–`0003` | Canonical domain vocabulary (13 terms) & 3 core architectural ADRs |
| `milestone-1-architecture/01-capacity-estimate.md` | Trapezoid (`815/s`), `+30%` headroom (`1,164/s`), `4.7 TB` storage, read surge, `k=10` |
| `milestone-1-architecture/02-data-model.md` | 11 entities, `hash(child_id)`, dedup, field-level merge, clock-skew formula |
| `milestone-1-architecture/03-ack-and-dr-summary.md` | Barrier #1 vs. #2, CAP/PACELC, `99.98%` availability math, DR targets |
| `milestone-1-architecture/05-failure-scenarios.md` & `06-supporting-justification.md` | 5 pilot failures matrix (`F1–F6`, `E2–E6`, `D1`) & full justification |
| `milestone-1-architecture/diagrams/01`–`04*.drawio` | End-to-end flow, 3-AZ deployment, partition/clock drawing, overload/CQRS drawing |
| `milestone-3-prototype/` & `milestone-4-experiments/results/measured_summary.json` | Runnable 16-container ARM64 prototype & measured `E1–E6`/`D1` proof (`Lost=0, Dups=0`) |

---

## 4. Key Architectural Decisions
* **`D-01` Isolate Vaccinations vs. Sensors (ADR 0001):** Bulkhead separate rate-limiters, topics, workers, and 90-day sensor TTL. *Rejected:* shared priority queue (sensor storms still cause head-of-line blocking / OOM).
* **`D-02` Acknowledge at Replicated Broker — Barrier #1 (ADR 0003):** `HTTP 202` only after `RF=3, min_insync=2, acks=all`. Upgraded M1's 2-broker sketch → **3 brokers** so 1 dead broker leaves `2 ≥ 2` and never halts writes. *Rejected:* API RAM ack (loses data) or sync DB ack (blows `500 ms` SLA).
* **`D-03` At-Least-Once + Idempotency (Barrier #2):** Commit consumer offset *strictly after* DB commit; deduplicate via UUID v4 `record_id`. *Rejected:* distributed 2PC "exactly-once".
* **`D-04` Partition Writes by `hash(child_id)` (ADR 0002):** Eliminates `20%` (`37×`) `D001` write hotspot AND co-locates all of one child's visits on 1 shard. *Rejected:* `district_id` (hotspot) or `facility_id` (cross-shard checks).
* **`D-05` Dual-Timestamp Clock Model:** `Δ_skew = device_send_ts − ingested_at_server` (`±300 s` valid; adjust larger skew; quarantine `> +24 h` / `< 2000`); always order by **System Time**. *Rejected:* trusting tablet clocks or discarding offline dates.
* **`D-06` Immutable Doses + Field-Level Profile Merge:** Doses = `first-commit-wins` + Reject Store (`LOGICAL_DUPLICATE_DOSE`); profiles = field-level merge + System-Time tie-break + Reject Store (`PROFILE_CONFLICT_SUPERSEDED`). *Rejected:* row-level LWW (silent overwrites).
* **`D-07` Strict CQRS Read Path:** Pre-aggregated **Coverage Views** (`≤ 60 s`) + hot-key cache (`15–30 s` TTL + single-flight) + server-side JWT RBAC + append-only **Read Audit Log** (Uganda DPPA 2019).

---

## 5. Four Capability Groups (With Evidence)
* **DOES NOW:** Bulkheaded write paths; Barrier #1 (`E1` `p95=52.9 ms`, `D1` `20/20` broker kills `Lost=0`); Barrier #2 & fault tolerance (`F1`, `F5`, `F2`, `E2` `237,850` recs, `E5` rolling restart — all `0` loss / `0` dups); `hash(child_id)` at `20%` `D001`; `E6` `100/100` field-level profile merges; clock-skew adjustment; `E3` `200` VUs (`99.82%` Valkey hit, read `p95=75.6 ms`, write `p95=104.0 ms`), RBAC `403`, async audit log, and M4 incremental view optimization (`2×` parallel processors).
* **COULD DO (Small Changes):** Cache `/v1/facilities` in Valkey; add `non_idempotent` to Nginx retries; log malformed sensor JSON to Reject Store & retain peak breach temp; automate `F4` (`tc netem`) in drill script.
* **MIGHT DO (New Work):** Provision AWS `af-south-1` + `eu-west-1` DR via Terraform/EKS/S3-Athena; supervisor UI to amend `LOGICAL_DUPLICATE_DOSE`; full internal mTLS + OIDC + S3 WORM audit streaming; distributed Valkey single-flight lock; licensed telecom SMS gateway.
* **CAN'T DO / NOT DESIGNED FOR:** Cannot prove annual `99.95%` availability or physical multi-AZ / full-region DR on 1 laptop; no common-mode fault immunity in math; no mythical "exactly-once"; no `RPO=0` on sensors (`acks=1`, sheds first); refuses writes if `2 of 3` nodes fail (intentional CP); never handles real patient data or real SMS.

---

## 6. Likely Panel Questions & Crisp Answers
1. **Why `815/s` instead of `611/s`, and why size to `1,164/s`?** `611/s` is the flat 30-min average; a 5/15/10-min trapezoid has `1,350` effective peak seconds (`1.1M ÷ 1,350 = 815/s`). Dividing by `0.70` (`1,164/s`) guarantees `30%` headroom for failovers and compaction.
2. **Why isolate `6.4 KB/s` sensors instead of a priority queue?** Sensors emit `9×` more messages/s normally and have lower criticality; a shared priority queue still shares memory/partitions and risks starving `RPO=0` vaccinations under a sensor storm.
3. **Isn't acknowledging before the DB risky for `RPO=0`?** No—Barrier #1 synchronously replicates to `≥ 2 of 3` brokers across separate zones before returning `202`. Waiting for the DB would break `p95 ≤ 500 ms` and tie upload availability to DB failovers.
4. **Why upgrade from 2 to 3 local brokers?** With `min_insync = 2`, losing 1 of 2 brokers leaves `1 < 2` and halts all clinic uploads; 3 brokers leave `2 ≥ 2` alive so writes continue with `RPO = 0`.
5. **What happens during a 2-min network partition isolating Zone A? What if 2 zones fail?** Zones B+C (`2 of 3`) elect a new Term-2 leader and keep writing; Zone A's lease expires and it refuses writes (`503`)—zero split-brain (leader-based Raft, not `R+W>N`). If 2 zones fail (`1 < 2`), the lone node MUST refuse writes (`503`) to prevent split-brain.
6. **How do you fix drifted clocks without punishing 4-day offline clinics?** Compute `Δ_skew = device_send_ts − ingested_at_server` at upload time. Offline clinics with accurate clocks have `Δ_skew ≈ 0` (4-day dates kept untouched); drifted clocks (`> ±300 s`) have `Δ_skew` subtracted; ordering always uses System Time.
7. **Does your laptop prove `99.95%` availability and full-region DR?** No—short single-host tests prove failover mechanics, recovery speed (`~10–29 s`), and `Lost=0/Dups=0`, NOT annual availability (which faces common-mode faults) or multi-region DR (`eu-west-1` is a design target).
