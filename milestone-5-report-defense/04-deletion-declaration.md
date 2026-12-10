# Annex B — Secure Data Deletion Declaration

**Course:** Cloud and Distributed Computing — Final Examination  
**Project:** National Immunisation Data Hub (NIDH) Data Pipeline  
**Submission Window:** Within **7 days after the Day 14 Panel Presentation** (Annex B / Part C Timetable)

---

## 1. Student Details

- **Student Name:** Kawooma Elijah Kaizzi
- **Registration / Student ID:** M24B38/023
- **Panel Presentation Date:** *[Insert Date]*
- **Deletion Execution Date:** *[Insert Date — must be within 7 days of panel]*

---

## 2. Scope of Synthetic Data & Resources to Delete

I confirm that **only wholly synthetic data** (`SYN-*` identifiers, synthetic facilities `F0001–F3200`, districts `D001–D150`, mock credentials, and mock SMS logs) was generated or processed during this examination, and that **zero paid or unpaid AWS/cloud resources** were provisioned (100% local Docker Compose execution).

Within 7 days following my panel session, the following local resources are permanently deleted:

| Resource Category | Location / Docker Artifact | Deletion Method | Verified? |
| :--- | :--- | :--- | :---: |
| **All Docker Containers & Networks** | `nidh-db-1/2/3`, `nidh-broker-1/2/3`, `nidh-ingest-1/2`, `nidh-vacc-processor(-2)`, `nidh-sensor-processor`, `nidh-valkey`, `nidh-read-api`, `nidh-nginx`, `nidh-prometheus`, `nidh-grafana`, `nidh-net` | `cd milestone-3-prototype && bash stop.sh --wipe` | `[ ]` |
| **All Persistent Database, Broker & Monitoring Volumes** | `db1_data`, `db2_data`, `db3_data`, `broker1_data`, `broker2_data`, `broker3_data`, `prom_data`, `grafana_data` | `docker compose down -v` (included in `stop.sh --wipe`) | `[ ]` |
| **Generated Synthetic Datasets, Logs & Local Secrets** | `milestone-3-prototype/data/`, `milestone-3-prototype/logs/mock_sms.log`, `milestone-3-prototype/certs/`, `milestone-3-prototype/.env`, `milestone-4-experiments/results/` (synthetic `sent.jsonl` / `ack.jsonl`) | `rm -rf milestone-3-prototype/data/* milestone-3-prototype/logs/* milestone-3-prototype/certs/* milestone-3-prototype/.env milestone-4-experiments/results/*/sent.jsonl milestone-4-experiments/results/*/ack.jsonl` | `[ ]` |
| **Cloud Resources (AWS / Managed DBs)** | None provisioned (`$0.00` cloud spend) | Confirmed via AWS Billing Console (0 active NIDH resources) | `[ ]` |

---

## 3. Exact Post-Panel Wipe & Verification Command

> **WARNING:** Do **NOT** run this until **after** your Day 14 panel session and grading are complete!

```bash
# 1. Destroy all containers, 8 named volumes, local certs, and mock SMS logs
cd milestone-3-prototype && bash stop.sh --wipe && rm -f .env

# 2. Remove large raw synthetic sent/ack logs from Milestone 4
cd ../milestone-4-experiments && find results -name "*.jsonl" -delete

# 3. Verify zero NIDH containers or volumes remain
docker ps -a --filter "name=nidh-" && docker volume ls --filter "name=milestone-3-prototype"
```

---

## 4. Signed Declaration

I, **Kawooma Elijah Kaizzi**, hereby declare that all synthetic datasets, database volumes, message-broker volumes, containers, temporary credentials/certificates, and logs created for the National Immunisation Data Hub (NIDH) examination have been securely deleted in accordance with Annex B, and that no real patient, caregiver, facility, or Ministry of Health data was ever accessed or stored.

**Signature:** \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_  
**Date:** \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_
