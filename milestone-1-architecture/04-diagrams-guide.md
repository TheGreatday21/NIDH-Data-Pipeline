# Milestone 1 — Architecture & Failure Diagrams Guide (Draw.io)

All Milestone 1 architecture and annotated failure diagrams are stored as native, editable **Draw.io (`.drawio`)** XML files in `milestone-1-architecture/diagrams/` and remain **vendor-neutral** ahead of Milestone 2 tool selection.

---

## 1. Diagram Inventory & Rubric Mapping

| File | Rubric Deliverable | What It Shows |
| :--- | :--- | :--- |
| [01-end-to-end-data-flow.drawio](diagrams/01-end-to-end-data-flow.drawio) | **End-to-End Data-Flow Diagram (7 marks)** | Offline tablets (3,200 facilities, 2,240 syncing), SMS/USSD adapter, isolated 3,200 cold-chain sensors, multi-AZ TLS load balancer + dual-pool rate limiter, stateless ingestion APIs, durable partitioned broker (`vaccination-events` keyed by `hash(child_id)` with **★ Barrier #1 ACK Point** vs. isolated `sensor-readings`), stateless processors, reject/DLQ store, 3-node operational DB (**★ Barrier #2 Quorum Commit**), isolated sensor time-series store, async CQRS view builder (`≤ 60 s`), isolated cache + RBAC Read API + `audit_read_log` + minimal dashboard, notification worker + **Mock SMS Gateway**, observability, and production-vs-prototype boundary. |
| [02-deployment-zones-replication.drawio](diagrams/02-deployment-zones-replication.drawio) | **Deployment Diagram: Nodes, Zones & Replication (6 marks)** | **Top:** Production 3-AZ regional cloud active-active deployment (zero SPOFs, synchronous `RF=3 / min_insync=2` broker ISR and `2-of-3` DB consensus quorum across AZ-A/B/C), immutable WORM backups, and cross-region warm-standby DR (`RPO ≤ 5 min`, `RTO ≤ 4 h`).<br>**Bottom:** Scaled local Docker Compose prototype on MacBook Pro M1 Pro (16 GB RAM, `k = 10`) with 2 stoppable brokers, 3 DB containers, 2 ingestion APIs, processors, cache/read API, monitoring, and Annex A/B/C load & fault harness — with explicit single-host scope caveat. |
| [03-failure-partition-split-brain.drawio](diagrams/03-failure-partition-split-brain.drawio) | **Annotated Failure Drawing #1 (part of 3 marks)** | **Pilot Failure #2:** 4-phase walkthrough of a rack/AZ network partition (Annex A **`F5`**) showing majority quorum election (`AZ-B + AZ-C`), strict minority fencing on isolated `AZ-A` (zero split-brain!), clean healing, and Annex C reconciliation — plus a worked numeric walkthrough of **drifted tablet clock handling** (`Δ_skew = device_send_ts − ingested_at_server`). |
| [04-failure-overload-and-read-isolation.drawio](diagrams/04-failure-overload-and-read-isolation.drawio) | **Annotated Failure Drawing #2 (part of 3 marks)** | **Pilot Failures #3 & #5:** Left panel shows retry-storm shaping (backoff + full jitter), dual-pool priority rate limiting, physically isolated vaccination vs. sensor broker topics, and DLQ/back-pressure (Annex A **`E2`**). Right panel shows the CQRS isolation boundary, `hash(child_id)` sharding defeating Annex A's 20% hot district, single-flight hot-key caching, and RBAC/paginated read replicas (Annex A **`E3`**). |

---

## 2. Opening, Editing & Exporting for Moodle Submission

You can inspect, compare against your own sketches, modify, and export high-resolution PNG/SVG/PDF versions using any of:

1. **VS Code Extension:** Install `hediet.vscode-drawio` ("Draw.io Integration") and click any `.drawio` file directly in VS Code to edit visually and export (`File → Export as → PNG/PDF`).
2. **Draw.io Desktop / Web:** Open [https://app.diagrams.net](https://app.diagrams.net) (or Draw.io Desktop) → `Open Existing Diagram` → choose the `.drawio` file → `File → Export as → PNG (300 DPI / 2× zoom) or PDF`.
3. **CLI Batch Export (optional, if Draw.io Desktop is installed on macOS):**
   ```bash
   /Applications/draw.io.app/Contents/MacOS/draw.io -x -f png -s 2 -o milestone-1-architecture/diagrams/ milestone-1-architecture/diagrams/
   ```
   *(All 4 `.drawio` XML files have been syntax-verified with Python's `xml.etree.ElementTree` parser: 0 syntax errors, 0 duplicate cell IDs.)*
