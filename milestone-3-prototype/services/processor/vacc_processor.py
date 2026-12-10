"""Composition root and CockroachDB/Kafka adapters for the Vaccination Batch processor."""

import os
import threading
import time
from typing import Any, Callable, Dict, Optional, Sequence, Tuple

from confluent_kafka import Consumer, KafkaError
from prometheus_client import Counter, Gauge, Histogram, start_http_server
import psycopg
from psycopg.errors import OperationalError, SerializationFailure, UniqueViolation

from nidh_contract import DEFAULT_CRDB_DSN, DEFAULT_KAFKA_BOOTSTRAP, DEFAULT_VACC_TOPIC
from nidh_contract.vaccination import CLOCK_SKEW_TOLERANCE_SEC
from vacc_engine import VaccinationBatchEngine, VaccMutations, VaccSnapshot
from worker_runtime import (
    BatchOutcome,
    CockroachTxRunner,
    KafkaBatchConsumer,
    LockedJsonlSink,
    StreamWorkerConfig,
    StreamWorkerRuntime,
    install_shutdown_flag,
    update_kafka_lag,
)

KAFKA_BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP_SERVERS", DEFAULT_KAFKA_BOOTSTRAP)
VACC_TOPIC = os.getenv("KAFKA_VACC_TOPIC", DEFAULT_VACC_TOPIC)
CRDB_DSN = os.getenv("CRDB_DSN", DEFAULT_CRDB_DSN)
SKEW_TOLERANCE = float(os.getenv("CLOCK_SKEW_TOLERANCE_SEC", str(CLOCK_SKEW_TOLERANCE_SEC)))
MOCK_SMS_LOG = os.getenv("MOCK_SMS_LOG", "/var/log/nidh/mock_sms.log")
POISON_BATCH_LOG = os.getenv("POISON_BATCH_LOG", os.path.join(os.path.dirname(MOCK_SMS_LOG), "poison_batches.log"))
METRICS_PORT = int(os.getenv("METRICS_PORT", "9101"))
MICRO_BATCH_SIZE = int(os.getenv("MICRO_BATCH_SIZE", "200"))

PROCESSED_OK = Counter("nidh_processor_committed_total", "Vaccination events committed to CockroachDB")
REPLAYS_TOTAL = Counter("nidh_processor_idempotent_replays_total", "Idempotent record_id replays skipped")
REJECTED_TOTAL = Counter("nidh_processor_rejected_total", "Events routed to rejected_records (DLQ)", ["reason"])
PROFILE_MERGES_TOTAL = Counter("nidh_processor_profile_merges_total", "Child profile merges applied", ["outcome"])
POISON_BATCHES_TOTAL = Counter("nidh_processor_poison_batches_total", "Batches quarantined after unrecoverable errors")
BATCH_COMMIT_LATENCY = Histogram("nidh_processor_db_commit_seconds", "Micro-batch DB commit duration (s)")
KAFKA_PARTITION_LAG = Gauge("nidh_kafka_consumer_lag", "Kafka consumer lag per partition", ["topic", "partition"])
KAFKA_TOTAL_LAG = Gauge("nidh_kafka_total_lag", "Total Kafka consumer lag", ["topic"])
VIEW_REFRESH_AGE = Gauge("nidh_view_refresh_age_seconds", "Seconds since last Coverage View update")


class CockroachVaccBatchStore:
    def __init__(self, cur: psycopg.Cursor) -> None:
        self._cur = cur

    def load_snapshot(self, record_ids: Sequence[str], child_ids: Sequence[str]) -> VaccSnapshot:
        existing_rids: Dict[str, str] = {}
        existing_doses: Dict[Tuple[str, str, int], str] = {}
        children_state: Dict[str, Dict[str, Any]] = {}

        self._cur.execute(
            "SELECT record_id::STRING, payload_hash FROM vaccination_events WHERE record_id = ANY(%s::UUID[])",
            (list(record_ids),),
        )
        for rid, ph in self._cur.fetchall():
            existing_rids[rid.lower()] = ph

        self._cur.execute(
            "SELECT child_id, vaccine_code, dose_no, record_id::STRING FROM vaccination_events WHERE child_id = ANY(%s::STRING[])",
            (list(child_ids),),
        )
        for cid, vc, dno, rid in self._cur.fetchall():
            existing_doses[(cid, vc, int(dno))] = rid.lower()

        self._cur.execute(
            """
            SELECT child_id, district_id, home_facility_id, birth_year_month, sex,
                   caregiver_contact_token, version, field_updated_at
            FROM children WHERE child_id = ANY(%s::STRING[]) FOR UPDATE
            """,
            (list(child_ids),),
        )
        for row in self._cur.fetchall():
            children_state[row[0]] = {
                "district_id": row[1],
                "home_facility_id": row[2],
                "birth_year_month": row[3],
                "sex": row[4],
                "caregiver_contact_token": row[5],
                "version": int(row[6]),
                "field_updated_at": dict(row[7] or {}),
                "updated_by_record_id": None,
                "updated_at_server": None,
            }
        return VaccSnapshot(existing_rids=existing_rids, existing_doses=existing_doses, children_state=children_state)

    def commit_mutations(self, mutations: VaccMutations) -> None:
        if mutations.new_children:
            self._cur.executemany(
                """
                INSERT INTO children (
                    child_id, district_id, home_facility_id, birth_year_month, sex,
                    caregiver_contact_token, version, field_updated_at, updated_by_record_id, updated_at_server
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s::JSONB, %s, %s)
                ON CONFLICT (child_id) DO NOTHING
                """,
                mutations.new_children,
            )
        if mutations.upd_children:
            self._cur.executemany(
                """
                UPDATE children
                SET district_id = %s, home_facility_id = %s, birth_year_month = %s, sex = %s,
                    caregiver_contact_token = %s, version = %s, field_updated_at = %s::JSONB,
                    updated_by_record_id = %s, updated_at_server = %s
                WHERE child_id = %s
                """,
                mutations.upd_children,
            )
        if mutations.new_vacc_rows:
            self._cur.executemany(
                """
                INSERT INTO vaccination_events (
                    child_id, record_id, batch_no, device_id, facility_id, district_id,
                    vaccine_code, dose_no, administered_at, device_ts, ingested_at_server,
                    clock_skew_sec, clock_status, source_channel, payload_hash, payload_padding
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                mutations.new_vacc_rows,
            )
        if mutations.batch_rows:
            self._cur.executemany(
                """
                INSERT INTO ingestion_batches (batch_no, device_id, facility_id, district_id, device_send_ts, received_at_server, record_count)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (batch_no) DO NOTHING
                """,
                mutations.batch_rows,
            )
        if mutations.reject_rows:
            self._cur.executemany(
                """
                INSERT INTO rejected_records (batch_no, record_id, child_id, stream_type, reason_code, detail, raw_payload)
                VALUES (%s, %s, %s, 'VACCINATION', %s, %s, %s::JSONB)
                """,
                mutations.reject_rows,
            )
        if mutations.outbox_rows:
            self._cur.executemany(
                """
                INSERT INTO outbox_notifications (alert_type, target_ref, facility_id, district_id, message_text)
                VALUES (%s, %s, %s, %s, %s)
                """,
                mutations.outbox_rows,
            )
        if mutations.delta_nat:
            self._cur.executemany(
                """
                INSERT INTO mv_national_summary (vaccine_code, dose_no, total_doses, unique_children, districts_reporting, active_cold_breaches, updated_at_server)
                VALUES (%s, %s, %s, %s, 1, 0, now())
                ON CONFLICT (vaccine_code, dose_no) DO UPDATE
                SET total_doses = mv_national_summary.total_doses + EXCLUDED.total_doses,
                    unique_children = mv_national_summary.unique_children + EXCLUDED.unique_children,
                    updated_at_server = now()
                """,
                mutations.delta_nat,
            )
        if mutations.delta_dist:
            self._cur.executemany(
                """
                INSERT INTO mv_district_daily_coverage (district_id, vaccine_code, dose_no, dose_count, unique_children, updated_at_server)
                VALUES (%s, %s, %s, %s, %s, now())
                ON CONFLICT (district_id, vaccine_code, dose_no) DO UPDATE
                SET dose_count = mv_district_daily_coverage.dose_count + EXCLUDED.dose_count,
                    unique_children = mv_district_daily_coverage.unique_children + EXCLUDED.unique_children,
                    updated_at_server = now()
                """,
                mutations.delta_dist,
            )
        if mutations.delta_fac:
            self._cur.executemany(
                """
                INSERT INTO mv_facility_activity (facility_id, district_id, records_synced, last_sync_at, updated_at_server)
                VALUES (%s, %s, %s, %s, now())
                ON CONFLICT (facility_id) DO UPDATE
                SET records_synced = mv_facility_activity.records_synced + EXCLUDED.records_synced,
                    last_sync_at = GREATEST(mv_facility_activity.last_sync_at, EXCLUDED.last_sync_at),
                    updated_at_server = now()
                """,
                mutations.delta_fac,
            )


def _apply_metrics(outcome: BatchOutcome) -> None:
    if outcome.commit_seconds > 0:
        BATCH_COMMIT_LATENCY.observe(outcome.commit_seconds)
        VIEW_REFRESH_AGE.set(0.0)
    for (name, labels), count in outcome.counters.items():
        label_map = dict(labels)
        if name == "committed":
            PROCESSED_OK.inc(count)
        elif name == "replays":
            REPLAYS_TOTAL.inc(count)
        elif name == "rejected":
            REJECTED_TOTAL.labels(**label_map).inc(count)
        elif name == "profile_merges":
            PROFILE_MERGES_TOTAL.labels(**label_map).inc(count)
        elif name == "poison_batches":
            POISON_BATCHES_TOTAL.inc(count)


def _summary_counter_sync_loop(is_running: Callable[[], bool]) -> None:
    conn: Optional[psycopg.Connection] = None
    while is_running():
        try:
            if conn is None or conn.closed:
                conn = psycopg.connect(CRDB_DSN, autocommit=True)
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE mv_national_summary
                    SET active_cold_breaches = (SELECT COUNT(*) FROM cold_chain_alerts WHERE state = 'OPEN'),
                        districts_reporting = (SELECT COUNT(DISTINCT district_id) FROM mv_district_daily_coverage)
                    WHERE TRUE
                    """
                )
            VIEW_REFRESH_AGE.set(0.0)
        except Exception:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
                conn = None
        for _ in range(20):
            if not is_running():
                break
            time.sleep(1.0)


def main() -> None:
    is_running = install_shutdown_flag()
    start_http_server(METRICS_PORT)
    print(f"[vacc-processor] Listening on :{METRICS_PORT} (batch={MICRO_BATCH_SIZE})", flush=True)

    threading.Thread(target=_summary_counter_sync_loop, args=(is_running,), daemon=True, name="breach-counter-sync").start()

    raw_consumer = Consumer(
        {
            "bootstrap.servers": KAFKA_BOOTSTRAP,
            "group.id": "cg-vacc",
            "auto.offset.reset": "earliest",
            "enable.auto.commit": False,
            "session.timeout.ms": 15000,
            "max.poll.interval.ms": 300000,
        }
    )
    raw_consumer.subscribe([VACC_TOPIC])
    consumer = KafkaBatchConsumer(raw_consumer, name="vacc-processor", eof_code=KafkaError._PARTITION_EOF)
    tx_runner = CockroachTxRunner(
        name="vacc-processor",
        connect_fn=lambda: psycopg.connect(CRDB_DSN, autocommit=False),
        store_factory=CockroachVaccBatchStore,
        is_running=is_running,
    )
    engine = VaccinationBatchEngine(clock_skew_tolerance_sec=SKEW_TOLERANCE)

    runtime = StreamWorkerRuntime(
        config=StreamWorkerConfig(name="vacc-processor", topic=VACC_TOPIC, batch_size=MICRO_BATCH_SIZE, poll_timeout_sec=0.2),
        consumer=consumer,
        tx_runner=tx_runner,
        handler=engine.process,
        notification_sink=LockedJsonlSink(MOCK_SMS_LOG),
        poison_sink=LockedJsonlSink(POISON_BATCH_LOG),
        apply_metrics=_apply_metrics,
        lag_updater=lambda: update_kafka_lag(
            consumer.raw,
            VACC_TOPIC,
            lambda t, p, lag: KAFKA_PARTITION_LAG.labels(topic=t, partition=p).set(lag),
            lambda t, lag: KAFKA_TOTAL_LAG.labels(topic=t).set(lag),
        ),
        retryable_tx_errors=(SerializationFailure, UniqueViolation),
        connection_errors=(OperationalError, psycopg.InterfaceError),
        is_running=is_running,
    )
    runtime.run_forever()


if __name__ == "__main__":
    main()
