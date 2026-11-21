# National Immunisation Data Hub (NIDH) — Data Engineering Pipeline

This repository contains the five-milestone architecture, tool selection, reproducible local prototype, experimental evaluation, and final defense materials for the **National Immunisation Data Hub (NIDH)**.

> **Data Integrity Notice:** All datasets, child IDs (`SYN-*`), facility records, sensor readings, SMS logs, and credentials in this project are **wholly synthetic**. No real patient, caregiver, facility, or Ministry of Health data is used.

## Repository Structure

```text
NIDH_DATA_PIPELINE/
├── README.md                          # Project overview and folder map
├── docs/
│   ├── decision-log.md                # Living Decision & Learning Log across Milestones 1–5
│   └── ai-use-declaration.md          # Running AI-use log for Moodle submission declarations
├── milestone-1-architecture/          # M1: Vendor-neutral architecture & resilience design (20 marks)
│   ├── 01-capacity-estimate.md        # Capacity & bandwidth working (max 1 page)
│   ├── 02-data-model.md               # Annex B logical schema, partitioning, dedup, conflicts, clocks (max 1 page)
│   ├── 03-ack-and-dr-summary.md       # Ack durability point, availability math & DR summary
│   ├── 04-diagrams-guide.md           # Index & export guide for the 4 Draw.io diagrams
│   ├── 05-failure-scenarios.md        # 5 pilot failures table (F1–F6/E2/E3/E5/E6) + 2 annotated drawings
│   ├── 06-supporting-justification.md # Supporting architectural justification (max 4 pages)
│   └── diagrams/                      # Native Draw.io (.drawio) diagrams
│       ├── 01-end-to-end-data-flow.drawio
│       ├── 02-deployment-zones-replication.drawio
│       ├── 03-failure-partition-split-brain.drawio
│       └── 04-failure-overload-and-read-isolation.drawio
├── milestone-2-tool-selection/        # M2: Stack table, comparisons, traceability, cost & privacy (20 marks)
├── milestone-3-prototype/             # M3: Reproducible Docker Compose prototype & demo (20 marks)
├── milestone-4-experiments/           # M4: E1–E6, D1 durability, reconciliation & scaling model (20 marks)
└── milestone-5-report-defense/        # M5: Final report, presentation, Q&A & deletion declaration (20 marks)
```

## Milestone Progress

| Milestone | Scope | Status |
| :--- | :--- | :--- |
| **Milestone 1** | Architecture and resilience design (vendor-neutral, Draw.io diagrams) | **Draft Complete** (ready for review / M2 next) |
| **Milestone 2** | Tool selection, cost model (< \$8,000/mo), privacy note | **Next** |
| **Milestone 3** | Reproducible local Docker prototype (`m3-prototype` tag) | Pending Milestone 2 |
| **Milestone 4** | Experiments (E1–E6, D1), reconciliation & scaling model | Pending Milestone 3 |
| **Milestone 5** | Final report, 12-min presentation, Q&A & deletion declaration | Pending Milestone 4 |

## Hardware & Execution Context

- **Local prototype host:** MacBook Pro (2021), Apple M1 Pro (ARM64), 16 GB RAM, 512 GB SSD.
- **Deployment strategy:** Reproducible local Docker Compose prototype scaled by divisor $k \in \{20, 10, 5, 2, 1\}$ (distinct from the multi-AZ production design). AWS Free Tier is optional and not used unless verified against current pricing.
