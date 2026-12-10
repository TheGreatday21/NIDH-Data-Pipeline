"""Pure-stdlib intake dispatch module shared across tablet batch, SMS/USSD, and cold-chain routes."""

from datetime import datetime, timezone
import time
from typing import Any, Callable, Dict, List, Optional, Protocol, Tuple
import uuid

from nidh_contract import parse_iso_utc
from nidh_contract.cold_chain import encode_cold_chain_reading
from nidh_contract.vaccination import (
    CLOCK_SKEW_TOLERANCE_SEC,
    MAX_BATCH_SIZE,
    assess_clock_skew,
    build_sms_ussd_record,
    encode_vaccination_event,
)
from publisher import StreamPublisher


class IngestMetrics(Protocol):
    def inc_request(self, stream: str, status: str) -> None: ...
    def inc_acked(self, stream: str, count: int) -> None: ...
    def observe_latency(self, stream: str, seconds: float) -> None: ...
    def inc_clock_skew(self) -> None: ...


class _NullMetrics:
    def inc_request(self, stream: str, status: str) -> None:
        pass

    def inc_acked(self, stream: str, count: int) -> None:
        pass

    def observe_latency(self, stream: str, seconds: float) -> None:
        pass

    def inc_clock_skew(self) -> None:
        pass


class IngestDispatch:
    """Authorizes requests, encodes canonical envelopes, enforces Barrier #1, and records metrics."""

    def __init__(
        self,
        *,
        api_key: str,
        node_name: str,
        vacc_publisher: StreamPublisher,
        sensor_publisher: StreamPublisher,
        vacc_topic: str,
        sensor_topic: str,
        max_batch_size: int = MAX_BATCH_SIZE,
        clock_skew_tolerance_sec: float = CLOCK_SKEW_TOLERANCE_SEC,
        vacc_timeout_sec: float = 12.0,
        sensor_timeout_sec: float = 5.0,
        clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
        perf_counter: Callable[[], float] = time.perf_counter,
        metrics: Optional[IngestMetrics] = None,
    ) -> None:
        self._api_key = api_key
        self._node_name = node_name
        self._vacc_publisher = vacc_publisher
        self._sensor_publisher = sensor_publisher
        self._vacc_topic = vacc_topic
        self._sensor_topic = sensor_topic
        self._max_batch_size = max_batch_size
        self._clock_skew_tolerance_sec = clock_skew_tolerance_sec
        self._vacc_timeout_sec = vacc_timeout_sec
        self._sensor_timeout_sec = sensor_timeout_sec
        self._clock = clock
        self._perf_counter = perf_counter
        self._metrics: IngestMetrics = metrics or _NullMetrics()

    def _reject(self, stream: str, status: int, detail: Any) -> Tuple[int, Dict[str, Any]]:
        self._metrics.inc_request(stream, str(status))
        return status, {"detail": detail}

    def _check_key(self, stream: str, provided_key: Optional[str]) -> Optional[Tuple[int, Dict[str, Any]]]:
        if provided_key != self._api_key:
            return self._reject(stream, 401, "Invalid or missing X-API-Key")
        return None

    def _publish(
        self,
        *,
        stream: str,
        acked_stream: str,
        publisher: StreamPublisher,
        topic: str,
        messages: List[Tuple[bytes, bytes]],
        timeout_sec: float,
        started_at: float,
    ) -> Tuple[List[str], float]:
        errors = publisher.publish_batch(topic, messages, timeout_sec)
        elapsed = self._perf_counter() - started_at
        self._metrics.observe_latency(stream, elapsed)
        if errors:
            self._metrics.inc_request(stream, "503")
        else:
            self._metrics.inc_request(stream, "202")
            self._metrics.inc_acked(acked_stream, len(messages))
        return errors, elapsed

    def submit_vaccination_batch(
        self,
        *,
        api_key: Optional[str],
        batch_no: str,
        device_id: str,
        facility_id: str,
        district_id: str,
        device_send_ts: str,
        records: List[Dict[str, Any]],
    ) -> Tuple[int, Dict[str, Any]]:
        started = self._perf_counter()
        denied = self._check_key("vaccination", api_key)
        if denied is not None:
            return denied

        if len(records) > self._max_batch_size:
            return self._reject("vaccination", 413, f"Batch exceeds max size ({self._max_batch_size})")

        server_now = self._clock()
        send_dt = parse_iso_utc(device_send_ts)
        if send_dt is None:
            return self._reject("vaccination", 400, "Invalid ISO 8601 device_send_ts")

        skew = assess_clock_skew(send_dt, server_now, self._clock_skew_tolerance_sec)
        if skew.flagged:
            self._metrics.inc_clock_skew()

        encoded: List[Tuple[bytes, bytes]] = []
        acked_record_ids: List[str] = []
        for rec in records:
            encoded.append(
                encode_vaccination_event(
                    batch_no=batch_no,
                    device_id=device_id,
                    facility_id=facility_id,
                    district_id=district_id,
                    device_send_ts=device_send_ts,
                    server_dt=server_now,
                    skew=skew,
                    source_channel="TABLET_BATCH",
                    record_count_in_batch=len(records),
                    record=rec,
                )
            )
            rec_id = str(rec.get("record_id") or "")
            if rec_id:
                acked_record_ids.append(rec_id)

        errors, elapsed = self._publish(
            stream="vaccination",
            acked_stream="vaccination",
            publisher=self._vacc_publisher,
            topic=self._vacc_topic,
            messages=encoded,
            timeout_sec=self._vacc_timeout_sec,
            started_at=started,
        )
        if errors:
            return 503, {
                "detail": {
                    "message": "Durability barrier (RF=3, min_insync=2) unavailable; retry with backoff",
                    "errors": errors[:3],
                }
            }
        return 202, {
            "status": "DURABLY_QUEUED",
            "durability_barrier": "kafka_acks_all_min_insync_2",
            "batch_no": batch_no,
            "acked_count": len(records),
            "acked_record_ids": acked_record_ids,
            "server_utc": server_now.isoformat(),
            "clock_skew_sec": skew.response_skew_sec,
            "clock_skew_warning": skew.flagged,
            "handled_by": self._node_name,
            "latency_ms": round(elapsed * 1000.0, 2),
        }

    def submit_sms_ussd(
        self,
        *,
        api_key: Optional[str],
        sender_device: str,
        facility_id: str,
        district_id: str,
        child_id: str,
        vaccine_code: str,
        dose_no: int,
        administered_at: Optional[str] = None,
        record_id: Optional[str] = None,
    ) -> Tuple[int, Dict[str, Any]]:
        started = self._perf_counter()
        denied = self._check_key("sms_ussd", api_key)
        if denied is not None:
            return denied

        server_now = self._clock()
        rec_id = record_id or str(uuid.uuid4())
        batch_no = f"SMS-{rec_id[:8]}"
        ts = administered_at or server_now.isoformat()
        rec = build_sms_ussd_record(
            record_id=rec_id,
            batch_no=batch_no,
            sender_device=sender_device,
            facility_id=facility_id,
            district_id=district_id,
            child_id=child_id,
            vaccine_code=vaccine_code,
            dose_no=dose_no,
            administered_at=ts,
        )
        skew = assess_clock_skew(server_now, server_now, self._clock_skew_tolerance_sec)
        encoded = [
            encode_vaccination_event(
                batch_no=batch_no,
                device_id=sender_device,
                facility_id=facility_id,
                district_id=district_id,
                device_send_ts=server_now.isoformat(),
                server_dt=server_now,
                skew=skew,
                source_channel="SMS_USSD",
                record_count_in_batch=1,
                record=rec,
            )
        ]
        errors, _ = self._publish(
            stream="sms_ussd",
            acked_stream="vaccination",
            publisher=self._vacc_publisher,
            topic=self._vacc_topic,
            messages=encoded,
            timeout_sec=self._vacc_timeout_sec,
            started_at=started,
        )
        if errors:
            return 503, {"detail": errors[0]}
        return 202, {"status": "DURABLY_QUEUED", "record_id": rec_id, "server_utc": server_now.isoformat()}

    def submit_sensor_batch(
        self,
        *,
        api_key: Optional[str],
        readings: List[Dict[str, Any]],
    ) -> Tuple[int, Dict[str, Any]]:
        started = self._perf_counter()
        denied = self._check_key("sensor", api_key)
        if denied is not None:
            return denied

        server_now = self._clock()
        encoded = [
            encode_cold_chain_reading(
                sensor_id=r["sensor_id"],
                facility_id=r["facility_id"],
                district_id=r.get("district_id"),
                ts=r["ts"],
                temp_c=r["temp_c"],
                server_dt=server_now,
            )
            for r in readings
        ]
        errors, _ = self._publish(
            stream="sensor",
            acked_stream="sensor",
            publisher=self._sensor_publisher,
            topic=self._sensor_topic,
            messages=encoded,
            timeout_sec=self._sensor_timeout_sec,
            started_at=started,
        )
        if errors:
            return 503, {"detail": errors[0]}
        return 202, {"status": "QUEUED_ISOLATED", "count": len(readings), "server_utc": server_now.isoformat()}
