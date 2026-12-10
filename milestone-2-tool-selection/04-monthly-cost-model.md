# Milestone 2 — Monthly Production Cost Model (1 Page, 4 Marks)

> **Budget Ceiling:** **`≤ USD $8,000 / month`** **[Assumed (Brief)]** for recurring production infrastructure.
> **Region:** AWS Africa (Cape Town) `af-south-1` (3 AZs) primary + AWS Europe (Ireland) `eu-west-1` warm-standby DR.
> **Billing Basis:** `730 hours/month`, On-Demand rates (conservative upper bound — no upfront Reserved Instance discount assumed). Published rates are cited in [06-references-ieee.md](06-references-ieee.md) and labeled **[Assumed (Ref)]** (verified public list estimate), **[Assumed]**, or **[Calculated]**.
> **Local Prototype Spend:** **`USD $0.00 / month`** — runs 100% locally via Docker Compose on MacBook Pro M1 Pro (16 GB RAM). No paid cloud resources are provisioned during the assessment.

---

## 1. Monthly Recurring Production Cost Breakdown (Year 1)

| Tier / Service | Sizing & Quantity | Unit Rate (USD) | Monthly Cost (USD) | Basis & Notes |
| :--- | :--- | :--- | :---: | :--- |
| **Operational DB — CockroachDB Cloud Standard** (`af-south-1`, 3 AZs, `RF=3`) | 12 vCPUs (3 × 4 vCPU) + 4,500 GB storage (3.27 TB Yr-1 replicated + 30% headroom) | `$0.22/vCPU-hr` **[Assumed (Ref [5])]** *(US `$0.092–$0.18` + `af-south-1` premium)*; `$0.10/GB-mo` **[Assumed (Ref [16])]** | **$2,377.20** | Compute `$1,927.20` + Storage `$450.00` **[Calculated]**. Includes enterprise license, 3-AZ Raft, backups & 99.99% SLA. |
| **Queue / Stream — Amazon MSK Provisioned** (`af-south-1`, 3 AZs, `RF=3`) | 3 × `kafka.m7g.xlarge` + 900 GB gp3 storage (300 GB/broker) | `$0.4080/broker-hr` **[Assumed (Ref [11])]**; `$0.10/GB-mo` **[Assumed (Ref [11])]** | **$983.52** | Compute `$893.52` + Storage `$90.00` **[Calculated]**. Absorbs `815/s` + `3×` bursts + 7-day outage buffer. |
| **Compute & Orchestration — Amazon EKS + Graviton3 Workers** (`af-south-1`, 3 AZs) | 1 EKS cluster + 6 × `m7g.large` baseline (2/AZ) + campaign burst allowance (6 × `c7g.large`, 56 d/yr ≈ 112 h/mo) + 600 GB EBS gp3 | EKS `$0.10/hr` **[Assumed (Ref [17])]**; `m7g.large` `$0.1080/hr` **[Assumed (Ref [18])]**; `c7g.large` `$0.0969/hr` **[Assumed (Ref [18])]**; gp3 `$0.10/GB-mo` | **$706.04** | EKS `$73.00` + Baseline `$473.04` + Burst `$100.00` *(actual calc `$65.12`, rounded up)* + EBS `$60.00` **[Calculated]**. Hosts FastAPI Ingest, Processors, Read API, Prometheus/Grafana. |
| **Cache — Amazon ElastiCache for Valkey** (`af-south-1`, 2 AZs) | 2 × `cache.r7g.large` (Primary + Replica, 13.07 GiB RAM each) | `$0.22/node-hr` **[Assumed (Ref [12])]** *(upper bound incl. `af-south-1` premium)* | **$321.20** | `2 × $0.22 × 730` **[Calculated]**. Absorbs ≥95% of 20,000-user hot summary read surge. |
| **Analytics Archive & Backups — S3 (WORM) + Athena** (`af-south-1`) | 3,000 GB S3 Standard/Archive (WORM snapshots + WAL + Parquet) + 10 TB/mo Athena scanned | S3 `$0.026/GB-mo` **[Assumed (Ref [16])]**; Athena `$5.00/TB` **[Assumed (Ref [13])]** | **$128.00** | S3 `$78.00` + Athena `$50.00` **[Calculated]**. Partitioned Parquet cuts analyst scan cost ~80% vs. CSV. |
| **Networking, LB, Security & CloudWatch** (`af-south-1`) | 1 Multi-AZ ALB + WAF; 3 NAT GWs + 1 TB; 5 TB cross-AZ transfer; 2 TB internet egress; KMS (4 CMKs) + Secrets + CloudWatch | ALB `$22` + LCU/WAF `$80`; NAT `$0.06/hr` + `$0.06/GB` **[Assumed (Ref [18])]**; Inter-AZ `$0.02/GB` RT **[Assumed (Ref [17])]**; Egress `$0.11/GB` **[Assumed]**; KMS/CW `$85` **[Assumed]** | **$698.40** | ALB/WAF `$102.00` + NAT `$191.40` + Cross-AZ `$100.00` + Egress `$220.00` + KMS/CW `$85.00` **[Calculated]**. |
| **Cross-Region DR — Warm Standby (`eu-west-1`)** | 4-vCPU standby DB + 1.5 TB standby storage + 1 TB/mo cross-region WAL transfer + 3 TB DR S3 | Standby DB `$0.15/vCPU-hr` **[Assumed]** + `$0.10/GB` + CRR `$0.05/GB` + S3 `$0.023/GB` **[Assumed]** | **$707.00** | Standby DB `$438.00` + Storage `$150.00` + CRR/S3 `$119.00` **[Calculated]**. Achieves `RPO ≤ 5 min`, `RTO ≤ 4 h` (compute provisioned via Terraform on failover). |
| **Baseline Recurring Subtotal** | — | — | **$5,921.36** | **`$2,078.64/mo` (26.0%) below `$8,000` ceiling** **[Calculated]**. |
| **Contingency Buffer (15%)** | Absorbs unexpected campaign spikes, regional price drift, or extra egress | `15% × $5,921.36` | **$888.20** | **[Calculated]** |
| **TOTAL MONTHLY PRODUCTION BUDGET** | **Full Multi-AZ HA + Cross-Region DR + 15% Contingency** | — | **$6,809.56** | **Safely `$1,190.44/mo` (14.9%) under the `$8,000/mo` ceiling** **[Calculated]**. |

---

## 2. Sensitivity, Growth & Cost-Control Reasoning

1. **Year 2–5 Storage Growth Control:** Unbounded operational DB growth (`+806 GB` logical / `+2.42 TB` replicated per year) would add `~$242/month` each year **[Calculated]**. Archiving vaccination events older than 3 years and sensor readings older than 90 days into compressed S3 Parquet (`$0.026/GB-mo` vs. `$0.30/GB-mo` for `3×` replicated operational SSD — an **`11.5×` unit-cost reduction** **[Calculated]**) keeps recurring costs flat below `$8,000/month` over a 5-year horizon.
2. **Hidden Cost Traps Explicitly Budgeted:** Cross-AZ data transfer (`$0.01/GiB` each way = `$0.02/GiB` round-trip in AWS) and 3-AZ NAT Gateways are notorious budget breakers; both are explicitly modeled above (`$291.40/mo` combined) and mitigated using Kubernetes topology-aware routing (pods read same-AZ Valkey/replicas) and VPC Gateway Endpoints for S3 (`$0` NAT charge for S3 traffic).
3. **Reserved Capacity Upside (Not Yet Claimed):** Purchasing 1-year Compute Savings Plans / Reserved Instances on steady-state MSK, EKS, and ElastiCache after 90 days of measured production telemetry would save an estimated **`25–35%` (`~$600–$800/month`)** **[Assumed]**, providing extra room for regional scaling or self-hosted **YugabyteDB (Apache 2.0)** migration (`~$1,400–$1,800/mo` DB cost) if desired.
4. **Limits of Cost Estimate:** Exact CockroachDB Cloud regional multipliers in `af-south-1`, actual campaign egress volumes, and final production node counts will be calibrated against **Measured** per-node throughput from Milestone 4's scaling model before any real cloud deployment.
