"""Vaccination Event wire codec, domain constants, and Clinical Time skew classification."""

from dataclasses import dataclass
from datetime import datetime
import json
import re
from typing import Any, Dict, Optional, Tuple

from . import parse_iso_utc

VALID_VACCINES: Tuple[str, ...] = ("BCG", "OPV", "PENTA", "PCV", "ROTA", "IPV", "MCV")
VALID_VACCINES_SET = frozenset(VALID_VACCINES)
CHILD_ID_RE = re.compile(r"^SYN-\d{10}$")
MUTABLE_PROFILE_FIELDS: Tuple[str, ...] = (
    "district_id",
    "home_facility_id",
    "birth_year_month",
    "sex",
    "caregiver_contact_token",
)
DOSE_MIN = 1
DOSE_MAX = 3
MAX_BATCH_SIZE = 500
CLOCK_SKEW_TOLERANCE_SEC = 300.0
POISON_PARTITION_KEY = "POISON"
CLOCK_STATUS_VALID = "VALID"
CLOCK_STATUS_SKEW_ADJUSTED = "SKEW_ADJUSTED"
_VALID_CLOCK_STATUSES = frozenset((CLOCK_STATUS_VALID, CLOCK_STATUS_SKEW_ADJUSTED))


@dataclass(frozen=True)
class ClockSkewAssessment:
    raw_skew_sec: float
    envelope_skew_sec: float
    response_skew_sec: float
    flagged: bool
    status: str


def assess_clock_skew(
    send_dt: datetime,
    server_dt: datetime,
    tolerance_sec: float = CLOCK_SKEW_TOLERANCE_SEC,
) -> ClockSkewAssessment:
    """Evaluate Clinical Time clock drift once against unrounded timedelta."""
    raw = (send_dt - server_dt).total_seconds()
    flagged = abs(raw) > tolerance_sec
    return ClockSkewAssessment(
        raw_skew_sec=raw,
        envelope_skew_sec=round(raw, 3),
        response_skew_sec=round(raw, 2),
        flagged=flagged,
        status=CLOCK_STATUS_SKEW_ADJUSTED if flagged else CLOCK_STATUS_VALID,
    )


def vaccination_partition_key(child_id: Any) -> bytes:
    """Return the UTF-8 hash partition key for a Vaccination Event (ADR-0002)."""
    key = str(child_id).strip() if child_id is not None else ""
    return (key or POISON_PARTITION_KEY).encode("utf-8")


def encode_vaccination_event(
    *,
    batch_no: str,
    device_id: str,
    facility_id: str,
    district_id: str,
    device_send_ts: str,
    server_dt: datetime,
    skew: ClockSkewAssessment,
    source_channel: str,
    record_count_in_batch: int,
    record: Dict[str, Any],
) -> Tuple[bytes, bytes]:
    """Serialize one Vaccination Event envelope carrying the authoritative clock_status."""
    envelope = {
        "batch_no": batch_no,
        "device_id": device_id,
        "facility_id": record.get("facility_id") or facility_id,
        "district_id": record.get("district_id") or district_id,
        "device_send_ts": device_send_ts,
        "ingested_at_server": server_dt.isoformat(),
        "clock_skew_sec": skew.envelope_skew_sec,
        "clock_status": skew.status,
        "source_channel": record.get("source_channel", source_channel),
        "record_count_in_batch": record_count_in_batch,
        "record": record,
    }
    return vaccination_partition_key(record.get("child_id")), json.dumps(envelope).encode("utf-8")


def build_sms_ussd_record(
    *,
    record_id: str,
    batch_no: str,
    sender_device: str,
    facility_id: str,
    district_id: str,
    child_id: str,
    vaccine_code: str,
    dose_no: int,
    administered_at: str,
) -> Dict[str, Any]:
    return {
        "record_id": record_id,
        "child_id": child_id,
        "facility_id": facility_id,
        "district_id": district_id,
        "vaccine_code": vaccine_code,
        "dose_no": dose_no,
        "batch_no": batch_no,
        "device_id": sender_device,
        "administered_at": administered_at,
        "device_ts": administered_at,
        "source_channel": "SMS_USSD",
        "payload_padding": "",
    }


def decode_vaccination_envelope(
    raw: bytes,
    fallback_server_dt: datetime,
    tolerance_sec: float = CLOCK_SKEW_TOLERANCE_SEC,
) -> Dict[str, Any]:
    """Decode broker bytes into a normalized envelope dict; preserves producer clock_status."""
    try:
        envelope = json.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise ValueError(f"Invalid JSON: {exc}") from exc
    if not isinstance(envelope, dict):
        raise ValueError("Envelope must be a JSON object")

    server_dt = parse_iso_utc(envelope.get("ingested_at_server")) or fallback_server_dt
    device_send_dt = parse_iso_utc(envelope.get("device_send_ts")) or server_dt
    try:
        clock_skew_sec = float(envelope.get("clock_skew_sec", 0.0))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid clock_skew_sec: {exc}") from exc

    raw_status: Optional[Any] = envelope.get("clock_status")
    if isinstance(raw_status, str) and raw_status in _VALID_CLOCK_STATUSES:
        clock_status = raw_status
    else:
        clock_status = CLOCK_STATUS_VALID if abs(clock_skew_sec) <= tolerance_sec else CLOCK_STATUS_SKEW_ADJUSTED

    return {
        "batch_no": envelope.get("batch_no"),
        "device_id": envelope.get("device_id", "DEV-UNKNOWN"),
        "facility_id": envelope.get("facility_id"),
        "district_id": envelope.get("district_id"),
        "source_channel": envelope.get("source_channel", "TABLET_BATCH"),
        "record_count_in_batch": int(envelope.get("record_count_in_batch", 1)),
        "server_dt": server_dt,
        "device_send_dt": device_send_dt,
        "clock_skew_sec": clock_skew_sec,
        "clock_status": clock_status,
        "record": envelope.get("record"),
        "raw_envelope": envelope,
    }
