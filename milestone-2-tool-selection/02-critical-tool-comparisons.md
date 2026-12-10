# Milestone 2 — Critical Technology Comparisons (Max 2 Pages, 7 Marks)

Five critical architectural decisions evaluated across six criteria (**Consistency, Throughput, Operational Burden, Licensing, Skills, Cost**). Citations `[1]`–`[18]` map to Exhibit B (`06-references-ieee.md`).

## Decision 1 (Mandatory): Operational Distributed Database
**Driver:** Survive `F1`/`F5` (`RPO = 0`, zero split-brain); defeat 20% `D001` skew; enforce global `UNIQUE(record_id)` + single-shard `UNIQUE(child_id, vaccine_code, dose_no)` + atomic `E6` field merge; run 3 nodes locally on 16 GB ARM64.

| Criterion | **CockroachDB** *(Selected)* | **YugabyteDB** *(Fallback)* | **Apache Cassandra** *(Alt 2)* | **PostgreSQL + Patroni/Citus** *(Alt 3)* |
| :--- | :--- | :--- | :--- | :--- |
| **Consistency** | **SERIALIZABLE** via 3-node Raft + leaseholders; zero split-brain (`F5`) [1]; atomic dual `UNIQUE`. | **Serializable/Snapshot** via Raft (DocDB) + YSQL [2]; supports hash-sharding & global unique indexes. | **Tunable Quorum** (`R+W>N`) [3]; cross-row uniqueness requires slow 4-RTT Paxos LWTs. | **ACID** per node; Patroni is single-primary (no write sharding); Citus restricts cross-shard unique keys [4]. |
| **Throughput** | Linear horizontal writes via `USING HASH (child_id)`; absorbs `1,164 rec/s` (+30%) on 12 vCPU **[Assumed]**. | Comparable hash-sharded write scaling; higher RAM overhead from dual `yb-master`/`yb-tserver` [2]. | High raw append (`10k+/s`), but degrades sharply under Paxos LWT deduplication [3]. | Single-primary Postgres bottlenecks on campaign burst + 20% `D001` skew. |
| **Ops Burden** | **Low** (Cloud Standard manages 3-AZ Raft/backups [5]; single Go binary `~500 MB`/node locally). | **Medium** (tuning `yb-master` + `yb-tserver` + YSQL; `≥2 GB`/node local RAM [2]). | **High** (compaction, tombstones, repairs; heavy JVM `6–12 GB` for 3 local nodes). | **Medium–High** (Patroni + etcd + PgBouncer + Citus coordinator = 7+ parts). |
| **Licensing** | **CSL** (Cloud Standard includes license [6]); **`v24.1` Core (BSL)** pinned locally to avoid v24.3 offline throttling [7]. | **Apache 2.0 core** (`$0` self-hosted at any scale) [2]. | **Apache 2.0** (`$0`) [3]. | **PostgreSQL License**; Citus **AGPLv3** [4]. |
| **Skills & Cost** | Low SQL curve (`psycopg3`). **`$2,377/mo`** Cloud Standard `af-south-1` (12 vCPU + 4.5 TB) **[Calculated]** [5]. | Low SQL curve. `~$1,400–$1,800/mo` self-hosted EC2 (`$0` license, higher ops staff) **[Calculated]**. | Steep CQL modeling. `~$1,500–$2,000/mo` EC2 + ops **[Assumed]**. | Low Postgres / Medium Citus. `~$1,200–$1,800/mo` RDS/EC2. |

**Verdict:** **CockroachDB** uniquely combines 3-node Raft fencing, `USING HASH(child_id)`, atomic dual-uniqueness SQL, and a compact local ARM64 footprint. **YugabyteDB (Apache 2.0)** is the documented SQL drop-in fallback if the Ministry bans commercial licenses.

## Decision 2: Durable Partitioned Event Stream
**Driver:** Barrier #1 ACK (`RF=3, min_insync=2, acks=all, RPO=0, p95 ≤ 500 ms`); isolated vaccination vs. sensor topics; survive `F2` (1 broker kill) with live writes.

| Criterion | **Apache Kafka 3.9 KRaft / Amazon MSK** *(Selected)* | **Redpanda** *(Alternative 1)* | **RabbitMQ Quorum Queues** *(Alternative 2)* |
| :--- | :--- | :--- | :--- |
| **Consistency & Throughput** | **Strong ISR durability** (`acks=all`, `minISR=2` across 3 brokers survives `F2`); ZooKeeper-free KRaft; `100k+ msg/s` (`815/s` uses `<5%`) [8]. | **Strong per-partition Raft** (`acks=all`, `RF=3`); Kafka-compatible C++ ultra-low `p99` [9]. | **Raft Quorum Queues**, but destructive consume (no replayable log); slows under deep burst backlogs [10]. |
| **Ops, License & Skills** | **Low prod** (MSK [11]) & **low local** (3× ARM64 `-Xmx256m`). **Apache 2.0** [8]; ubiquitous skills. | Low local RAM (`~300 MB`), medium prod (no native AWS MSK). **BSL 1.1 / RCL** limits [9]. | Medium Erlang ops; **MPL 2.0** [10]; weaker stream partitioning/replay tooling. |
| **Cost (Prod)** | **`$984/mo`** Amazon MSK (`3× kafka.m7g.xlarge` + 900 GB in `af-south-1`) **[Calculated]** [11]. | `~$650–$950/mo` self-hosted EC2 (or higher managed cloud) **[Assumed]**. | `~$600–$900/mo` Amazon MQ / EC2 **[Assumed]**. |

**Verdict:** **Kafka 3.9 KRaft / Amazon MSK** wins on Apache 2.0 licensing, native AWS `af-south-1` ops, and replayable partitioned logs. *(Aligned with M1 & ADR 0003: 3 local brokers replace an initial 2-broker sketch so `F2` keeps `2-of-3` quorum live.)*

## Decision 3: Stream Processing Framework
**Driver:** Per-event `SYN-*` & Annex B validation (quarantining single bad rows to **Reject Store** so 1 bad event never fails 499 valid siblings), clock-bounds check, idempotent upsert, `E6` field merge, and manual post-DB offset commit (`F3`).

| Criterion | **Custom Async Python (`confluent-kafka` + `psycopg3`)** *(Selected)* | **Apache Flink** *(Alternative 1)* | **Spark Structured Streaming** *(Alternative 2)* |
| :--- | :--- | :--- | :--- |
| **Consistency & Throughput** | Exact manual `commit()` **after** DB tx (Barrier #2, `F3` safe); `500–2,000 rec/s` per worker via micro-batches **[Assumed]**. | Chandy-Lamport checkpoints (still needs idempotent DB sink); `100k+/s` overkill for `815/s`. | Micro-batch checkpoints; higher alert latency; still requires idempotent DB sink. |
| **Ops, License, Skills & Cost** | **Very Low** (`~80 MB` RAM, shared Python stack); **Apache 2.0/MIT/LGPL-3**; **`$0` extra cluster** (runs on EKS pool). | **High** (JobManager/TaskManagers/RocksDB, `≥2–4 GB` RAM); Apache 2.0; steep Java/Scala; `+$500–$1,200/mo` **[Assumed]**. | **High** (Driver/Executors, `≥4 GB` RAM); Apache 2.0; JVM tuning; `+$600–$1,500/mo` **[Assumed]**. |

**Verdict:** **Custom Python Workers** cut `>$600/mo` and `>3 GB` laptop RAM while making Barrier #2 (`F3`) explicit and testable.

## Decision 4: Hot-Key Cache & Analytical Read Store
**Driver:** Serve 20,000 public users (`70%` hot summaries) + 500 analysts (`30%` facility) at `p95 ≤ 2 s` and `≤ 60 s` lag without slowing writes (Pilot #5, `E3`).

| Criterion | **Valkey 8 + SQL Views + S3 Parquet / Athena** *(Selected)* | **Memcached + Direct Operational DB** *(Alt 1)* | **Redis Enterprise + Apache Druid** *(Alt 2)* |
| :--- | :--- | :--- | :--- |
| **Consistency & Throughput** | Bounded `≤60 s` lag (`20 s` TTL + single-flight); Valkey `100k+ GET/s` (`≥95%` hit); serverless Athena [12], [13]. | Strong consistency on misses, but uncached queries **violate write isolation** (Pilot #5). | Sub-10s eventual OLAP (`10k+ qps`) — massive overkill for `25` analyst qps. |
| **Ops, License, Skills & Cost** | **Low** (ElastiCache Valkey + Athena); **BSD 3-Clause** [14] + Parquet; **`$449/mo`** (`$321` cache + `$128` S3/Athena) **[Calculated]** [12], [13]. | Medium (no replication); BSD; forces `2×` larger write DB (`+$2,000/mo`). | **Very High** (6 Druid roles); **Redis 8 RSALv2/SSPLv1/AGPLv3** [14]; `~$1,800–$3,000/mo` **[Assumed]**. |

**Verdict:** **Valkey 8 (BSD-3) + SQL Views + S3 Parquet/Athena** delivers `≥95%` cache offloading and serverless analytics under `$450/mo` with zero Redis license risk.

## Decision 5: Hosting & Orchestration Strategy
**Driver:** 3 physical AZs (no SPOF), `99.95%` ingest uptime, cross-region DR (`RPO ≤ 5 m, RTO ≤ 4 h`), budget `≤ $8,000/mo`, Uganda DPPA (2019), and `$0` local prototype.

| Criterion | **AWS `af-south-1` (EKS + Managed Services) + `eu-west-1` DR** *(Selected)* | **On-Premises Ministry Data Centre** *(Alt 1)* | **Fully Serverless (API GW + Lambda + DynamoDB)** *(Alt 2)* |
| :--- | :--- | :--- | :--- |
| **Resilience & Throughput** | Native **3-AZ** isolation + `eu-west-1` DR; Graviton3 + managed data tiers handle `1,164/s` + 20k users cleanly. | Rarely has 3 separate power/fibre AZs; peak 6× campaign hardware idles 85% of the year. | Multi-AZ, but DynamoDB lacks native dual-unique SQL (`2×` TransactWrite cost, 100-item cap); burst cold starts. |
| **Ops, Governance & Cost** | **Low–Medium** (Terraform + EKS rolling upgrades); South Africa POPIA adequacy (DPPA Sec. 19 [15]); **`$5,921/mo`** (`$6,810` w/ 15%) **[Calculated]**. | **Very High** bare-metal/UPS ops; simplest residency; high **`>$150k` CAPEX** **[Assumed]**. | Low ops, **high AWS lock-in**; cannot faithfully reproduce `F1–F6` locally in Docker; unpredictable burst cost. |

**Verdict:** **AWS `af-south-1` + `eu-west-1` Warm-Standby DR** provides genuine 3-AZ resilience, low regional latency (`~60–90 ms` **[Assumed]**), full Docker/ARM64 parity with the `$0` local prototype, and `$1,190/mo` headroom below `$8,000/mo`.
