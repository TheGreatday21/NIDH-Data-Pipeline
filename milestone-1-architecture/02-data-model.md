# Milestone 1 — Data Model (Max 1 Page)

> **Synthetic Data Mandate (Annex B):** Every identifier is wholly synthetic: `child_id` = `SYN-` + 10 digits (pool of `1,000,000` synthetic children), `facility_id` = `F0001`–`F3200` (scaled by `k`), `district_id` = `D001`–`D150`, `vaccine_code` ∈ `{BCG, OPV, PENTA, PCV, ROTA, IPV, MCV}`, `dose_no` ∈ `{1, 2, 3}`, plus synthetic `batch_no`, `device_id`, and `payload_padding` (~1 KB/record). No real patient, caregiver, facility, or Ministry data is stored.

---

## 1. Core Entities & Logical Schema (Aligned to Annex B)

### A. Operational Vaccination Domain (Critical, RPO = 0)

| Entity | Primary Key & Uniqueness Constraints | Key Columns (Annex B Fields in **Bold**) | Partition / Shard Key |
| :--- | :--- | :--- | :--- |
| **`children`** | PK: **`child_id`** (`SYN-[0-9]{10}`) | **`district_id`** (`D001`–`D150`), `home_facility_id` (`F0001`–`F3200`), `birth_year_month`, `sex`, `caregiver_contact_token` *(synthetic mock phone)*, `version` (int), `field_updated_at` (JSONB), `updated_at_server` (UTC) | `hash(child_id)` |
| **`vaccination_events`** | PK: `(child_id, record_id)`<br>UK1: **`(record_id)`** *(UUID v4 idempotency)*<br>UK2: **`(child_id, vaccine_code, dose_no)`** *(no duplicate dose)* | **`batch_no`**, **`device_id`**, **`facility_id`**, **`district_id`**, **`vaccine_code`** (`BCG`\|`OPV`\|`PENTA`\|`PCV`\|`ROTA`\|`IPV`\|`MCV`), **`dose_no`** (`1..3`), **`administered_at`** (ISO 8601 server-checked), **`device_ts`** (ISO 8601 raw device clock), `ingested_at_server` (UTC), `clock_skew_sec`, `clock_status`, `source_channel` (`TABLET_BATCH`\|`SMS_USSD`), `payload_hash`, **`payload_padding`** | `hash(child_id)` |
| **`ingestion_batches`** | PK: `batch_id` (UUID v4) | **`batch_no`**, **`device_id`**, **`facility_id`**, **`district_id`**, `device_send_ts` (ISO 8601), `received_at_server` (UTC), `record_count`, `ack_status` | `hash(batch_id)` |
| **`rejected_records`** *(DLQ / Conflict Store)* | PK: `reject_id` (UUID v4) | `batch_id`, **`record_id`**, **`child_id`**, `stream_type`, `reason_code` (`SCHEMA_INVALID`, `LOGICAL_DUPLICATE_DOSE`, `CONFLICT_DIFF_PAYLOAD`, `PROFILE_CONFLICT_SUPERSEDED`, `CLOCK_OUT_OF_BOUNDS`, `POISON_MSG`), `raw_payload`, `detected_at_server` | `hash(reject_id)` + monthly range |

### B. Isolated Cold-Chain Sensor Domain (High Volume, Lower Criticality)

| Entity | Primary Key | Key Columns (Annex B Fields in **Bold**) | Partition Key |
| :--- | :--- | :--- | :--- |
| **`sensor_readings`** | PK: `(sensor_id, ingested_at_server)` | **`sensor_id`**, **`facility_id`**, **`ts`** (ISO 8601 device time), **`temp_c`** (float, ~120 B payload), `ingested_at_server`, `breach_flag` (`<2.0°C` or `>8.0°C` **[Assumed]**) | `hash(sensor_id)` + daily/weekly range |
| **`cold_chain_alerts`** | PK: `alert_id` | **`sensor_id`**, **`facility_id`**, `district_id`, `breach_start_server`, `extreme_temp_c`, `state` (`OPEN`\|`RESOLVED`), `mock_sms_ref` | `hash(sensor_id)` |

### C. Access Control, Read Audit & Pre-Aggregated Read Path (CQRS Views)

| Entity | Primary Key | Purpose & Freshness |
| :--- | :--- | :--- |
| **`audit_read_log`** | PK: `audit_id` | Append-only audit trail (`actor_id`, `role` ∈ `{DISTRICT_OFFICER, NATIONAL_ANALYST, PUBLIC_VIEWER}`, `district_scope`, `endpoint`, `rows_returned`, `accessed_at_server`). |
| **`outbox_notifications`** | PK: `notif_id` | Caregiver reminders & cold-chain alerts drained by **Mock SMS Gateway** to file/log (never real SMS, per Annex B). |
| **`mv_district_daily_coverage`** | PK: `(district_id, report_date, vaccine_code, dose_no)` | Pre-aggregated dose counts & unique children per district; updated asynchronously within **`≤ 60 s`**; cached (`15–30 s` TTL) for hot summary queries (70% of E3 load). |
| **`mv_national_summary`** | PK: `(report_date, vaccine_code, dose_no)` | National totals + active cold-chain breaches; hot-key cached with single-flight refresh. |
| **`mv_facility_activity`** | PK: `(facility_id, report_date)` | Per-facility sync totals, last sync UTC, latest fridge `temp_c` (serves 30% E3 facility queries; RBAC-filtered by `district_id` for district officers). |

---

## 2. Partition Key & Hot-Key Justification (Pilot Failure #4 & Annex A 20% Skew)

- **Why `hash(child_id)` beats `district_id`:** Annex A injects a **`20%` single-district hot partition** (`~37×` heavier than average across `D001`–`D150` **[Calculated]**). Sharding operational tables by `district_id` saturates one node (Pilot Failure #4). Sharding `children` and `vaccination_events` by **`hash(child_id)`** spreads even the dominant district uniformly across all 3+ DB nodes.
- **Single-Shard ACID Invariants:** Co-locating `children` and `vaccination_events` by `hash(child_id)` enforces `UNIQUE (child_id, vaccine_code, dose_no)` and concurrent child profile merges inside **one shard** without distributed 2-phase commit (2PC). Global `record_id` uniqueness across distinct `child_id`s is verified in Milestone 2 via a global unique index or dedicated idempotency store.
- **Stream Partitioning:** The `vaccination-events` broker topic partitions by `hash(child_id)` (per-child ordering across ≥3 partitions); the isolated `sensor-readings` topic partitions by `hash(sensor_id)`.

---

## 3. Idempotency, Deduplication & Conflict Resolution (Annex C & E6)

1. **Technical Retry (same `record_id`):** Identical `payload_hash` → **idempotent no-op** (return success; `vaccination_events` retains 1 row → `lost = 0`, `duplicates = 0`). Different `payload_hash` → quarantine to `rejected_records` (`CONFLICT_DIFF_PAYLOAD`).
2. **Logical Duplicate Dose (new `record_id`, existing `(child_id, vaccine_code, dose_no)`):** **First-commit-wins**; unique constraint blocks duplicate insert and logs the incoming event to `rejected_records` (`LOGICAL_DUPLICATE_DOSE`) pointing to the original `record_id`.
3. **Concurrent Child Profile Edits (E6 ≥ 100 children, Pilot Failure #4):** **Field-level merge + server-time tie-break + audit log.** Disjoint clinic edits (e.g., phone vs. home facility) merge cleanly without overwriting each other. Same-field conflicts resolve deterministically by later **`ingested_at_server`** (tie-broken by lexicographically higher `record_id`), while writing the superseded value to `rejected_records` (`PROFILE_CONFLICT_SUPERSEDED`) so zero clinic edits disappear silently.

---

## 4. Clock Drift Handling (Pilot Failure #2)

- **Never trust `device_ts` for ordering or SLAs.** Each sync batch submits `device_send_ts` (tablet clock at upload time), and the Ingestion API stamps `ingested_at_server` (NTP-disciplined UTC).
- **Separating Offline Delay from Clock Drift:** Comparing $\Delta_{\text{skew}} = \text{device\_send\_ts} - \text{ingested\_at\_server}$ isolates true clock drift without falsely rejecting multi-day offline clinic records:
  - $|\Delta_{\text{skew}}| \le 300\text{ s}$ **[Assumed]**: `clock_status = VALID`; `administered_at = device_ts`.
  - $|\Delta_{\text{skew}}| > 300\text{ s}$: `clock_status = SKEW_ADJUSTED`; `administered_at = min(device_ts - \Delta_{\text{skew}}, ingested_at_server)`; raw `device_ts` preserved for audit; `server_utc` returned to tablet.
  - Impossible timestamps (>24 h future post-adjustment or pre-2000): quarantined to `rejected_records` (`CLOCK_OUT_OF_BOUNDS`).
