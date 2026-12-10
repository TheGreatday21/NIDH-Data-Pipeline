-- NIDH Operational & Read-Path Schema (CockroachDB v24.1 — 3-Node Raft Consensus)
-- Consistency: SERIALIZABLE isolation (default), RF=3 (2-of-3 Raft majority write quorum).
-- Partitioning: Hash-sharded primary keys on child_id (defeats Annex A 20% single-district skew).
-- Synthetic Data Mandate (Annex B): All child_id values must match ^SYN-[0-9]{10}$.

CREATE DATABASE IF NOT EXISTS nidh;
USE nidh;

-- Explicitly declare RF=3 across the 3-node cluster (majority quorum = 2 of 3)
ALTER DATABASE nidh CONFIGURE ZONE USING num_replicas = 3;

-- 1. Child Registry (Demographics + Per-Field Merge Metadata for E6 Conflict Resolution)
CREATE TABLE IF NOT EXISTS children (
    child_id                 STRING NOT NULL,
    district_id              STRING NOT NULL,
    home_facility_id         STRING NOT NULL,
    birth_year_month         STRING NOT NULL DEFAULT '2024-01',
    sex                      STRING NOT NULL DEFAULT 'U',
    caregiver_contact_token  STRING NOT NULL DEFAULT 'SYN-PHONE-0000',
    version                  INT NOT NULL DEFAULT 1,
    field_updated_at         JSONB NOT NULL DEFAULT '{}'::JSONB,
    updated_by_record_id     UUID,
    updated_at_server        TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (child_id) USING HASH WITH (bucket_count = 6),
    CONSTRAINT chk_child_syn CHECK (child_id LIKE 'SYN-%')
);

-- 2. Vaccination Events (Append-Only Immunisation Ledger)
--    Hash-sharded by child_id: co-locates all doses of a child and eliminates D001 write hotspot.
--    UK1: record_id (UUID v4 technical idempotency key)
--    UK2: (child_id, vaccine_code, dose_no) (logical clinical no-duplicate-dose invariant)
CREATE TABLE IF NOT EXISTS vaccination_events (
    child_id                 STRING NOT NULL,
    record_id                UUID NOT NULL,
    batch_no                 STRING NOT NULL,
    device_id                STRING NOT NULL,
    facility_id              STRING NOT NULL,
    district_id              STRING NOT NULL,
    vaccine_code             STRING NOT NULL,
    dose_no                  INT2 NOT NULL,
    administered_at          TIMESTAMPTZ NOT NULL,
    device_ts                TIMESTAMPTZ NOT NULL,
    ingested_at_server       TIMESTAMPTZ NOT NULL DEFAULT now(),
    clock_skew_sec           FLOAT8 NOT NULL DEFAULT 0,
    clock_status             STRING NOT NULL DEFAULT 'VALID',
    source_channel           STRING NOT NULL DEFAULT 'TABLET_BATCH',
    payload_hash             STRING NOT NULL,
    payload_padding          STRING NOT NULL DEFAULT '',
    PRIMARY KEY (child_id, record_id) USING HASH WITH (bucket_count = 6),
    UNIQUE INDEX idx_vacc_record_id (record_id),
    UNIQUE INDEX idx_vacc_logical_dose (child_id, vaccine_code, dose_no),
    INDEX idx_vacc_district_date (district_id, ingested_at_server DESC),
    INDEX idx_vacc_facility_date (facility_id, ingested_at_server DESC),
    CONSTRAINT chk_vacc_syn CHECK (child_id LIKE 'SYN-%'),
    CONSTRAINT chk_dose_range CHECK (dose_no BETWEEN 1 AND 3),
    CONSTRAINT chk_vaccine_enum CHECK (vaccine_code IN ('BCG', 'OPV', 'PENTA', 'PCV', 'ROTA', 'IPV', 'MCV'))
);

-- 3. Ingestion Batch Audit Tracking
CREATE TABLE IF NOT EXISTS ingestion_batches (
    batch_no                 STRING NOT NULL,
    device_id                STRING NOT NULL,
    facility_id              STRING NOT NULL,
    district_id              STRING NOT NULL,
    device_send_ts           TIMESTAMPTZ NOT NULL,
    received_at_server       TIMESTAMPTZ NOT NULL DEFAULT now(),
    record_count             INT NOT NULL,
    ack_status               STRING NOT NULL DEFAULT 'PROCESSED',
    PRIMARY KEY (batch_no) USING HASH WITH (bucket_count = 6)
);

-- 4. Reject / Dead-Letter & Conflict Audit Store
CREATE TABLE IF NOT EXISTS rejected_records (
    reject_id                UUID NOT NULL DEFAULT gen_random_uuid(),
    batch_no                 STRING,
    record_id                STRING,
    child_id                 STRING,
    stream_type              STRING NOT NULL DEFAULT 'VACCINATION',
    reason_code              STRING NOT NULL,
    detail                   STRING,
    raw_payload              JSONB,
    detected_at_server       TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (reject_id) USING HASH WITH (bucket_count = 6),
    INDEX idx_reject_detected (detected_at_server DESC),
    INDEX idx_reject_reason (reason_code, detected_at_server DESC)
);

-- 5. Isolated Cold-Chain Sensor Readings (High-Volume Time-Series)
CREATE TABLE IF NOT EXISTS sensor_readings (
    sensor_id                STRING NOT NULL,
    ingested_at_server       TIMESTAMPTZ NOT NULL DEFAULT now(),
    facility_id              STRING NOT NULL,
    district_id              STRING NOT NULL DEFAULT 'UNKNOWN',
    device_ts                TIMESTAMPTZ NOT NULL,
    temp_c                   FLOAT8 NOT NULL,
    breach_flag              BOOL NOT NULL DEFAULT FALSE,
    PRIMARY KEY (sensor_id, ingested_at_server DESC) USING HASH WITH (bucket_count = 6),
    INDEX idx_sensor_facility (facility_id, ingested_at_server DESC)
);

-- 6. Deduplicated Cold-Chain Breach Alerts
CREATE TABLE IF NOT EXISTS cold_chain_alerts (
    alert_id                 UUID NOT NULL DEFAULT gen_random_uuid(),
    sensor_id                STRING NOT NULL,
    facility_id              STRING NOT NULL,
    district_id              STRING NOT NULL DEFAULT 'UNKNOWN',
    breach_start_server      TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen_server         TIMESTAMPTZ NOT NULL DEFAULT now(),
    extreme_temp_c           FLOAT8 NOT NULL,
    state                    STRING NOT NULL DEFAULT 'OPEN',
    mock_sms_ref             STRING,
    PRIMARY KEY (alert_id),
    INDEX idx_alerts_sensor_state (sensor_id, state)
);

-- 7. Outbox Notifications (Mock SMS Caregiver Reminders & Cold-Chain Alerts)
CREATE TABLE IF NOT EXISTS outbox_notifications (
    notif_id                 UUID NOT NULL DEFAULT gen_random_uuid(),
    alert_type               STRING NOT NULL,
    target_ref               STRING NOT NULL,
    facility_id              STRING NOT NULL,
    district_id              STRING NOT NULL,
    message_text             STRING NOT NULL,
    created_at_server        TIMESTAMPTZ NOT NULL DEFAULT now(),
    delivery_status          STRING NOT NULL DEFAULT 'LOGGED_MOCK',
    PRIMARY KEY (notif_id)
);

-- 8. Mandatory Read Audit Log (Annex B & Uganda DPPA 2019 Section 20/23)
CREATE TABLE IF NOT EXISTS audit_read_log (
    audit_id                 UUID NOT NULL DEFAULT gen_random_uuid(),
    actor_id                 STRING NOT NULL,
    role                     STRING NOT NULL,
    district_scope           STRING,
    endpoint                 STRING NOT NULL,
    rows_returned            INT NOT NULL DEFAULT 0,
    accessed_at_server       TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (audit_id),
    INDEX idx_audit_time (accessed_at_server DESC)
);

-- 9. CQRS Pre-Aggregated Read Views (updated incrementally per micro-batch in vacc_processor)
CREATE TABLE IF NOT EXISTS mv_national_summary (
    vaccine_code             STRING NOT NULL,
    dose_no                  INT2 NOT NULL,
    total_doses              INT8 NOT NULL DEFAULT 0,
    unique_children          INT8 NOT NULL DEFAULT 0,
    districts_reporting      INT8 NOT NULL DEFAULT 0,
    active_cold_breaches     INT8 NOT NULL DEFAULT 0,
    updated_at_server        TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (vaccine_code, dose_no)
);

CREATE TABLE IF NOT EXISTS mv_district_daily_coverage (
    district_id              STRING NOT NULL,
    vaccine_code             STRING NOT NULL,
    dose_no                  INT2 NOT NULL,
    dose_count               INT8 NOT NULL DEFAULT 0,
    unique_children          INT8 NOT NULL DEFAULT 0,
    updated_at_server        TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (district_id, vaccine_code, dose_no)
);

CREATE TABLE IF NOT EXISTS mv_facility_activity (
    facility_id              STRING NOT NULL,
    district_id              STRING NOT NULL,
    records_synced           INT8 NOT NULL DEFAULT 0,
    last_sync_at             TIMESTAMPTZ,
    updated_at_server        TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (facility_id),
    INDEX idx_mv_fac_district (district_id, facility_id)
);
