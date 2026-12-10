# Milestone 1 — Architecture & Failure Diagrams Guide (Draw.io)

All four Milestone 1 architecture and annotated failure diagrams are stored as clean, simplified, native **Draw.io (`.drawio`)** XML files in `milestone-1-architecture/diagrams/` alongside matching 240-DPI PNG exports (`*.png`) for direct embedding in reports and Moodle submissions. Every diagram remains **strictly vendor-neutral** ahead of Milestone 2 tool selection.

---

## 1. Diagram Inventory & Rubric Mapping

| Diagram Source (`.drawio`) & Preview (`.png`) | Rubric Deliverable | Visual Design & What It Shows |
| :--- | :--- | :--- |
| [01-end-to-end-data-flow.drawio](diagrams/01-end-to-end-data-flow.drawio) / [PNG](diagrams/01-end-to-end-data-flow.png) | **End-to-End Data-Flow Diagram (7 marks)** | Three color-coded horizontal swimlanes for instant visual scanning: **(1) Blue — Critical Vaccination Path** (3,200 clinics → TLS/Pool A → Ingestion API → Vaccination Stream with **Barrier #1 HTTP 202 ACK Point** → Processor → Reject/DLQ & **Barrier #2 2-of-3 Raft Operational DB** sharded by `hash(child_id)`); **(2) Green — Isolated Cold-Chain Sensor Bulkhead** (3,200 units → Pool B `HTTP 429` shedding → Sensor Stream → WHO 2–8 °C Processor → 90-day Sensor Store); **(3) Purple/Gold — Isolated CQRS Read Path, Outbox/Mock SMS & Observability** (incremental delta views within `≤ 60 s` SLA → hot cache + fail-closed RBAC/audit Read API → 20k public / 500 analysts, plus `flock`-locked file-only Mock SMS alerts and 70%/85% disk alarms). |
| [02-deployment-zones-replication.drawio](diagrams/02-deployment-zones-replication.drawio) / [PNG](diagrams/02-deployment-zones-replication.png) | **Deployment Diagram: Nodes, Zones & Replication (6 marks)** | **Top-left:** Production 3-AZ regional cloud (`AZ-A / AZ-B / AZ-C`, zero SPOFs, budget `≤ $8,000/mo`) showing Geo-DNS + Multi-AZ TLS LB/WAF, synchronous `Sync ISR` broker replication (`RF=3, min_insync=2`), and synchronous `Raft 2/3` DB consensus (`hash(child_id)`). **Top-right:** Secondary DR region with WORM Object Storage (`Snapshots + WAL`), Warm-Standby DR (`RPO ≤ 5 min`, `RTO ≤ 4 h`, design target only), and calculated `99.98%` availability summary. **Bottom:** Scaled local Docker Compose prototype (`k = 10`, MacBook Pro M1 Pro 16 GB RAM, 16 steady-state + 2 init containers: 3 stoppable brokers, 3 DB nodes, 2 APIs, 3 processors [2× vacc + 1× sensor], cache/read API, load/fault harness) with an explicit **Honest Boundary** banner. |
| [03-failure-partition-split-brain.drawio](diagrams/03-failure-partition-split-brain.drawio) / [PNG](diagrams/03-failure-partition-split-brain.png) | **Annotated Failure Drawing #1 (part of 3 marks)** | **Pilot Failure #2:** Clean 4-column progression of a 2-minute network partition (**`F5`**) — *Normal (2-of-3 Quorum)* → *Link Cut isolating `AZ-A` (`1 < 2`)* → *Safe Fencing (`AZ-A` returns `HTTP 503` while `AZ-B + AZ-C` elect Term 2)* → *Heal & Annex C Reconciliation (`Lag = 0, Lost = 0, Phantom = 0, Dups = 0`)*. Bottom strip shows the companion 4-step **Drifted Tablet Clock Defense** (`Δ_skew = device_send_ts − server_utc`), fixing a `+3 h` watch error without rejecting a 4-day offline clinic. |
| [04-failure-overload-and-read-isolation.drawio](diagrams/04-failure-overload-and-read-isolation.drawio) / [PNG](diagrams/04-failure-overload-and-read-isolation.png) | **Annotated Failure Drawing #2 (part of 3 marks)** | **Pilot Failures #3 & #5:** Two clean side-by-side panels. **Part A (Left):** Overload bulkhead (`E2`) separating protected Vaccination Pool A (`1,164 rec/s`) from sheddable Sensor Pool B (`HTTP 429`), plus poison-record Reject Store and fatal poison-batch log routing. **Part B (Right):** Hard **CQRS Isolation Wall** blocking public/analyst queries from `hash(child_id)` write shards (`20% D001` skew spread evenly), feeding incremental delta views (`< 1 s`, `≤ 60 s` SLA) → Hot-Key Cache (`70% E3`) & Fail-Closed 3-Role RBAC Read API (`30% E3`) → 20k public / 500 analysts (`E3`). |

---

## 2. Editing in VS Code & Re-Exporting PNGs

All four `.drawio` files use concise labels (≤ 3 short lines per shape), explicit orthogonal arrow anchor points (`exitX`/`exitY`/`entryX`/`entryY`), and standard Draw.io shapes (`rounded=1`, `shape=cylinder3`) so they open cleanly in VS Code with zero layout distortion:

1. **Edit interactively in VS Code:** Open any `.drawio` file in `milestone-1-architecture/diagrams/` using the installed **Draw.io Integration (`hediet.vscode-drawio`)** extension to inspect, rearrange, or export via `File → Export as → PNG / PDF`.
2. **Batch re-render PNGs cleanly from XML (240 DPI):**
   ```bash
   python3 milestone-1-architecture/scripts/render_drawio_to_png.py
   ```
   *(All 4 `.drawio` files are XML-validated via Python's `xml.etree.ElementTree` and visually verified for zero text clipping, zero missing font glyphs, and zero arrow collisions.)*
