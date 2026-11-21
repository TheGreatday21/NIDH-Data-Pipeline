# NIDH Decision and Learning Log

This living log tracks milestone status, architectural decisions, rejected alternatives, explicit assumptions, evidence collected, unresolved risks, and defense talking points across Milestones 1–5.

---

## Current Project State

- **Current Milestone:** Milestone 1 — Architecture and Resilience Design (**Complete**: all deliverables drafted, including 4 Draw.io diagrams, failure table, and supporting justification).
- **Selected Tools:** None yet (intentionally vendor-neutral during Milestone 1; tool selection begins in Milestone 2).
- **Local Machine:** MacBook Pro (2021), Apple M1 Pro (ARM64), 16 GB RAM, 512 GB storage.
- **Scale Divisor `k`:** Annex A default `k = 10` (`320` facilities/sensors, `224` tablets, E1 `61/s` vacc & `5/s` sensors, E2 `82/s` plateau; `k = 5` stretch option pending M3/M4 measurement).
- **Hosting Constraint:** None mandated; regional cloud deployment is permitted (Uganda Data Protection and Privacy Act 2019 cross-border compliance to be documented in M2).
- **Diagram Format:** Draw.io (`.drawio` XML) stored in `milestone-1-architecture/diagrams/`.
- **Timetable (Part C, EAT = UTC+3):** Day 2 Moodle reg → Day 3 M1 → Day 4 M2 → Day 7 M3 (`m3-prototype` + 5-min demo) → Day 8–9 M4 supervised session → Day 11 M4 log → Day 13 M5 report → Day 14 M5 panel → within 7 days post-panel: delete data & submit deletion declaration.

---

## Decisions Made (Milestone 1)

| ID | Decision | Rationale | Alternatives Rejected & Why |
| :--- | :--- | :--- | :--- |
| **D-01** | **Split vaccination and cold-chain sensor ingestion into isolated paths (separate endpoints/queues/workers).** | Prevents Pilot Failure #3 where 53 readings/s of low-value sensor traffic starves high-value vaccination batches. Allows distinct retention, back-pressure, and load-shedding policies (shed/downsample sensors before ever rejecting vaccinations). | *Shared queue with priority flags:* Priority queues still share broker partitions, memory pressure, and consumer pools; misbehaving sensor storms can still cause head-of-line blocking or broker OOM. |
| **D-02** | **Define the Acknowledgement Durability Point at synchronous multi-replica commit in the durable message broker (`RF=3`, `min_insync_replicas=2`, `acks=all`), NOT at the operational DB.** | Guarantees **RPO = 0** for acknowledged records across any single node/zone failure while keeping ingestion p95 `≤ 500 ms` during 815 rec/s bursts and decoupling ingestion from operational DB slowdowns or maintenance. | *(a) Ack on API receipt before durable replication:* Violates RPO = 0 if the API node crashes.<br>*(b) Synchronous end-to-end write to DB + analytics views before ACK:* Violates p95 `≤ 500 ms` under burst/failover and couples ingestion availability to DB availability. |
| **D-03** | **Use at-least-once delivery + idempotent processing rather than claiming end-to-end "exactly-once".** | Network retries and processor restarts inevitably duplicate messages; idempotent writes using `record_id` plus logical uniqueness on `(child_id, vaccine_code, dose_no)` guarantee zero duplicates safely and honestly. | *Distributed 2PC across broker and DB:* High latency, fragile under partitions, and unnecessary when downstream sinks are idempotent. |
| **D-04** | **Partition operational vaccination tables and vaccination stream by `hash(child_id)` instead of `district_id`.** | Eliminates Pilot Failure #4 (district partition hotspot, e.g., Kampala overloading one shard) AND co-locates all doses for a child on one shard so `UNIQUE (child_id, vaccine_code, dose_no)` and concurrent profile edits execute as local single-shard ACID transactions. | *Partition by `district_id`:* Causes severe skew toward high-population urban districts.<br>*Partition by `facility_id`:* Breaks single-shard uniqueness when a child visits two different clinics. |
| **D-05** | **Dual-timestamp clock model (`administered_at_device` + `ingested_at_server`) with `device_send_time` skew estimation.** | Solves Pilot Failure #2 without falsely penalizing legitimately offline clinics (a tablet offline for 5 days has a valid old `administered_at_device`, whereas `device_send_time - ingested_at_server` isolates actual tablet clock drift). | *Trust tablet clock directly:* Corrupts epidemiological dates and conflict ordering.<br>*Discard tablet timestamp and use server receipt time as clinical date:* Loses the actual date a child was vaccinated during multi-day offline outages. |
| **D-06** | **Immutable append-only doses (`first-commit-wins` + DLQ on logical duplicate) and field-level merge + server-time tie-break + conflict log for child profiles.** | Prevents Pilot Failure #4 (duplicate doses and silent overwrites when two clinics edit the same child while offline). Every superseded value is preserved in a conflict audit table. | *Row-level Last-Write-Wins (LWW) using tablet clocks:* Silently overwrites unrelated fields edited by another clinic and breaks when tablet clocks drift. |
| **D-07** | **Separate CQRS-style read path (pre-aggregated district/national views + cache) from the operational write store.** | Prevents Pilot Failure #5 (20,000 public users + 500 analysts freezing writes) while comfortably meeting dashboard p95 `≤ 2 s` and `≤ 60 s` data freshness. | *Run `GROUP BY` dashboard queries directly on operational primary:* Freezes writes under campaign + read surge. |

---

## Temporary Assumptions Log

Every assumption below is flagged as **Assumed** (or updated to **Resolved** from Annex A/B/C and user confirmation):

1. **A-01 (Exam Annexes — RESOLVED):** Annex A (`k ∈ {20,10,5,2,1}`, default `k = 10`, 20% hot district, faults `F1–F6`, `E1–E6`), Annex B (exact synthetic fields: `record_id` UUID v4, `child_id` `SYN-` + 10 digits across 1,000,000 children, `F0001–F3200`, `D001–D150`, vaccines `BCG/OPV/PENTA/PCV/ROTA/IPV/MCV`, doses `1–3`, `batch_no`, `device_id`, `administered_at`, `device_ts`, `payload_padding` ~1 KB; sensor `sensor_id, facility_id, ts, temp_c`; 7-day post-panel deletion), and Annex C (`sent`/`ack` logs, drain-then-compare, `D1` 20× kill) are now locked into Milestone 1.
2. **A-02 (District count — RESOLVED):** Confirmed as **`150` districts (`D001`–`D150`)** per Annex B, with `20%` of records targeting one hot district (`~37×` skew) per Annex A.
3. **A-03 (Storage expansion — Assumed):** Operational DB index/WAL/MVCC overhead assumed at `2.5×` raw payload; audit/DLQ/views add `20%`; hot sensor retention in operational store is `90 days` with older readings archived compressed to cold object storage.
4. **A-04 (Read workload behavior — Assumed):** Public dashboard users average 1 refresh every `30 s` (`~1,334 API calls/s` across 20,000 users) with `≥ 95%` cache hit rate via 15–30 s TTL + single-flight coalescing; 500 analysts average 1 query every `20 s` (`~25 queries/s`).
5. **A-05 (Clock skew threshold — Assumed):** Tablet clock skew within `±300 s` (±5 min) is treated as valid; larger skew triggers deterministic adjustment (`device_ts − Δ_skew`) and warning; impossible dates (>24 h future post-adjust or pre-2000) quarantine to DLQ.
6. **A-06 (Cold-chain threshold — Assumed):** Standard WHO EPI vaccine cold-chain safe range is `2.0 °C to 8.0 °C` (to be verified and cited in IEEE style in Milestone 2).
7. **A-07 (Hosting & Data Residency — RESOLVED for constraint; Legal check in M2):** User confirmed no hosting constraint—regional cloud deployment is permitted. Uganda Data Protection and Privacy Act (2019) cross-border transfer safeguards (Section 19) will be verified from primary sources in Milestone 2.
8. **A-08 (Availability baseline — Assumed):** Single-node availability `99.5%`, managed LB `99.99%`; short prototype runs cannot statistically prove annual 99.95%/99.9% availability.

---

## Commands Executed & Evidence Collected

| Date | Milestone | Command / Action | Output / Artifact |
| :--- | :--- | :--- | :--- |
| 2026-11-21 | M1 (1A) | Created repository layout, Decision Log, AI-Use Log, Capacity Estimate, Data Model, and Ack/DR Summary | [01-capacity-estimate.md](../milestone-1-architecture/01-capacity-estimate.md), [02-data-model.md](../milestone-1-architecture/02-data-model.md), [03-ack-and-dr-summary.md](../milestone-1-architecture/03-ack-and-dr-summary.md) |
| 2026-11-21 | M1 (1B) | Aligned M1 to Annex A/B/C; created 4 Draw.io diagrams + XML validation (`python3 xml.etree.ElementTree`); completed Failure Scenarios & 4-page Supporting Justification | [01-end-to-end-data-flow.drawio](../milestone-1-architecture/diagrams/01-end-to-end-data-flow.drawio), [02-deployment-zones-replication.drawio](../milestone-1-architecture/diagrams/02-deployment-zones-replication.drawio), [03-failure-partition-split-brain.drawio](../milestone-1-architecture/diagrams/03-failure-partition-split-brain.drawio), [04-failure-overload-and-read-isolation.drawio](../milestone-1-architecture/diagrams/04-failure-overload-and-read-isolation.drawio), [04-diagrams-guide.md](../milestone-1-architecture/04-diagrams-guide.md), [05-failure-scenarios.md](../milestone-1-architecture/05-failure-scenarios.md), [06-supporting-justification.md](../milestone-1-architecture/06-supporting-justification.md) |

---

## Unresolved Risks & Open Questions

1. **Global `record_id` vs. shard-local `child_id` uniqueness:** Milestone 2 tool selection must confirm how global `record_id` uniqueness is enforced cleanly across shards alongside `hash(child_id)` co-location.
2. **ARM64 Container Compatibility & Memory Budget:** MacBook Pro M1 Pro (16 GB RAM) requires ARM64-native container images in Milestone 3 (3 DB nodes + 2 brokers + APIs + processors + cache + monitoring + load generator) to fit comfortably under 8–10 GB Docker RAM.
3. **Uganda DPPA (2019) & Cloud Pricing Verification:** Milestone 2 must verify live AWS/cloud pricing (under `$8,000/month`) and Uganda Data Protection and Privacy Act (2019) primary citations in IEEE format before locking in the stack.

---

## What You Should Be Able to Explain (Defense Checklist — M1 So Far)

- Why `1,100,000` records over a 5/15/10-minute trapezoid produces an `815 records/s` plateau (effective duration `1,350 s`).
- Why vaccinations and sensors MUST NOT share a queue, even though normal sensor bandwidth (`6.4 KB/s`) looks small.
- Why acknowledging at a multi-replica broker (instead of waiting for the DB) meets BOTH p95 `≤ 500 ms` AND RPO = 0.
- Why `hash(child_id)` beats `district_id` as the operational shard key.
- How `device_send_time - ingested_at_server` distinguishes a drifted tablet clock from a tablet that was offline for 4 days.
- Why short 10-minute prototype tests measure failover time and error rate, NOT 99.95% annual availability.
