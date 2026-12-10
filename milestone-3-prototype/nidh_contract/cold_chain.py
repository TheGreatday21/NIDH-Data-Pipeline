"""Cold-Chain Reading wire codec and WHO safe-band invariants (isolated from vaccination)."""

from dataclasses import dataclass
from datetime import datetime
import json
import math
from typing import Optional, Tuple

from . import parse_iso_utc

UNKNOWN_DISTRICT = "UNKNOWN"
TEMP_MIN_C = 2.0
TEMP_MAX_C = 8.0


def normalize_district(district_id: Optional[str]) -> str:
    """Replace missing or blank District values with UNKNOWN instead of hot District D001."""
    if not isinstance(district_id, str):
        return UNKNOWN_DISTRICT
    cleaned = district_id.strip()
    return cleaned or UNKNOWN_DISTRICT


@dataclass(frozen=True)
class ColdChainReading:
    sensor_id: str
    facility_id: str
    district_id: str
    device_ts: datetime
    ingested_at_server: datetime
    temp_c: float


def encode_cold_chain_reading(
    *,
    sensor_id: str,
    facility_id: str,
    district_id: Optional[str],
    ts: str,
    temp_c: float,
    server_dt: datetime,
) -> Tuple[bytes, bytes]:
    body = {
        "sensor_id": sensor_id,
        "facility_id": facility_id,
        "district_id": normalize_district(district_id),
        "ts": ts,
        "temp_c": temp_c,
        "ingested_at_server": server_dt.isoformat(),
    }
    return sensor_id.encode("utf-8"), json.dumps(body).encode("utf-8")


def decode_cold_chain_reading(raw: bytes, fallback_server_dt: datetime) -> ColdChainReading:
    """Strictly parse a broker Cold-Chain Reading so invalid timestamps never reach SQL."""
    try:
        data = json.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise ValueError(f"Invalid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("Cold-chain reading must be a JSON object")

    sensor_id = str(data.get("sensor_id") or "").strip()
    facility_id = str(data.get("facility_id") or "").strip()
    if not sensor_id or not facility_id:
        raise ValueError("Missing sensor_id or facility_id")

    raw_temp = data.get("temp_c")
    if isinstance(raw_temp, bool) or raw_temp is None:
        raise ValueError("Invalid temp_c")
    try:
        temp_c = float(raw_temp)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid temp_c: {exc}") from exc
    if not math.isfinite(temp_c):
        raise ValueError("Non-finite temp_c")

    raw_ts = data.get("ts")
    if raw_ts is None or raw_ts == "":
        device_ts = fallback_server_dt
    else:
        parsed_ts = parse_iso_utc(raw_ts)
        if parsed_ts is None:
            raise ValueError(f"Invalid ISO-8601 ts: {raw_ts!r}")
        device_ts = parsed_ts

    raw_ingested = data.get("ingested_at_server")
    if raw_ingested is None or raw_ingested == "":
        ingested_dt = fallback_server_dt
    else:
        parsed_ing = parse_iso_utc(raw_ingested)
        if parsed_ing is None:
            raise ValueError(f"Invalid ISO-8601 ingested_at_server: {raw_ingested!r}")
        ingested_dt = parsed_ing

    return ColdChainReading(
        sensor_id=sensor_id,
        facility_id=facility_id,
        district_id=normalize_district(data.get("district_id")),
        device_ts=device_ts,
        ingested_at_server=ingested_dt,
        temp_c=temp_c,
    )
