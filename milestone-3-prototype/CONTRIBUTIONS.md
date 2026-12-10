# Statement of Individual Contributions (`CONTRIBUTIONS.md`)

**Course:** Cloud and Distributed Computing — Final Examination (Individual Assessment)  
**Project:** National Immunisation Data Hub (NIDH) Data Pipeline  
**Milestone Tag:** `m3-prototype`

---

## Declaration of Original Authorship

I declare that this repository and all submitted Milestone 1–5 artifacts represent my own individual examination work, completed without code sharing or collusion with any other student (in compliance with Part C, Section C2 & C6).

### My Responsibilities & Contributions

| Component / Area | Specific Work Performed & Verified by Student |
| :--- | :--- |
| **Milestone 1 — Architecture & Resilience** | Defined vendor-neutral data-flow, 3-AZ deployment + DR topology, 5-pilot-failure table, data model, capacity estimate, and availability/DR analysis; reviewed and verified Draw.io diagrams. |
| **Milestone 2 — Tool Selection & Cost/Privacy** | Selected and justified CockroachDB, Apache Kafka 3.9 KRaft / MSK, Custom Python consumers, Valkey 8, S3/Athena, and AWS `af-south-1` hosting; verified cloud pricing, licenses, and Uganda DPPA (2019) statutory controls. |
| **Milestone 3 — Prototype Implementation** | Built, configured, and executed the Docker Compose prototype (`nginx`, `ingest-api`, `vacc-processor`, `sensor-processor`, `read-api`, `init.sql`, `prometheus/grafana`, `generator.py`, `reconcile.py`), verified cold start, RBAC/audit, DLQ rejects, Mock SMS logs, and fault recovery on local hardware (MacBook Pro M1 Pro, 16 GB RAM). |
| **AI Assistance Disclosure** | Significant assistance from Antigravity (Google DeepMind) for initial code scaffolding, documentation drafting, and diagram XML generation is explicitly disclosed in `docs/ai-use-declaration.md` and appended to each Moodle submission. All generated code, calculations, and configurations were independently inspected, executed, tested, and understood so I can explain and live-modify any component during the supervised session and panel defense. |
| **Third-Party Attribution** | All external container images, libraries, and open-source tools are listed with source and license in `THIRD_PARTY.md`. |

**Student Name:** Kawooma Elijah Kaizzi  
**Registration / Student ID:** M24B38/023  
**Date:** 2026-11-30
