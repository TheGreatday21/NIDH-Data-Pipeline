"""Shared pure-stdlib stream contract helpers and local mock defaults."""

from datetime import datetime, timezone
from typing import Dict, Optional

DEFAULT_INGEST_API_KEY = "mock-nidh-clinic-ingest-key-2026"
DEFAULT_JWT_SECRET = "mock-nidh-jwt-signing-secret-do-not-use-in-prod"
DEFAULT_CRDB_DSN = (
    "postgresql://root@db-1:26257,db-2:26257,db-3:26257/nidh"
    "?sslmode=disable&connect_timeout=3&target_session_attrs=read-write"
)
DEFAULT_KAFKA_BOOTSTRAP = "broker-1:29092,broker-2:29092,broker-3:29092"
DEFAULT_VACC_TOPIC = "vaccination-events"
DEFAULT_SENSOR_TOPIC = "sensor-readings"

DEFAULT_MOCK_USERS: Dict[str, Dict[str, Optional[str]]] = {
    "officer_d001": {"password": "mock-officer-d001", "role": "DISTRICT_OFFICER", "district_id": "D001"},
    "officer_d002": {"password": "mock-officer-d002", "role": "DISTRICT_OFFICER", "district_id": "D002"},
    "analyst_national": {"password": "mock-analyst-pass", "role": "NATIONAL_ANALYST", "district_id": None},
    "public_viewer": {"password": "mock-public-pass", "role": "PUBLIC_VIEWER", "district_id": None},
}


def parse_iso_utc(ts_str: object) -> Optional[datetime]:
    """Parse an ISO-8601 string into an aware UTC datetime, returning None if invalid."""
    if not ts_str or not isinstance(ts_str, str):
        return None
    try:
        dt = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)
