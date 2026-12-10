# Milestone 4 — 20-Minute Supervised Session Runbook (5 Marks, Days 8–9)

> **Exam Rule (Part C, Section C5):** AI tools may **NOT** be used during the supervised session or panel questioning. Practice this runbook beforehand so every command and explanation is second nature.

---

## Timeline Breakdown (20 Minutes Total)

| Minute | Activity | Exact Command (from `NIDH_DATA_PIPELINE/`) | What the Examiner Sees |
| :---: | :--- | :--- | :--- |
| **0:00–2:30** | **1. Clean Cold Start** | `cd milestone-3-prototype && bash stop.sh --wipe && bash start.sh` | Fresh self-signed TLS certs, 3 CockroachDB nodes (`RF=3`, `USING HASH(child_id)`), 3 Kafka KRaft brokers (`RF=3`, `min.insync=2`), Valkey, 2 Ingest APIs, Processors, Read API, Prometheus/Grafana all ready in ~20 s. |
| **2:30–5:30** | **2. 3-Minute Baseline (`E1` @ `k=10`)** | `cd ../milestone-4-experiments && python3 scripts/load_runner.py --mode e1 --k 10 --duration 180 --out-dir results/supervised_baseline` | Live `61.1 rec/s` vaccinations (`20%` hot `D001`) + `5.3/s` sensors visible in Grafana (`http://localhost:3000`) & CockroachDB UI (`http://localhost:8080`). |
| **5:30–11:00** | **3. Examiner Draws ONE Fault by Lot (`F1`–`F6`)** | Run background E1 load (`360 s`) + execute the exact drawn fault command below at `t = 60 s` (or examiner's cue), observe recovery! | Live failover, metric reaction in Grafana/CockroachDB, clean recovery within seconds (`<< 30 min` RTO). |
| **11:00–14:00** | **4. Drain & Annex C Reconciliation** | `python3 ../milestone-3-prototype/scripts/reconcile.py --log-dir results/supervised_fault --global-phantom-check` | Proves `final_kafka_lag = 0`, **`Lost = 0`**, **`Phantom = 0`**, **`Logical duplicates = 0`**. |
| **14:00–20:00** | **5. Live Q&A on Results & Design** | Walk examiner through Barrier #1, Barrier #2, `hash(child_id)`, and measured scaling model. | Clear, concise defense without scripts or AI tools. |

---

## Exact Commands for Every Annex A Fault (`F1`–`F6`)

Start steady load first in Terminal 1:
```bash
cd milestone-4-experiments
python3 scripts/load_runner.py --mode e1 --k 10 --duration 300 --out-dir results/supervised_fault
```

Then execute **ONLY** the fault drawn by lot in Terminal 2:

| Drawn Fault | Inject Command | Hold / Observe | Recovery Command | Expected System Behavior |
| :---: | :--- | :---: | :--- | :--- |
| **`F1` — Hard-stop 1 DB node** | `docker kill nidh-db-1` | Wait `60–120 s`; show `db-2` & `db-3` live on `http://localhost:8081` | `docker start nidh-db-1` | Ingest stays `202` (decoupled via Kafka); DB keeps `2-of-3` Raft majority; processor auto-fails over; `Lost = 0`. |
| **`F2` — Hard-stop 1 broker node** | `docker kill nidh-broker-1` | Wait `60–120 s`; watch Grafana ingest throughput stay steady! | `docker start nidh-broker-1` | `broker-2` + `broker-3` hold KRaft quorum (`2/3`) & `min.insync=2`; Barrier #1 keeps acknowledging with `RPO = 0`. |
| **`F3` — Kill processor mid-batch** | `docker kill nidh-vacc-processor` | Wait `30 s`; watch Kafka lag rise on Grafana while ingest stays unaffected! | `docker start nidh-vacc-processor` | Uncommitted Kafka offsets replay cleanly on restart; idempotency prevents duplicates (`Lost = 0, Duplicates = 0`). |
| **`F4` — 500 ms delay + 5% packet loss (proc → DB, 2 min)** | `docker run --rm --net=container:nidh-vacc-processor --cap-add=NET_ADMIN alpine sh -c "apk add -q iproute2 && tc qdisc add dev eth0 root netem delay 500ms loss 5%"` | Observe 2 min: Kafka lag builds while ingest stays `< 500 ms`! | `docker run --rm --net=container:nidh-vacc-processor --cap-add=NET_ADMIN alpine sh -c "apk add -q iproute2 && tc qdisc del dev eth0 root"` | Decoupled broker absorbs DB slowness without slowing clinic ACKs; lag drains to `0` after rule removal. |
| **`F5` — Network-partition 1 DB node (2 min)** | `docker network disconnect nidh-net nidh-db-1` | Observe 2 min: isolated `db-1` fences writes (zero split-brain!); `db-2 + db-3` continue! | `docker network connect --alias db-1 nidh-net nidh-db-1` | Majority `2-of-3` Raft serves all traffic; isolated minority cannot commit; heals cleanly via Raft log catch-up. |
| **`F6` — Restart ingestion API during burst** | `docker restart nidh-ingest-1` | Watch Nginx route traffic to `nidh-ingest-2` with zero/minimal retries! | *(Auto-restarted)* | Stateless replica `nidh-ingest-2` absorbs traffic; tablet exponential backoff retries any single in-flight drop safely. |

---

## Practice Drill Command (Run Once Before Day 8!)

```bash
cd milestone-4-experiments
bash scripts/run_supervised_drill.sh
```
*(Draws one random fault from `F1/F2/F3/F5/F6`, runs a 3-minute baseline + fault + recovery + Annex C reconciliation so you can rehearse the exact 20-minute timing!)*
