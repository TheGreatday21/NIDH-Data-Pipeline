"""Composition root and CockroachDB/Kafka adapters for the isolated Cold-Chain Reading processor."""

import os
from typing import Dict, Sequence

from confluent_kafka import Consumer, KafkaError
from prometheus_client import Counter, Gauge, start_http_server
import psycopg
from psycopg.errors import OperationalError, SerializationFailure

from cold_chain import ColdChainBatchEngine, ColdChainMutations, OpenAlert
from nidh_contract import DEFAULT_CRDB_DSN, DEFAULT_KAFKA_BOOTSTRAP, DEFAULT_SENSOR_TOPIC
from nidh_contract.cold_chain import TEMP_MAX_C, TEMP_MIN_C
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
SENSOR_TOPIC = os.getenv("KAFKA_SENSOR_TOPIC", DEFAULT_SENSOR_TOPIC)
CRDB_DSN = os.getenv("CRDB_DSN", DEFAULT_CRDB_DSN)
TEMP_MIN = float(os.getenv("COLD_CHAIN_MIN_C", str(TEMP_MIN_C)))
TEMP_MAX = float(os.getenv("COLD_CHAIN_MAX_C", str(TEMP_MAX_C)))
MOCK_SMS_LOG = os.getenv("MOCK_SMS_LOG", "/var/log/nidh/mock_sms.log")
POISON_BATCH_LOG = os.getenv("POISON_BATCH_LOG", os.path.join(os.path.dirname(MOCK_SMS_LOG), "poison_batches.log"))
METRICS_PORT = int(os.getenv("METRICS_PORT", "9102"))

SENSOR_STORED = Counter("nidh_sensor_readings_stored_total", "Cold-chain readings stored")
SENSOR_INVALID = Counter("nidh_sensor_readings_invalid_total", "Malformed cold-chain readings quarantined")
BREACH_ALERTS = Counter("nidh_cold_chain_breaches_total", "Cold-chain breach alerts emitted")
POISON_BATCHES_TOTAL = Counter("nidh_sensor_poison_batches_total", "Cold-chain batches quarantined after fatal errors")
KAFKA_PARTITION_LAG = Gauge("nidh_kafka_consumer_lag", "Kafka consumer lag per partition", ["topic", "partition"])
KAFKA_TOTAL_LAG = Gauge("nidh_kafka_total_lag", "Total Kafka consumer lag", ["topic"])


class CockroachColdChainStore:
    def __init__(self, cur: psycopg.Cursor) -> None:
        self._cur = cur

    def load_open_alerts(self, sensor_ids: Sequence[str]) -> Dict[str, OpenAlert]:
        self._cur.execute(
            """
            SELECT alert_id::STRING, sensor_id, facility_id, district_id, extreme_temp_c
            FROM cold_chain_alerts
            WHERE sensor_id = ANY(%s::STRING[]) AND state = 'OPEN'
            ORDER BY breach_start_server DESC
            """,
            (list(sensor_ids),),
        )
        alerts: Dict[str, OpenAlert] = {}
        for row in self._cur.fetchall():
            if row[1] not in alerts:
                alerts[row[1]] = OpenAlert(
                    alert_id=row[0],
                    sensor_id=row[1],
                    facility_id=row[2],
                    district_id=row[3],
                    extreme_temp_c=float(row[4]),
                )
        return alerts

    def commit_mutations(self, mutations: ColdChainMutations) -> None:
        if mutations.readings:
            self._cur.executemany(
                """
                INSERT INTO sensor_readings (sensor_id, ingested_at_server, facility_id, district_id, device_ts, temp_c, breach_flag)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT DO NOTHING
                """,
                mutations.readings,
            )
        if mutations.new_alerts:
            self._cur.executemany(
                """
                INSERT INTO cold_chain_alerts (alert_id, sensor_id, facility_id, district_id, extreme_temp_c, state, mock_sms_ref)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                mutations.new_alerts,
            )
        if mutations.updated_alerts:
            self._cur.executemany(
                "UPDATE cold_chain_alerts SET last_seen_server = now(), extreme_temp_c = %s WHERE alert_id = %s",
                mutations.updated_alerts,
            )
        if mutations.resolved_alert_ids:
            self._cur.execute(
                "UPDATE cold_chain_alerts SET state = 'RESOLVED', last_seen_server = now() WHERE alert_id = ANY(%s::UUID[])",
                (mutations.resolved_alert_ids,),
            )
        if mutations.outbox_rows:
            self._cur.executemany(
                """
                INSERT INTO outbox_notifications (alert_type, target_ref, facility_id, district_id, message_text)
                VALUES (%s, %s, %s, %s, %s)
                """,
                mutations.outbox_rows,
            )


def _apply_metrics(outcome: BatchOutcome) -> None:
    for (name, _labels), count in outcome.counters.items():
        if name == "stored":
            SENSOR_STORED.inc(count)
        elif name == "invalid":
            SENSOR_INVALID.inc(count)
        elif name == "breaches":
            BREACH_ALERTS.inc(count)
        elif name == "poison_batches":
            POISON_BATCHES_TOTAL.inc(count)


def main() -> None:
    is_running = install_shutdown_flag()
    start_http_server(METRICS_PORT)
    print(f"[sensor-processor] Listening on :{METRICS_PORT} (WHO safe band {TEMP_MIN}-{TEMP_MAX} C)", flush=True)

    raw_consumer = Consumer(
        {
            "bootstrap.servers": KAFKA_BOOTSTRAP,
            "group.id": "cg-sensor",
            "auto.offset.reset": "earliest",
            "enable.auto.commit": False,
            "session.timeout.ms": 15000,
            "max.poll.interval.ms": 300000,
        }
    )
    raw_consumer.subscribe([SENSOR_TOPIC])
    consumer = KafkaBatchConsumer(raw_consumer, name="sensor-processor", eof_code=KafkaError._PARTITION_EOF)
    tx_runner = CockroachTxRunner(
        name="sensor-processor",
        connect_fn=lambda: psycopg.connect(CRDB_DSN, autocommit=False),
        store_factory=CockroachColdChainStore,
        is_running=is_running,
    )
    engine = ColdChainBatchEngine(temp_min_c=TEMP_MIN, temp_max_c=TEMP_MAX)

    runtime = StreamWorkerRuntime(
        config=StreamWorkerConfig(
            name="sensor-processor",
            topic=SENSOR_TOPIC,
            batch_size=100,
            poll_timeout_sec=0.3,
            max_transient_backoff_sec=0.5,
        ),
        consumer=consumer,
        tx_runner=tx_runner,
        handler=engine.process,
        notification_sink=LockedJsonlSink(MOCK_SMS_LOG),
        poison_sink=LockedJsonlSink(POISON_BATCH_LOG),
        apply_metrics=_apply_metrics,
        lag_updater=lambda: update_kafka_lag(
            consumer.raw,
            SENSOR_TOPIC,
            lambda t, p, lag: KAFKA_PARTITION_LAG.labels(topic=t, partition=p).set(lag),
            lambda t, lag: KAFKA_TOTAL_LAG.labels(topic=t).set(lag),
        ),
        retryable_tx_errors=(SerializationFailure,),
        connection_errors=(OperationalError, psycopg.InterfaceError),
        is_running=is_running,
    )
    runtime.run_forever()


if __name__ == "__main__":
    main()
