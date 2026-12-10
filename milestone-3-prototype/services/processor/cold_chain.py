"""Pure-stdlib Cold-Chain Reading batch engine keeping true peak WHO safe-band excursions."""

import base64
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Protocol, Sequence, Tuple
import uuid

from nidh_contract.cold_chain import TEMP_MAX_C, TEMP_MIN_C, decode_cold_chain_reading
from worker_runtime import BatchOutcome, make_notification


@dataclass
class OpenAlert:
    alert_id: str
    sensor_id: str
    facility_id: str
    district_id: str
    extreme_temp_c: float
    mock_sms_ref: str = ""
    state: str = "OPEN"
    is_new: bool = False
    dirty: bool = False


@dataclass
class ColdChainMutations:
    readings: List[Tuple[Any, ...]]
    new_alerts: List[Tuple[Any, ...]]
    updated_alerts: List[Tuple[Any, ...]]
    resolved_alert_ids: List[str]
    outbox_rows: List[Tuple[Any, ...]]


class ColdChainStore(Protocol):
    def load_open_alerts(self, sensor_ids: Sequence[str]) -> Dict[str, OpenAlert]: ...
    def commit_mutations(self, mutations: ColdChainMutations) -> None: ...


def excursion_distance(temp_c: float, min_c: float, max_c: float) -> float:
    if temp_c < min_c:
        return min_c - temp_c
    if temp_c > max_c:
        return temp_c - max_c
    return 0.0


class ColdChainBatchEngine:
    """Evaluates WHO cold-chain bounds in memory with strict timestamp parsing and write isolation."""

    def __init__(self, *, temp_min_c: float = TEMP_MIN_C, temp_max_c: float = TEMP_MAX_C) -> None:
        self._temp_min = temp_min_c
        self._temp_max = temp_max_c

    def process(self, raw_messages: Sequence[bytes], store: ColdChainStore, batch_now: datetime) -> BatchOutcome:
        outcome = BatchOutcome()
        readings = []
        for raw_bytes in raw_messages:
            try:
                readings.append(decode_cold_chain_reading(raw_bytes, batch_now))
            except ValueError as exc:
                outcome.inc("invalid", 1)
                outcome.poison.append(
                    {
                        "ts_utc": batch_now.isoformat(),
                        "stream": "cold_chain",
                        "reason": str(exc),
                        "raw_b64": base64.b64encode(raw_bytes).decode("ascii"),
                    }
                )

        if not readings:
            return outcome

        sensor_ids = sorted({r.sensor_id for r in readings})
        active_by_sensor = {
            sid: OpenAlert(
                alert_id=al.alert_id,
                sensor_id=al.sensor_id,
                facility_id=al.facility_id,
                district_id=al.district_id,
                extreme_temp_c=al.extreme_temp_c,
                mock_sms_ref=al.mock_sms_ref,
                state="OPEN",
                is_new=False,
                dirty=False,
            )
            for sid, al in store.load_open_alerts(sensor_ids).items()
        }
        closed_new_alerts: List[OpenAlert] = []
        resolved_existing_ids: List[str] = []
        reading_rows: List[Tuple[Any, ...]] = []
        outbox_rows: List[Tuple[Any, ...]] = []
        ts_epoch = int(batch_now.timestamp())

        for reading in readings:
            dist = excursion_distance(reading.temp_c, self._temp_min, self._temp_max)
            breach = dist > 0.0
            reading_rows.append(
                (
                    reading.sensor_id,
                    reading.ingested_at_server,
                    reading.facility_id,
                    reading.district_id,
                    reading.device_ts,
                    reading.temp_c,
                    breach,
                )
            )
            outcome.inc("stored", 1)
            current = active_by_sensor.get(reading.sensor_id)

            if not breach:
                if current is not None:
                    current.state = "RESOLVED"
                    if current.is_new:
                        closed_new_alerts.append(current)
                    else:
                        resolved_existing_ids.append(current.alert_id)
                    del active_by_sensor[reading.sensor_id]
                continue

            if current is not None:
                if dist > excursion_distance(current.extreme_temp_c, self._temp_min, self._temp_max):
                    current.extreme_temp_c = reading.temp_c
                current.dirty = True
                continue

            mock_ref = f"MOCK-COLD-{reading.sensor_id}-{ts_epoch}"
            created = OpenAlert(
                alert_id=str(uuid.uuid4()),
                sensor_id=reading.sensor_id,
                facility_id=reading.facility_id,
                district_id=reading.district_id,
                extreme_temp_c=reading.temp_c,
                mock_sms_ref=mock_ref,
                state="OPEN",
                is_new=True,
                dirty=True,
            )
            active_by_sensor[reading.sensor_id] = created
            msg_text = (
                f"[MOCK COLD-CHAIN ALERT] Sensor {reading.sensor_id} at {reading.facility_id} "
                f"({reading.district_id}) reported {reading.temp_c:.1f} C "
                f"(outside WHO {self._temp_min}-{self._temp_max} C safe band)!"
            )
            outbox_rows.append(("COLD_CHAIN_BREACH", reading.sensor_id, reading.facility_id, reading.district_id, msg_text))
            outcome.inc("breaches", 1)
            outcome.notifications.append(
                make_notification(
                    ts_utc=batch_now.isoformat(),
                    stream="cold_chain",
                    alert_type="COLD_CHAIN_BREACH",
                    target_ref=reading.sensor_id,
                    facility_id=reading.facility_id,
                    district_id=reading.district_id,
                    message=msg_text,
                    extra={"sensor_id": reading.sensor_id, "temp_c": reading.temp_c},
                )
            )

        new_alert_objs = [al for al in active_by_sensor.values() if al.is_new] + closed_new_alerts
        upd_alert_objs = [al for al in active_by_sensor.values() if not al.is_new and al.dirty]

        store.commit_mutations(
            ColdChainMutations(
                readings=reading_rows,
                new_alerts=[
                    (al.alert_id, al.sensor_id, al.facility_id, al.district_id, al.extreme_temp_c, al.state, al.mock_sms_ref)
                    for al in new_alert_objs
                ],
                updated_alerts=[(al.extreme_temp_c, al.alert_id) for al in upd_alert_objs],
                resolved_alert_ids=resolved_existing_ids,
                outbox_rows=outbox_rows,
            )
        )
        return outcome
