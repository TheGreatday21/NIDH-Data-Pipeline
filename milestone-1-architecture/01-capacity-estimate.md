# Milestone 1 — Capacity Estimate with Working Shown (Max 1 Page, 1 Mark)

> **Labels:** Every number is **[Assumed (Brief)]**, **[Assumed]**, or **[Calculated]** (decimal units: `1 KB = 10^3 B`, `1 GB = 10^9 B`). No **[Measured]** figures appear here; empirical benchmarks start in Milestone 4.

## 1. Write Traffic & Ingestion Bandwidth

| Stream / Scenario | Volume / Basis | Rate Calculation | Raw Payload Bandwidth | Design Target (70% util) |
| :--- | :--- | :--- | :--- | :--- |
| **Normal vaccinations** | 500k/day × 1 KB **[Assumed (Brief)]** | `500,000 / 86,400 = 5.79 rec/s` (≈ `6/s`) **[Calculated]** | `5.79 KB/s` (`46.3 kbps`) **[Calculated]** | `8.3 rec/s` **[Calculated]** |
| **Campaign daily total** | 6× normal = 3.0M/day (4×14 = 56 d/yr) **[Assumed (Brief)]** | `3,000,000 / 86,400 = 34.72 rec/s` avg **[Calculated]** | `34.72 KB/s` (`278 kbps`) **[Calculated]** | — |
| **Evening burst (30m avg)** | 2,240 tablets × 500 = `1.12M` (`1.1M` brief) **[Assumed (Brief)]** | `1,100,000 / 1,800 s = 611.1 rec/s` **[Calculated]** | `611.1 KB/s` (`4.89 Mbps`) **[Calculated]** | — |
| **Burst plateau (peak)** | Trapezoid: 5m ramp, 15m peak, 10m down **[Assumed (Brief)]** | `1,100,000 / 1,350 s = 814.8 ≈ 815 rec/s` **[Calculated]** | `815 KB/s` (`6.52 Mbps`; `8.48 Mbps` +30% TLS) | **`1,164 rec/s`** (`1.3× = 1,060/s`) **[Calculated]** |
| **Cold-chain sensors** | 3,200 × 1/min = 4.61M/day × 120 B **[Assumed (Brief)]** | `3,200 / 60 = 53.33 ≈ 53 rec/s` **[Calculated]** | `6.4 KB/s` (`51.2 kbps`; `~77 kbps` w/ framing) | **`76 rec/s`** **[Calculated]** |

$$\text{Effective peak seconds} = \tfrac{1}{2}(300\text{ s}) + 900\text{ s} + \tfrac{1}{2}(600\text{ s}) = 1,350\text{ s} \implies R_{\text{peak}} = \frac{1,100,000}{1,350\text{ s}} = 814.8 \approx 815\text{ rec/s}$$

- **HTTP Batch Rate & SMS [Calculated / Assumed]:** At 500 rec/batch (`500 KB`), `815 rec/s` = **`1.63 batch POSTs/s`** (`16.3/s` at 50 rec/batch); SMS/USSD trickle ≈ 2% normal (`~10k/day`, `~5 req/s` burst **[Assumed]**).

## 2. Year-1 & 5-Year Storage Sizing

- **Raw Annual Volume [Calculated]:** Vaccinations = `(309 × 500k) + (56 × 3M) = 322.5M rec/yr` = **`322.5 GB/yr`**; Sensors = `4.608M × 365 × 120 B` = **`201.8 GB/yr`**.

| Storage Tier | Logical Size (Year 1) | Replicated (`RF = 3`) | Retention & Growth Policy |
| :--- | :--- | :--- | :--- |
| **Operational DB (Vacc)** | `322.5 GB × 2.5` (index/WAL/MVCC **[Assumed]**) = **`806 GB`** | **`2.42 TB`** (`806 GB`/node) | 5-yr logical ≈ `4.03 TB` (`12.1 TB` RF=3); archive `>3 yr` to cold object store. |
| **Sensor Store (Hot 90d)** | `90 d × 0.553 GB × 2.0` index = **`100 GB`** | **`300 GB`** (`100 GB`/node) | Archive `>90 d` compressed (~4:1 → `~50 GB/yr` **[Calculated]**) in object store. |
| **Message Broker Buffer** | 7d campaign (`21 GB`) + 3d sensors (`1.7 GB`) = **`22.7 GB`** | **`68 GB`** (`140 GB` prov.) | Absorbs multi-day downstream outages or maintenance without data loss. |
| **Audit, DLQ & Views** | `+20%` of vacc logical **[Assumed]** = **`161 GB`** | **`484 GB`** | Statutory read audit log + compact pre-aggregated read views. |
| **Total Primary (Yr 1)** | **`~1.09 TB`** logical **[Calculated]** | **`~3.27 TB` used → `4.7 TB` prov.** | +30% disk headroom **[Assumed]** prevents Pilot #1; alerts at 70% / 85%. |

## 3. Read Surge, District Skew & Scaled Prototype (`k = 10` on M1 Pro 16 GB)

- **Read Surge [Calculated]:** `20,000` public users (`1 refresh/30 s` **[Assumed]**) → **`667 views/s` (`~1,334 API calls/s`)**; `500` analysts (`1 query/20 s`) → **`25 queries/s`**. Hot-key cache (`15–30 s` TTL, `≥ 95%` hit **[Assumed]**) cuts view reads to **`≤ 67 req/s`** (`~10` coalesced refreshes/s) + `25` analyst queries/s.
- **Hot District Skew [Calculated]:** Annex A routes **`20%`** of writes to `D001` (`~163 rec/s` peak vs. `~4.4 rec/s` mean across 149 others = **`37×` skew**); `hash(child_id)` eliminates this hotspot.

| Scale Divisor `k` | Fleet (Fac / Tab / Sens) | E1 Baseline (Vacc / Sens) | E2 Peak Plateau (1× / 2× / 3×) | E2 Burst Total | Fit on 16 GB M1 Pro |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`k = 10` (Default)** | `320` / `224` / `320` | `61.1/s` / `5.3/s` | `81.5/s` / `163/s` / `245/s` | `110,000` | Safe margin: 3 DB + 3 brokers + 2 API + workers + cache + monitoring **[Assumed]** |
| **`k = 5` (Stretch)** | `640` / `448` / `640` | `122.2/s` / `10.6/s` | `163/s` / `326/s` / `489/s` | `220,000` | Viable only if measured container RAM < 10 GB and CPU < 70% **[Assumed]** |

*Limits of Estimate:* Payload gzip compression (~3–5×), urban district skew, and engine write amplification are calibrated empirically in Milestone 4.
