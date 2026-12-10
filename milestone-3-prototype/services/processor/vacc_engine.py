"""Pure-stdlib Vaccination Batch processor engine backed by a coarse snapshot-and-commit seam."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import json
from typing import Any, Dict, List, Protocol, Sequence, Tuple
import uuid

from nidh_contract import parse_iso_utc
from nidh_contract.vaccination import (
    CHILD_ID_RE,
    CLOCK_SKEW_TOLERANCE_SEC,
    CLOCK_STATUS_VALID,
    DOSE_MAX,
    DOSE_MIN,
    MUTABLE_PROFILE_FIELDS,
    VALID_VACCINES_SET,
    decode_vaccination_envelope,
)
from worker_runtime import BatchOutcome, make_notification

_EPOCH_UTC = datetime(1970, 1, 1, tzinfo=timezone.utc)


@dataclass
class VaccSnapshot:
    existing_rids: Dict[str, str]
    existing_doses: Dict[Tuple[str, str, int], str]
    children_state: Dict[str, Dict[str, Any]]


@dataclass
class VaccMutations:
    new_children: List[Tuple[Any, ...]]
    upd_children: List[Tuple[Any, ...]]
    new_vacc_rows: List[Tuple[Any, ...]]
    batch_rows: List[Tuple[Any, ...]]
    reject_rows: List[Tuple[Any, ...]]
    outbox_rows: List[Tuple[Any, ...]]
    delta_nat: List[Tuple[str, int, int, int]]
    delta_dist: List[Tuple[str, str, int, int, int]]
    delta_fac: List[Tuple[str, str, int, datetime]]


class VaccBatchStore(Protocol):
    def load_snapshot(self, record_ids: Sequence[str], child_ids: Sequence[str]) -> VaccSnapshot: ...
    def commit_mutations(self, mutations: VaccMutations) -> None: ...


def _canonical_hash(child_id: str, vaccine_code: str, dose_no: int, facility_id: str, district_id: str) -> str:
    raw = f"{child_id}|{vaccine_code}|{dose_no}|{facility_id}|{district_id}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _conflict_sort_key(ts_value: Any, record_id: Any) -> Tuple[datetime, str]:
    parsed = ts_value if isinstance(ts_value, datetime) else parse_iso_utc(ts_value)
    return (parsed or _EPOCH_UTC, str(record_id or "").lower())


class VaccinationBatchEngine:
    """Validates envelopes, gates Logical Duplicate Doses before Child merges, and returns deferred effects."""

    def __init__(
        self,
        *,
        clock_skew_tolerance_sec: float = CLOCK_SKEW_TOLERANCE_SEC,
        max_reminders_per_batch: int = 20,
    ) -> None:
        self._skew_tolerance = clock_skew_tolerance_sec
        self._max_reminders = max_reminders_per_batch

    def process(self, raw_messages: Sequence[bytes], store: VaccBatchStore, batch_now: datetime) -> BatchOutcome:
        outcome = BatchOutcome()
        reject_rows: List[Tuple[Any, ...]] = []
        outbox_rows: List[Tuple[Any, ...]] = []

        def queue_reject(
            batch_no: Any, record_id: Any, child_id: Any, reason_code: str, detail: str, raw_obj: Any
        ) -> None:
            reject_rows.append((batch_no, record_id, child_id, reason_code, detail, json.dumps(raw_obj, default=str)))
            outcome.inc("rejected", 1, reason=reason_code)

        parsed = self._parse_and_validate(raw_messages, batch_now, queue_reject)

        if parsed:
            rids = sorted({item["record_id"] for item in parsed})
            cids = sorted({item["child_id"] for item in parsed})
            snapshot = store.load_snapshot(rids, cids)
            existing_rids = {k.lower(): v for k, v in snapshot.existing_rids.items()}
            existing_doses = dict(snapshot.existing_doses)
            children_state = {
                cid: {
                    **st,
                    "field_updated_at": dict(st.get("field_updated_at") or {}),
                    "dirty": False,
                    "is_new": False,
                }
                for cid, st in snapshot.children_state.items()
            }
        else:
            existing_rids = {}
            existing_doses = {}
            children_state = {}

        new_vacc_rows: List[Tuple[Any, ...]] = []
        batch_rows_map: Dict[str, Tuple[Any, ...]] = {}
        delta_nat: Dict[Tuple[str, int], int] = defaultdict(int)
        delta_dist: Dict[Tuple[str, str, int], int] = defaultdict(int)
        delta_fac: Dict[str, Tuple[str, int, datetime]] = {}

        for item in parsed:
            rid = item["record_id"]
            cid = item["child_id"]
            vc = item["vaccine_code"]
            dno = item["dose_no"]
            ph = item["payload_hash"]

            if rid in existing_rids:
                if existing_rids[rid] == ph:
                    outcome.inc("replays", 1)
                else:
                    queue_reject(
                        item["batch_no"],
                        rid,
                        cid,
                        "CONFLICT_DIFF_PAYLOAD",
                        "Same record_id reused with differing payload",
                        item["raw_rec"],
                    )
                continue

            dose_key = (cid, vc, dno)
            if dose_key in existing_doses:
                queue_reject(
                    item["batch_no"],
                    rid,
                    cid,
                    "LOGICAL_DUPLICATE_DOSE",
                    f"Dose ({vc} #{dno}) already recorded under record_id={existing_doses[dose_key]}",
                    item["raw_rec"],
                )
                continue

            self._merge_child_profile(children_state, item, queue_reject, outcome)

            existing_rids[rid] = ph
            existing_doses[dose_key] = rid
            server_dt: datetime = item["server_dt"]
            fid = item["facility_id"]
            did = item["district_id"]

            new_vacc_rows.append(
                (
                    cid,
                    rid,
                    item["batch_no"] or "BATCH-SINGLE",
                    item["device_id"],
                    fid,
                    did,
                    vc,
                    dno,
                    item["effective_dt"],
                    item["device_dt"],
                    server_dt,
                    item["clock_skew_sec"],
                    item["clock_status"],
                    item["source_channel"],
                    ph,
                    item["padding"],
                )
            )
            if item["batch_no"] and item["batch_no"] not in batch_rows_map:
                batch_rows_map[item["batch_no"]] = (
                    item["batch_no"],
                    item["device_id"],
                    fid,
                    did,
                    item["device_send_dt"],
                    server_dt,
                    item["record_count_in_batch"],
                )

            delta_nat[(vc, dno)] += 1
            delta_dist[(did, vc, dno)] += 1
            if fid in delta_fac:
                prev_d, prev_cnt, prev_ts = delta_fac[fid]
                delta_fac[fid] = (prev_d, prev_cnt + 1, max(prev_ts, server_dt))
            else:
                delta_fac[fid] = (did, 1, server_dt)

            outcome.inc("committed", 1)
            if dno < DOSE_MAX and len(outcome.notifications) < self._max_reminders:
                msg_text = (
                    f"[MOCK SMS] Caregiver of {cid}: {vc} dose {dno} recorded at {fid}. Next dose due in 28 days."
                )
                outbox_rows.append(("CAREGIVER_REMINDER", cid, fid, did, msg_text))
                outcome.notifications.append(
                    make_notification(
                        ts_utc=batch_now.isoformat(),
                        stream="vaccination",
                        alert_type="CAREGIVER_REMINDER",
                        target_ref=cid,
                        facility_id=fid,
                        district_id=did,
                        message=msg_text,
                        extra={"child_id": cid},
                    )
                )

        new_children = [
            (
                cid,
                st["district_id"],
                st["home_facility_id"],
                st["birth_year_month"],
                st["sex"],
                st["caregiver_contact_token"],
                st["version"],
                json.dumps(st["field_updated_at"]),
                st["updated_by_record_id"],
                st["updated_at_server"],
            )
            for cid, st in children_state.items()
            if st["dirty"] and st["is_new"]
        ]
        upd_children = [
            (
                st["district_id"],
                st["home_facility_id"],
                st["birth_year_month"],
                st["sex"],
                st["caregiver_contact_token"],
                st["version"],
                json.dumps(st["field_updated_at"]),
                st["updated_by_record_id"],
                st["updated_at_server"],
                cid,
            )
            for cid, st in children_state.items()
            if st["dirty"] and not st["is_new"]
        ]

        store.commit_mutations(
            VaccMutations(
                new_children=new_children,
                upd_children=upd_children,
                new_vacc_rows=new_vacc_rows,
                batch_rows=list(batch_rows_map.values()),
                reject_rows=reject_rows,
                outbox_rows=outbox_rows,
                delta_nat=[(vc, dno, cnt, cnt) for (vc, dno), cnt in delta_nat.items()],
                delta_dist=[(dist, vc, dno, cnt, cnt) for (dist, vc, dno), cnt in delta_dist.items()],
                delta_fac=[(fid, dist, cnt, ts) for fid, (dist, cnt, ts) in delta_fac.items()],
            )
        )
        return outcome

    def _parse_and_validate(
        self,
        raw_messages: Sequence[bytes],
        batch_now: datetime,
        queue_reject: Any,
    ) -> List[Dict[str, Any]]:
        parsed: List[Dict[str, Any]] = []
        for raw_bytes in raw_messages:
            try:
                env = decode_vaccination_envelope(raw_bytes, batch_now, self._skew_tolerance)
            except ValueError as exc:
                queue_reject(None, None, None, "POISON_MSG", str(exc), {"raw_len": len(raw_bytes)})
                continue

            rec = env["record"]
            batch_no = env["batch_no"]
            if not isinstance(rec, dict):
                queue_reject(batch_no, None, None, "SCHEMA_INVALID", "Missing record object", env["raw_envelope"])
                continue

            raw_rid = str(rec.get("record_id") or "")
            child_id = str(rec.get("child_id") or "")
            facility_id = str(rec.get("facility_id") or env["facility_id"] or "")
            district_id = str(rec.get("district_id") or env["district_id"] or "")
            vaccine_code = str(rec.get("vaccine_code") or "")
            dose_no = rec.get("dose_no")

            try:
                canonical_rid = str(uuid.UUID(raw_rid))
            except Exception:
                queue_reject(batch_no, raw_rid, child_id, "SCHEMA_INVALID", "Invalid UUID v4 record_id", rec)
                continue

            if not CHILD_ID_RE.match(child_id):
                queue_reject(batch_no, canonical_rid, child_id, "SCHEMA_INVALID", "child_id must match SYN- + 10 digits", rec)
                continue
            if vaccine_code not in VALID_VACCINES_SET:
                queue_reject(batch_no, canonical_rid, child_id, "SCHEMA_INVALID", f"Invalid vaccine_code: {vaccine_code}", rec)
                continue
            if isinstance(dose_no, bool) or not isinstance(dose_no, int) or dose_no < DOSE_MIN or dose_no > DOSE_MAX:
                queue_reject(batch_no, canonical_rid, child_id, "SCHEMA_INVALID", f"Invalid dose_no: {dose_no}", rec)
                continue
            if not facility_id or not district_id:
                queue_reject(batch_no, canonical_rid, child_id, "SCHEMA_INVALID", "Missing facility_id or district_id", rec)
                continue

            device_dt = parse_iso_utc(rec.get("device_ts")) or parse_iso_utc(rec.get("administered_at"))
            if device_dt is None:
                queue_reject(batch_no, canonical_rid, child_id, "CLOCK_OUT_OF_BOUNDS", "Unparseable device_ts", rec)
                continue

            server_dt: datetime = env["server_dt"]
            clock_skew_sec: float = env["clock_skew_sec"]
            clock_status: str = env["clock_status"]
            if clock_status == CLOCK_STATUS_VALID:
                effective_dt = device_dt
            else:
                effective_dt = min(device_dt - timedelta(seconds=clock_skew_sec), server_dt)

            if effective_dt > server_dt + timedelta(hours=24) or effective_dt.year < 2000:
                queue_reject(
                    batch_no,
                    canonical_rid,
                    child_id,
                    "CLOCK_OUT_OF_BOUNDS",
                    f"Adjusted timestamp {effective_dt.isoformat()} outside valid bounds",
                    rec,
                )
                continue

            incoming_profile = rec.get("child_profile") if isinstance(rec.get("child_profile"), dict) else {}
            parsed.append(
                {
                    "record_id": canonical_rid,
                    "child_id": child_id,
                    "batch_no": batch_no,
                    "device_id": env["device_id"],
                    "facility_id": facility_id,
                    "district_id": district_id,
                    "vaccine_code": vaccine_code,
                    "dose_no": dose_no,
                    "effective_dt": effective_dt,
                    "device_dt": device_dt,
                    "server_dt": server_dt,
                    "device_send_dt": env["device_send_dt"],
                    "clock_skew_sec": clock_skew_sec,
                    "clock_status": clock_status,
                    "source_channel": env["source_channel"],
                    "record_count_in_batch": env["record_count_in_batch"],
                    "payload_hash": _canonical_hash(child_id, vaccine_code, dose_no, facility_id, district_id),
                    "padding": str(rec.get("payload_padding") or "")[:1200],
                    "child_profile": incoming_profile,
                    "raw_rec": rec,
                }
            )
        return parsed

    def _merge_child_profile(
        self,
        children_state: Dict[str, Dict[str, Any]],
        item: Dict[str, Any],
        queue_reject: Any,
        outcome: BatchOutcome,
    ) -> None:
        cid = item["child_id"]
        rid = item["record_id"]
        server_dt: datetime = item["server_dt"]
        server_iso = server_dt.isoformat()
        incoming_profile: Dict[str, Any] = item["child_profile"]

        if cid not in children_state:
            field_meta = {
                f: {"ts": server_iso, "record_id": rid}
                for f in MUTABLE_PROFILE_FIELDS
                if f in incoming_profile and incoming_profile[f] is not None
            }
            children_state[cid] = {
                "district_id": str(incoming_profile.get("district_id") or item["district_id"]),
                "home_facility_id": str(incoming_profile.get("home_facility_id") or item["facility_id"]),
                "birth_year_month": str(incoming_profile.get("birth_year_month") or "2024-01"),
                "sex": str(incoming_profile.get("sex") or "U"),
                "caregiver_contact_token": str(
                    incoming_profile.get("caregiver_contact_token") or f"SYN-PHONE-{cid[-4:]}"
                ),
                "version": 1,
                "field_updated_at": field_meta,
                "updated_by_record_id": rid,
                "updated_at_server": server_dt,
                "dirty": True,
                "is_new": True,
            }
            return

        if not incoming_profile:
            return

        st = children_state[cid]
        field_meta = st["field_updated_at"]
        updated_any = False
        new_key = (server_dt, rid)

        for field_name in MUTABLE_PROFILE_FIELDS:
            if field_name not in incoming_profile or incoming_profile[field_name] is None:
                continue
            new_val = str(incoming_profile[field_name])
            old_val = st[field_name]
            prev_info = field_meta.get(field_name)
            if prev_info is None:
                st[field_name] = new_val
                field_meta[field_name] = {"ts": server_iso, "record_id": rid}
                updated_any = True
                outcome.inc("profile_merges", 1, outcome="disjoint_merge")
                continue
            if new_val == old_val:
                continue
            prev_key = _conflict_sort_key(prev_info.get("ts"), prev_info.get("record_id"))
            if new_key >= prev_key:
                queue_reject(
                    item["batch_no"],
                    rid,
                    cid,
                    "PROFILE_CONFLICT_SUPERSEDED",
                    f"Field {field_name} resolved by server_ts/record_id; old value preserved in audit",
                    {
                        "field": field_name,
                        "superseded_value": old_val,
                        "winning_value": new_val,
                        "winning_record_id": rid,
                        "previous_record_id": prev_info.get("record_id"),
                    },
                )
                st[field_name] = new_val
                field_meta[field_name] = {"ts": server_iso, "record_id": rid}
                updated_any = True
                outcome.inc("profile_merges", 1, outcome="server_ts_win")
            else:
                queue_reject(
                    item["batch_no"],
                    rid,
                    cid,
                    "PROFILE_CONFLICT_SUPERSEDED",
                    f"Incoming stale edit to {field_name} superseded by newer server_ts",
                    {
                        "field": field_name,
                        "superseded_value": new_val,
                        "winning_value": old_val,
                        "winning_record_id": prev_info.get("record_id"),
                        "superseded_record_id": rid,
                    },
                )
                outcome.inc("profile_merges", 1, outcome="existing_kept")

        if updated_any:
            st["version"] += 1
            st["updated_by_record_id"] = rid
            st["updated_at_server"] = server_dt
            st["dirty"] = True
