from datetime import datetime, timedelta, timezone
import json
import unittest
import uuid

import tests  # noqa: F401
from nidh_contract.vaccination import CLOCK_STATUS_SKEW_ADJUSTED, assess_clock_skew, encode_vaccination_event
from vacc_engine import VaccinationBatchEngine, VaccMutations, VaccSnapshot


class InMemoryVaccStore:
    def __init__(self) -> None:
        self.rids = {}
        self.doses = {}
        self.children = {}
        self.vacc_rows = []
        self.rejects = []
        self.outbox = []

    def load_snapshot(self, record_ids, child_ids) -> VaccSnapshot:
        return VaccSnapshot(
            existing_rids={r: self.rids[r] for r in record_ids if r in self.rids},
            existing_doses={k: v for k, v in self.doses.items() if k[0] in child_ids},
            children_state={c: dict(self.children[c]) for c in child_ids if c in self.children},
        )

    def commit_mutations(self, m: VaccMutations) -> None:
        for row in m.new_children:
            self.children[row[0]] = {
                "district_id": row[1],
                "home_facility_id": row[2],
                "birth_year_month": row[3],
                "sex": row[4],
                "caregiver_contact_token": row[5],
                "version": row[6],
                "field_updated_at": json.loads(row[7]),
                "updated_by_record_id": row[8],
                "updated_at_server": row[9],
            }
        for row in m.upd_children:
            cid = row[9]
            self.children[cid] = {
                "district_id": row[0],
                "home_facility_id": row[1],
                "birth_year_month": row[2],
                "sex": row[3],
                "caregiver_contact_token": row[4],
                "version": row[5],
                "field_updated_at": json.loads(row[6]),
                "updated_by_record_id": row[7],
                "updated_at_server": row[8],
            }
        for row in m.new_vacc_rows:
            self.vacc_rows.append(row)
            self.rids[row[1]] = row[14]
            self.doses[(row[0], row[6], row[7])] = row[1]
        self.rejects.extend(m.reject_rows)
        self.outbox.extend(m.outbox_rows)


def _envelope(server_dt, record, send_dt=None) -> bytes:
    actual_send = send_dt or server_dt
    skew = assess_clock_skew(actual_send, server_dt)
    _, raw = encode_vaccination_event(
        batch_no=record.get("batch_no", "B-1"),
        device_id="DEV-1",
        facility_id=record.get("facility_id", "F0001"),
        district_id=record.get("district_id", "D001"),
        device_send_ts=actual_send.isoformat(),
        server_dt=server_dt,
        skew=skew,
        source_channel="TABLET_BATCH",
        record_count_in_batch=1,
        record=record,
    )
    return raw


class VaccinationBatchEngineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.store = InMemoryVaccStore()
        self.engine = VaccinationBatchEngine()
        self.t0 = datetime(2026, 12, 1, 10, 0, 0, tzinfo=timezone.utc)

    def test_uppercase_uuid_replay_is_idempotent_and_outbox_written(self) -> None:
        rid = str(uuid.uuid4())
        rec = {
            "record_id": rid.lower(),
            "child_id": "SYN-0000000001",
            "facility_id": "F0001",
            "district_id": "D001",
            "vaccine_code": "BCG",
            "dose_no": 1,
            "device_ts": self.t0.isoformat(),
        }
        out1 = self.engine.process([_envelope(self.t0, rec)], self.store, self.t0)
        self.assertEqual(out1.counters[("committed", ())], 1)
        self.assertEqual(len(self.store.outbox), 1)
        self.assertEqual(len(out1.notifications), 1)

        rec_upper = dict(rec, record_id=rid.upper())
        out2 = self.engine.process([_envelope(self.t0, rec_upper)], self.store, self.t0)
        self.assertEqual(out2.counters[("replays", ())], 1)
        self.assertEqual(self.store.rejects, [])

    def test_bool_dose_no_is_rejected_as_schema_invalid(self) -> None:
        rec = {
            "record_id": str(uuid.uuid4()),
            "child_id": "SYN-0000000002",
            "facility_id": "F0001",
            "district_id": "D001",
            "vaccine_code": "BCG",
            "dose_no": True,
            "device_ts": self.t0.isoformat(),
        }
        out = self.engine.process([_envelope(self.t0, rec)], self.store, self.t0)
        self.assertEqual(out.counters[("rejected", (("reason", "SCHEMA_INVALID"),))], 1)
        self.assertEqual(self.store.vacc_rows, [])

    def test_logical_duplicate_dose_does_not_mutate_child_profile(self) -> None:
        first = {
            "record_id": str(uuid.uuid4()),
            "child_id": "SYN-0000000003",
            "facility_id": "F0010",
            "district_id": "D001",
            "vaccine_code": "OPV",
            "dose_no": 1,
            "device_ts": self.t0.isoformat(),
            "child_profile": {"caregiver_contact_token": "SYN-PHONE-ORIG"},
        }
        dup = {
            "record_id": str(uuid.uuid4()),
            "child_id": "SYN-0000000003",
            "facility_id": "F0020",
            "district_id": "D001",
            "vaccine_code": "OPV",
            "dose_no": 1,
            "device_ts": self.t0.isoformat(),
            "child_profile": {"caregiver_contact_token": "SYN-PHONE-HIJACK", "birth_year_month": "2025-09"},
        }
        self.engine.process([_envelope(self.t0, first)], self.store, self.t0)
        out = self.engine.process([_envelope(self.t0 + timedelta(seconds=5), dup)], self.store, self.t0)
        self.assertEqual(out.counters[("rejected", (("reason", "LOGICAL_DUPLICATE_DOSE"),))], 1)
        self.assertEqual(self.store.children["SYN-0000000003"]["caregiver_contact_token"], "SYN-PHONE-ORIG")
        self.assertEqual(self.store.children["SYN-0000000003"]["birth_year_month"], "2024-01")
        self.assertEqual(self.store.children["SYN-0000000003"]["version"], 1)

    def test_profile_conflict_compares_aware_datetimes_and_defers_merge_metrics(self) -> None:
        # 09:00 UTC is strictly later than 10:00:05+02:00 (08:00:05 UTC), opposite to raw string ordering.
        later_utc = datetime(2026, 12, 1, 9, 0, 0, tzinfo=timezone.utc)
        earlier_offset = datetime(2026, 12, 1, 10, 0, 5, tzinfo=timezone(timedelta(hours=2)))
        r1 = {
            "record_id": str(uuid.uuid4()),
            "child_id": "SYN-0000000004",
            "facility_id": "F0010",
            "district_id": "D001",
            "vaccine_code": "BCG",
            "dose_no": 1,
            "device_ts": later_utc.isoformat(),
            "child_profile": {"home_facility_id": "F-NEWER"},
        }
        r2 = {
            "record_id": str(uuid.uuid4()),
            "child_id": "SYN-0000000004",
            "facility_id": "F0020",
            "district_id": "D001",
            "vaccine_code": "OPV",
            "dose_no": 1,
            "device_ts": earlier_offset.isoformat(),
            "child_profile": {"home_facility_id": "F-STALE", "birth_year_month": "2025-05"},
        }
        out = self.engine.process(
            [_envelope(later_utc, r1), _envelope(earlier_offset, r2)], self.store, later_utc
        )
        child = self.store.children["SYN-0000000004"]
        self.assertEqual(child["home_facility_id"], "F-NEWER")
        self.assertEqual(child["birth_year_month"], "2025-05")
        self.assertEqual(out.counters[("profile_merges", (("outcome", "existing_kept"),))], 1)
        self.assertEqual(out.counters[("profile_merges", (("outcome", "disjoint_merge"),))], 1)

    def test_rounding_edge_clock_status_and_batch_now_determinism(self) -> None:
        rec = {
            "record_id": str(uuid.uuid4()),
            "child_id": "SYN-0000000005",
            "facility_id": "F0001",
            "district_id": "D001",
            "vaccine_code": "MCV",
            "dose_no": 1,
            "device_ts": self.t0.isoformat(),
        }
        raw = _envelope(self.t0, rec, send_dt=self.t0 + timedelta(seconds=300.0004))
        self.engine.process([raw], self.store, self.t0)
        self.assertEqual(self.store.vacc_rows[0][12], CLOCK_STATUS_SKEW_ADJUSTED)


if __name__ == "__main__":
    unittest.main()
