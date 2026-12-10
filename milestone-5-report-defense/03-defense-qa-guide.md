# Milestone 5 — Panel Defense Q&A Preparation Guide (~6 Minutes, 5 Marks)

Practice answering each high-probability examiner question in your own words without notes or AI tools. Each question has a **30-second plain-language answer** (for clarity) and a **deeper technical answer** (for full marks).

---

### Q1. Where exactly is your acknowledgement durability point, and how does it guarantee RPO = 0 without violating p95 ≤ 500 ms?
- **30-second simple answer:** A clinic tablet only gets an "accepted" receipt once its batch is locked onto at least **two of our three separate Kafka conveyor belts** (`RF=3, min_insync=2`). We don't make the nurse wait for every database table and dashboard chart to update—so uploads stay super fast (~53 ms)—yet if any single server or zone dies right after the receipt, another copy already exists safely elsewhere.
- **Technical answer:** `ingest-api` uses `confluent-kafka` with `acks=all` and `enable.idempotence=True` against a 3-node Kafka KRaft / Amazon MSK cluster (`RF=3`, `min.insync.replicas=2`). A per-batch `threading.Event` blocks returning `HTTP 202` until every record in the batch receives broker ISR commit (Barrier #1). Downstream, `vacc-processor` disables auto-commit (`enable.auto.commit=False`) and commits offsets only after CockroachDB's `2-of-3` Raft `SERIALIZABLE` commit (Barrier #2). Proven empirically by **D1 (`20/20` post-ACK `SIGKILL` survival, `Lost=0`)** and **`E1` (`p95 = 52.92 ms`)**.

---

### Q2. Why didn't you claim "exactly-once" delivery or use `R + W > N` quorum math?
- **30-second simple answer:** Over unreliable rural mobile networks, messages *will* be sent twice when a tablet loses signal mid-upload. Instead of pretending duplicates never happen, we guarantee delivery "at least once" and make our database smart enough to ignore repeats safely. And because our database uses elected leaders rather than leaderless voting, `R + W > N` wouldn't accurately describe how it works.
- **Technical answer:** True end-to-end exactly-once across external offline HTTP clients is impossible without distributed 2PC across clinic tablets. Our honest semantic is **at-least-once delivery + idempotent processing** via `UNIQUE(record_id)` (UUID v4 + canonical `payload_hash`) and `UNIQUE(child_id, vaccine_code, dose_no)` (first-commit-wins, duplicates logged to `rejected_records`). Similarly, CockroachDB and Kafka KRaft use **leader-based Raft consensus / ISR logs** with monotonic terms and leader leases—not Dynamo-style sloppy leaderless quorums (`R+W>N`).

---

### Q3. Why did you choose `hash(child_id)` as the partition key instead of `district_id`?
- **30-second simple answer:** In Uganda (and Annex A), one huge district like Kampala (`D001`) sends 20% of all national records—37× more than an average rural district. Filing by district jams one cabinet while 149 others sit half-empty. Filing by hashed child ID spreads Kampala's records evenly across all servers AND keeps all of a child's doses in one place so double doses are caught instantly.
- **Technical answer:** `PRIMARY KEY (child_id, record_id) USING HASH WITH (bucket_count = 6)` in CockroachDB (and Kafka key `child_id`) eliminates the `20%` `D001` write hotspot (verified in `E1–E5`) while co-locating `children` and `vaccination_events` on the same Raft range. That makes `UNIQUE(child_id, vaccine_code, dose_no)` and concurrent field-level child profile merges (`E6: 100/100`) local single-shard ACID transactions without 2PC.

---

### Q4. How do you handle a drifted tablet clock without rejecting a clinic that was legitimately offline for 5 days?
- **30-second simple answer:** A clinic offline for 5 days has an old vaccination date, which is totally valid—so you can't just reject old dates. Instead, we check the tablet's *current clock at the exact moment it uploads* against our server's atomic clock. If its watch is 3 hours fast, we shift the dose timestamp back by 3 hours, keep the original for audit, and warn the tablet.
- **Technical answer:** Each batch envelope carries `device_send_ts` alongside per-record `device_ts`. The Ingestion API computes $\Delta_{\text{skew}} = \text{device\_send\_ts} - \text{ingested\_at\_server}$ (NTP UTC). If $|\Delta_{\text{skew}}| \le 300\text{ s}$, `clock_status = VALID`; otherwise `SKEW_ADJUSTED` sets `administered_at = min(device_ts − Δ_skew, ingested_at_server)`, preserves raw `device_ts`, and returns `server_utc`. Impossible dates (`> +24 h` future or pre-2000) quarantine to `rejected_records`. All system ordering and conflict tie-breaks strictly use `ingested_at_server`.

---

### Q5. Why did your optimization only cut peak `E2` lag by 11.6% while increasing DB CPU? Isn't that a failure?
- **30-second simple answer:** Actually, it was our most valuable engineering finding! Adding a second worker and batching queries did cut lag by 11.6% and made dashboards 10× fresher (`< 1 s`), *but* putting both workers in charge of updating the same 21 national summary rows caused them to bump into each other waiting for locks. That proved in real life why production should separate summary counting into its own background worker.
- **Technical answer:** Before optimization, `E2 step_3x` (`244.5/s`) saturated 1 worker at `~166 rec/s` (`max_lag = 23,600`). Batching `ANY(%s)` pre-fetches + bulk `executemany` + 2 consumers cut lag to `20,868` (`-11.6%`, `~175 rec/s`) and eliminated $O(N)$ `GROUP BY` table scans, while restoring all 3 Raft voters (`min_live_db_nodes = 3`). However, executing `INSERT ... ON CONFLICT DO UPDATE` on the same 21 rows of `mv_national_summary` inside parallel `SERIALIZABLE` write transactions triggered **hot-row write contention** and `40001` retries (DB CPU rose to `331%`). In production, decoupling summary aggregation into a single-writer async CDC/Kafka stream consumer eliminates this contention completely.

---

### Q6. Explain your `F5` network-partition finding and why your prototype upgraded from 2 to 3 Kafka brokers.
- **30-second simple answer:** Two big real-world lessons: First, a 2-broker Raft cluster stalls if you kill 1 broker (1 is not a majority of 2), so we upgraded our prototype to 3 Kafka KRaft brokers—which survived a 2-minute hard kill (`F2`) with zero failed uploads. Second, during `F5`, disconnecting a Docker database container dropped its DNS nickname on reconnect until we added `--alias db-1`—catching that in testing proved why real fault drills matter!
- **Technical answer:** Raft quorum requires $\lfloor N/2 \rfloor + 1$ nodes: for $N=2$, quorum is `2` (zero fault tolerance on writes); for $N=3$, quorum is `2` (`F2` tolerated with `RF=3, min.insync=2`, KRaft failover `10–20 s`, `0` HTTP errors). During `F5`, CockroachDB's `2-of-3` majority (`db-2 + db-3`) prevented split-brain and served `44,000` records (`0%` error, `Lost=0`), while `docker network connect` without `--alias db-1` prevented peer DNS resolution until fixed in scripts and recreated cleanly for our optimization run.

---

### Q7. Do your 10-minute tests prove 99.95% annual availability or production throughput?
- **30-second simple answer:** No—and we say so openly! A 10-minute test on one laptop can prove that failover works and zero records are lost, but 99.95% availability is a whole-year engineering target (`4.38 hours/year` max downtime) affected by human errors and regional outages, and one laptop doesn't have real cross-zone network delays.
- **Technical answer:** Short runs measure observed error rate (`0.000%` across `E1`, `E3`, `E4`, `E5`) and failover recovery (`8 s` detect, `29 s` failover, `5 s` rejoin — well within `30 min` RTO), NOT annual SLA compliance. Our `99.98%` series-parallel model explicitly warns about common-mode failures (bad deployments, TLS expiry, DNS bugs), and our scaling model explicitly accounts for single-host CPU contention bias and missing `2–5 ms` cross-AZ RTT.

---

### Q8. How did you justify CockroachDB licensing and AWS Cape Town hosting under Uganda's DPPA (2019)?
- **30-second simple answer:** Locally we pinned CockroachDB `v24.1` (and activated a 1-month Enterprise Trial via git-ignored `.env`) so offline exams never lock up, while in production managed CockroachDB Cloud Standard includes licensing and 3-AZ Raft inside our `$6,810/mo` budget (`$1,190` under `$8,000`). Hosting in AWS Cape Town gives the nearest 3-zone region to Uganda under South Africa's strong POPIA privacy law, satisfying DPPA Section 19 alongside PDPO registration and consent—with the clear caveat that formal Ministry legal sign-off is required.
- **Technical answer:** Self-hosted CockroachDB `v24.3+` CSL requires paid Enterprise licensing above `$10M` revenue and telemetry check-ins; managed Cloud Standard (`$2,377/mo` in `af-south-1`) solves licensing cleanly (with Apache 2.0 **YugabyteDB** documented as a license-free self-hosted fallback). Under Uganda's DPPA (2019), Sections 8 & 9 govern children's/health data, Section 19 governs cross-border transfers (adequate protection via POPIA/GDPR + consent), Section 20 mandates security safeguards (TLS 1.3, KMS AES-256, RBAC, `audit_read_log`), and Section 23 mandates immediate PDPO Form 7 breach notification.
