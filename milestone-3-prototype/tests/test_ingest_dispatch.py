from datetime import datetime, timedelta, timezone
import json
import unittest

import tests  # noqa: F401
from ingest_dispatch import IngestDispatch
from nidh_contract.cold_chain import UNKNOWN_DISTRICT
from nidh_contract.vaccination import CLOCK_STATUS_SKEW_ADJUSTED, POISON_PARTITION_KEY
from publisher import KafkaStreamPublisher


class _FakePublisher:
    def __init__(self, errors=None) -> None:
        self.errors = list(errors or [])
        self.sent = []

    def publish_batch(self, topic, messages, timeout_sec):
        self.sent.append((topic, messages, timeout_sec))
        return list(self.errors)

    def close(self) -> None:
        pass


class _RecordingMetrics:
    def __init__(self) -> None:
        self.requests = []
        self.acked = []
        self.latencies = []
        self.skews = 0

    def inc_request(self, stream: str, status: str) -> None:
        self.requests.append((stream, status))

    def inc_acked(self, stream: str, count: int) -> None:
        self.acked.append((stream, count))

    def observe_latency(self, stream: str, seconds: float) -> None:
        self.latencies.append(stream)

    def inc_clock_skew(self) -> None:
        self.skews += 1


class _AlwaysFullProducer:
    def produce(self, **_kwargs) -> None:
        raise BufferError("local queue full")

    def poll(self, _timeout: float) -> None:
        pass

    def flush(self, _timeout: float) -> None:
        pass


class IngestDispatchAndPublisherTests(unittest.TestCase):
    def test_kafka_publisher_honors_deadline_when_buffer_stays_full(self) -> None:
        now = [0.0]

        def monotonic() -> float:
            now[0] += 0.3
            return now[0]

        pub = KafkaStreamPublisher(_AlwaysFullProducer(), name="test", monotonic=monotonic, start_poller=False)
        errors = pub.publish_batch("vaccination-events", [(b"k", b"v")], timeout_sec=0.5)
        self.assertEqual(len(errors), 1)
        self.assertIn("queue full", errors[0])

    def test_sms_ussd_records_401_metric_latency_label_and_poison_key(self) -> None:
        vacc_pub = _FakePublisher()
        sensor_pub = _FakePublisher()
        metrics = _RecordingMetrics()
        now = datetime(2026, 12, 1, 10, 0, 0, tzinfo=timezone.utc)
        dispatch = IngestDispatch(
            api_key="secret",
            node_name="ingest-1",
            vacc_publisher=vacc_pub,
            sensor_publisher=sensor_pub,
            vacc_topic="vaccination-events",
            sensor_topic="sensor-readings",
            clock=lambda: now,
            metrics=metrics,
        )
        status, _ = dispatch.submit_sms_ussd(
            api_key="wrong", sender_device="U1", facility_id="F1", district_id="D001", child_id="SYN-0000000001", vaccine_code="BCG", dose_no=1
        )
        self.assertEqual(status, 401)
        self.assertIn(("sms_ussd", "401"), metrics.requests)

        status, _ = dispatch.submit_sms_ussd(
            api_key="secret", sender_device="U1", facility_id="F1", district_id="D001", child_id="", vaccine_code="BCG", dose_no=1
        )
        self.assertEqual(status, 202)
        self.assertEqual(vacc_pub.sent[0][1][0][0], POISON_PARTITION_KEY.encode("utf-8"))
        self.assertEqual(metrics.latencies[-1], "sms_ussd")

    def test_batch_validation_and_sensor_unknown_district(self) -> None:
        vacc_pub = _FakePublisher()
        sensor_pub = _FakePublisher()
        now = datetime(2026, 12, 1, 10, 0, 0, tzinfo=timezone.utc)
        dispatch = IngestDispatch(
            api_key="secret",
            node_name="ingest-1",
            vacc_publisher=vacc_pub,
            sensor_publisher=sensor_pub,
            vacc_topic="vaccination-events",
            sensor_topic="sensor-readings",
            max_batch_size=1,
            clock=lambda: now,
        )
        st_413, _ = dispatch.submit_vaccination_batch(
            api_key="secret", batch_no="B", device_id="D", facility_id="F", district_id="D001",
            device_send_ts=now.isoformat(), records=[{}, {}],
        )
        self.assertEqual(st_413, 413)

        st_400, _ = dispatch.submit_vaccination_batch(
            api_key="secret", batch_no="B", device_id="D", facility_id="F", district_id="D001",
            device_send_ts="invalid", records=[{}],
        )
        self.assertEqual(st_400, 400)

        st_202, body = dispatch.submit_vaccination_batch(
            api_key="secret", batch_no="B", device_id="D", facility_id="F", district_id="D001",
            device_send_ts=(now + timedelta(seconds=300.0004)).isoformat(),
            records=[{"record_id": "r1", "child_id": "SYN-0000000001"}],
        )
        self.assertEqual(st_202, 202)
        self.assertTrue(body["clock_skew_warning"])
        envelope = json.loads(vacc_pub.sent[0][1][0][1].decode("utf-8"))
        self.assertEqual(envelope["clock_status"], CLOCK_STATUS_SKEW_ADJUSTED)

        st_sens, _ = dispatch.submit_sensor_batch(
            api_key="secret",
            readings=[{"sensor_id": "S1", "facility_id": "F1", "district_id": None, "ts": now.isoformat(), "temp_c": 4.5}],
        )
        self.assertEqual(st_sens, 202)
        sensor_body = json.loads(sensor_pub.sent[0][1][0][1].decode("utf-8"))
        self.assertEqual(sensor_body["district_id"], UNKNOWN_DISTRICT)


if __name__ == "__main__":
    unittest.main()
