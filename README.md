# National Immunisation Data Hub (NIDH) — Data Engineering Pipeline

This repository contains the five-milestone architecture, tool selection, reproducible local prototype, experimental evaluation, and final defense materials for the **National Immunisation Data Hub (NIDH)**.

> **Data Integrity Notice:** All datasets, child IDs (`SYN-*`), facility records, sensor readings, SMS logs, and credentials in this project are **wholly synthetic**. No real patient, caregiver, facility, or Ministry of Health data is used.

## Repository Structure

```text
NIDH_DATA_PIPELINE/
├── README.md                          # Project overview and folder map
├── LICENSE                            # Repository license
├── milestone-1-architecture/          # M1: Vendor-neutral architecture & resilience design (20 marks)
│   ├── 01-capacity-estimate.md        # Capacity & bandwidth working (max 1 page)
│   ├── 02-data-model.md               # Annex B logical schema, partitioning, dedup, conflicts, clocks (max 1 page)
│   ├── 03-ack-and-dr-summary.md       # Ack durability point, availability math & DR summary
│   ├── 04-diagrams-guide.md           # Index & export guide for the 4 Draw.io diagrams
│   ├── 05-failure-scenarios.md        # 5 pilot failures table (F1–F6/E2/E3/E5/E6) + 2 annotated drawings
│   ├── 06-supporting-justification.md # Supporting architectural justification (max 4 pages)
│   ├── MILESTONE-1-CHEATSHEET.md      # Quick reference summary for M1 deliverables
│   ├── NIDH-Milestone-1-Design-Pack.docx # Compiled M1 design pack
│   ├── scripts/                       # Diagram rendering and M1 DOCX pack builder
│   └── diagrams/                      # Native Draw.io (.drawio) diagrams and exported PNGs
│       ├── 01-end-to-end-data-flow.drawio
│       ├── 02-deployment-zones-replication.drawio
│       ├── 03-failure-partition-split-brain.drawio
│       └── 04-failure-overload-and-read-isolation.drawio
├── milestone-2-tool-selection/        # M2: Stack table, comparisons, traceability, cost & privacy (20 marks)
│   ├── 01-stack-table.md              # 12-category stack table (3 marks)
│   ├── 02-critical-tool-comparisons.md # 5 critical tool comparisons (7 marks)
│   ├── 03-traceability-matrix.md      # M1 risk/decision -> chosen tool mapping (3 marks)
│   ├── 04-monthly-cost-model.md       # AWS af-south-1 cost model < $8,000/mo + $0 proto (4 marks)
│   ├── 05-data-protection-privacy-note.md # Uganda DPPA 2019, encryption, RBAC, audit (3 marks)
│   ├── 06-references-ieee.md          # Verified primary IEEE references
│   ├── 07-technology-selection-report.md # Complete technology selection report (max 6 pages)
│   ├── NIDH-Milestone-2-Technology-Selection-Report.docx # Compiled M2 report
│   ├── scripts/                       # M2 diagram generator and DOCX pack builder
│   └── diagrams/
│       └── 01-tool-architecture.drawio # Updated architecture diagram naming selected tools
├── milestone-3-prototype/             # M3: Reproducible Docker Compose prototype & demo (20 marks)
│   ├── start.sh / stop.sh             # Single cold-start command & Annex B wipe script
│   ├── docker-compose.yml / .dockerignore # 16 steady-state containers + 2 init jobs (shared build context)
│   ├── .env.example / README.md / CONTRIBUTIONS.md / THIRD_PARTY.md
│   ├── nidh_contract/                 # Shared stdlib wire codecs, domain constants & clock-skew helpers
│   ├── db/init.sql                    # Hash-sharded CockroachDB schema (RF=3, SERIALIZABLE)
│   ├── nginx/nginx.conf               # TLS 1.3 edge proxy + dual-pool rate limiting
│   ├── services/                      # ingest-api, processor (vacc + sensor), read-api (+ static dashboard)
│   ├── monitoring/                    # Prometheus + pre-provisioned Grafana dashboard
│   ├── scripts/                       # generate_certs.sh, workload_harness.py, generator.py, reconciler.py, reconcile.py, smoke_verify.sh
│   └── tests/                         # Stdlib unittest suite covering contract, engines, runtime, gateway & reconciler
├── milestone-4-experiments/           # M4: E1–E6, D1 durability, reconciliation & scaling model (20 marks)
│   ├── README.md                      # Hardware record, k=10 justification & execution guide
│   ├── 01-experiment-log.md           # Structured E1–E6 & D1 measured evidence log
│   ├── 02-scaling-model-and-optimization.md # National extrapolation (+30% headroom) & optimization study
│   ├── 03-supervised-session-runbook.md # 20-min exam runbook & exact F1–F6 commands
│   ├── charts/                        # Generated SVG charts
│   ├── results/                       # Experiment CSV/JSON summaries (raw *.jsonl dumps git-ignored)
│   └── scripts/                       # common.sh, load_runner.py, telemetry_csv.py, run_e1..e6, run_all_annex_a.sh, analyze_results.py
└── milestone-5-report-defense/        # M5: Final verified report, presentation, figures, evidence & defense notes (20 marks)
    ├── NIDH_Project_Report.docx       # Final verified project report (10 marks)
    ├── NIDH_Presentation_12min.pptx   # Final verified 12-slide 16:9 defense presentation (5 marks)
    ├── NIDH-Milestone-Overview.pptx   # Pre-demo milestone overview slides
    ├── 03-defense-qa-guide.md         # Defense Q&A notes
    ├── 04-deletion-declaration.md     # Signable Annex B 7-day post-panel deletion declaration
    ├── evidence/                      # results.csv, report_claims.csv, slides_claims.csv, CAPTIONS.md, VERIFICATION.md
    ├── figures/                       # 6 analytical PNG figures (fig01–fig06), 5 diagrams (diag01–diag05) & overview preview
    └── scripts/                       # build_figures.py, build_report.py, build_slides.py, build_overview_slides.py
```

## Milestone Progress

| Milestone | Scope | Status |
| :--- | :--- | :--- |
| **Milestone 1** | Architecture and resilience design (vendor-neutral, 4 Draw.io diagrams) | **Complete** |
| **Milestone 2** | Tool selection, cost model (`$6,810/mo < $8,000`), DPPA 2019 privacy & Draw.io diagram | **Complete** |
| **Milestone 3** | Reproducible local Docker prototype (`m3-prototype` tag; optional trial overlay via `.env`) | **Complete** (`3.39 GiB` idle RAM, `Lost=0`, `Duplicates=0`) |
| **Milestone 4** | Experiments (`E1–E6`, `D1`), Annex C reconciliation, scaling model & optimization | **Complete** (`556,070` unique events, `Lost=0`, `100/100` conflicts, `20/20` `D1`) |
| **Milestone 5** | Final report, 12-min deck, figures, Q&A & deletion form | **Complete** (`VERIFICATION.md` checked against `evidence/results.csv`) |

## Hardware & Execution Context

- **Local prototype host:** MacBook Pro (2021), Apple M1 Pro (ARM64), 16 GB RAM, 512 GB SSD.
- **Deployment strategy:** Reproducible local Docker Compose prototype scaled by divisor $k \in \{20, 10, 5, 2, 1\}$ (distinct from the multi-AZ production design). AWS Free Tier is optional and not used unless verified against current pricing.
