# Milestone 1 — Capacity Estimate (Max 1 Page)

> **Labeling Legend:** Every figure below is labeled **[Assumed (Brief)]** (given in the project brief), **[Assumed]** (explicit engineering assumption), or **[Calculated]** (derived mathematically). No values are **[Measured]** yet; measurements will be captured in Milestone 4. Decimal units (`1 KB = 1,000 B`, `1 MB = 10^6 B`, `1 GB = 10^9 B`) are used for network/storage sizing.

---

## 1. Write Traffic & Ingestion Bandwidth

| Stream / Scenario | Volume / Basis | Rate | Raw Payload Bandwidth | Design Target (+30% Headroom) |
| :--- | :--- | :--- | :--- | :--- |
| **Normal vaccinations** | 500,000 rec/day × 1 KB **[Assumed (Brief)]** | `500,000 / 86,400 = 5.79 rec/s` (≈ `6/s`) **[Calculated]** | `5.79 KB/s` (`46.3 kbps`) **[Calculated]** | `8.3 rec/s` **[Calculated]** |
| **Campaign daily total** | 6× normal = 3,000,000 rec/day **[Calculated]** (4 × 14 days = 56 days/yr **[Assumed (Brief)]**) | `34.72 rec/s` 24-hr avg **[Calculated]** | `34.72 KB/s` (`278 kbps`) **[Calculated]** | — |
| **Evening burst (30-min avg)** | 2,240 tablets × 500 rec = `1,120,000` rec **[Calculated]** (brief rounds to `1,100,000` **[Assumed (Brief)]**) | `1,100,000 / 1,800 s = 611.1 rec/s` (`622.2/s` unrounded) **[Calculated]** | `611.1 KB/s` (`4.89 Mbps`) **[Calculated]** | — |
| **Evening burst plateau (peak)** | Trapezoid: 5 min ramp-up, 15 min peak, 10 min ramp-down **[Assumed (Brief)]** | `1,100,000 / 1,350 s = 814.8` ≈ **`815 rec/s`** (`830/s` unrounded) **[Calculated]** | `815 KB/s` (`6.52 Mbps`); `8.48 Mbps` w/ 30% HTTP/TLS overhead **[Assumed]** | **`1,164 rec/s`** (sizing at 70% max util; `1.3× = 1,060/s`) **[Calculated]** |
| **Cold-chain sensors (isolated)** | 3,200 sensors × 1/min = 4,608,000/day × 120 B **[Assumed (Brief)]** | `3,200 / 60 = 53.33` ≈ **`53/s`** **[Calculated]** | `6.4 KB/s` (`51.2 kbps`); `~77 kbps` w/ 50% framing **[Assumed]** | **`76 rec/s`** (at 70% util) **[Calculated]** |

**Burst Plateau Derivation (Trapezoid Area):**
$$\text{Effective peak seconds} = \tfrac{1}{2}(300\text{ s}) + 900\text{ s} + \tfrac{1}{2}(600\text{ s}) = 1,350\text{ s} \implies R_{\text{peak}} = \frac{1,100,000}{1,350\text{ s}} = 814.8 \approx 815\text{ rec/s}$$

**Batch Request Rate at Peak:** At 500 records/batch (`500 KB/batch`) **[Assumed (Brief)]**, `815 rec/s` equals **`1.63 batch HTTP POSTs/s`** **[Calculated]** (or `16.3 req/s` if clinics sync smaller 50-record batches **[Assumed]**). SMS/USSD trickle is modeled at 2% of normal volume (`~10,000/day`, burst `~5 req/s`) **[Assumed]**.

---

## 2. Storage Sizing (Year 1 & 5-Year Horizon)

- **Annual Vaccination Records:** `(309 normal days × 500,000) + (56 campaign days × 3,000,000) = 154.5M + 168.0M = 322.5M rec/yr` = **`322.5 GB/yr` raw** **[Calculated]**.
- **Annual Sensor Readings:** `4,608,000 × 365 = 1.682B readings/yr × 120 B` = **`201.8 GB/yr` raw** **[Calculated]**.

| Storage Tier | Logical Size (Year 1) | Replicated Footprint (`RF = 3` **[Assumed]**) | Retention & Archiving Assumption |
| :--- | :--- | :--- | :--- |
| **Operational DB — Vaccinations** | `322.5 GB × 2.5` (indexes, WAL, MVCC **[Assumed]**) = **`806 GB`** **[Calculated]** | **`2.42 TB`** (`806 GB`/replica) **[Calculated]** | Online in operational DB; 5-yr logical ≈ `4.03 TB` (`12.1 TB` at RF=3) **[Calculated]**; archive >3 yr old events to cold object store. |
| **Operational / TS Store — Hot Sensors** | `90 days × 0.553 GB × 2.0` index **[Assumed]** = **`100 GB`** **[Calculated]** | **`300 GB`** (`100 GB`/replica) **[Calculated]** | Keep 90 days hot; archive older readings compressed (~4:1 → `~50 GB/yr`) **[Assumed]** in object storage. |
| **Message Broker (Stream Buffer)** | 7-day campaign peak (`21 GB`) + 3-day sensors (`1.7 GB`) **[Assumed]** = **`22.7 GB`** **[Calculated]** | **`68 GB`** (`~140 GB` provisioned w/ headroom) **[Calculated]** | Absorbs multi-day downstream outages or maintenance without back-pressure loss. |
| **Audit Log, DLQ & Read Views** | `+20%` of vaccination logical **[Assumed]** = **`161 GB`** **[Calculated]** | **`484 GB`** **[Calculated]** | Read audit log retained per statutory privacy policy; views compact/pre-aggregated. |
| **Total Primary Provisioned (Yr 1)** | **`~1.09 TB`** logical **[Calculated]** | **`~3.27 TB`** used → **`~4.7 TB` provisioned** (+30% disk headroom **[Assumed]**) **[Calculated]** | Prevents Pilot Failure #1 (disk-full crash); automated alerts at 70% & 85% utilization. |

---

## 3. Read Surge Sizing

- **Public Dashboard (20,000 concurrent users **[Assumed (Brief)]**):** Assuming 1 refresh/filter per user every `30 s` **[Assumed]** → **`667 page views/s`** (`~1,334 API calls/s` at 2 widgets/view **[Assumed]**) **[Calculated]**.
- **Analysts (500 concurrent users **[Assumed (Brief)]**):** Assuming 1 complex slice/dice query every `20 s` **[Assumed]** → **`25 analytical queries/s`** **[Calculated]**.
- **Hot-Key Cache Impact:** National + `150` district summaries (`D001`–`D150` **[Assumed (Brief/Annex B)]**) refresh every `15–30 s` (inside the `60 s` freshness SLA **[Assumed (Brief)]**). At `≥ 95%` cache hit rate **[Assumed]**, database read-replica/view load drops to **`≤ 67 summary req/s`** (or **`~10 coalesced background refreshes/s`** with single-flight locking) + **`25 analyst queries/s`** **[Calculated]**.
- **District Write Skew (Annex A Hot Partition):** Annex A models **`20%` of all vaccination records targeting a single dominant district** (`~163 rec/s` at national burst plateau **[Calculated]** vs. `~4.4 rec/s` mean for the remaining 149 districts **[Calculated]** — a **`37×` skew ratio** **[Calculated]**). Sharding by `hash(child_id)` instead of `district_id` eliminates this write hotspot completely.

---

## 4. Scaled Prototype Preview (MacBook Pro M1 Pro, 16 GB RAM)

Using the Annex A scale divisor $k \in \{20, 10, 5, 2, 1\}$ (Annex A default: **`k = 10`** **[Assumed (Brief)]**), our baseline prototype target is **`k = 10`** (`320` facilities/sensors, `224` tablets, batch size up to `500` records; `k = 5` stretch option shown for comparison):

| Scale Divisor `k` | Simulated Fleet (Fac / Tablets / Sensors) | E1 Baseline (Vacc / Sensor) | E2 Peak Plateau (1× / 2× / 3×) | E2 Burst Total Records | Target Fit on 16 GB M1 Pro |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`k = 10` (Annex A Default)** | `320` / `224` / `320` **[Calculated]** | `61.1/s` (`~61/s`) / `5.3/s` (`~5/s`) **[Calculated]** | `81.5/s` (`~82/s`) / `163/s` / `245/s` **[Calculated]** | `110,000` **[Calculated]** | Safe margin for 3 DB nodes + 2 brokers + API + processor + cache + monitoring in Docker **[Assumed]** |
| **`k = 5` (Stretch Option)** | `640` / `448` / `640` **[Calculated]** | `122.2/s` / `10.6/s` **[Calculated]** | `163/s` / `326/s` / `489/s` **[Calculated]** | `220,000` **[Calculated]** | Viable if measured container RAM < 10 GB and CPU < 70% at baseline **[Assumed]** |

**Limits of Estimate:** Payload compression (gzip reduces JSON ~3–5×), urban district skew (Kampala/Wakiso > 5× mean district load), and exact DB engine write amplification are not yet measured and will be refined with Milestone 4 benchmarks.
