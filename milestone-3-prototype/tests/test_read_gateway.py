import threading
import time
import unittest

import tests  # noqa: F401
from read_gateway import (
    ROLE_ANALYST,
    ROLE_OFFICER,
    ROLE_PUBLIC,
    AccessDeniedError,
    Actor,
    AuditEntry,
    QueuedAuditSink,
    ReadGateway,
)


class _FakeReadStore:
    def __init__(self, delay_sec: float = 0.0) -> None:
        self.delay_sec = delay_sec
        self.national_calls = 0

    def fetch_national_summary(self):
        self.national_calls += 1
        if self.delay_sec:
            time.sleep(self.delay_sec)
        return {"total_doses_all_vaccines": 10, "active_cold_chain_breaches": 0, "by_vaccine_dose": [{"vaccine_code": "BCG"}]}

    def fetch_districts(self, *, district_id, limit):
        return [{"district_id": district_id or "D001", "total_doses": 10}]

    def fetch_district_detail(self, district_id):
        return [{"vaccine_code": "BCG", "dose_no": 1, "dose_count": 10}]

    def fetch_facilities(self, *, district_id, cursor, limit):
        return [{"facility_id": "F0001", "district_id": district_id or "D001", "records_synced": 10, "last_sync_at": None}]

    def fetch_rejects(self, limit):
        return {"SCHEMA_INVALID": 1}, [{"reject_id": "1"}]

    def fetch_cold_chain_alerts(self, *, district_id, limit):
        return [{"sensor_id": "SENS-0001", "district_id": district_id or "D001"}]

    def fetch_audit_logs(self, limit):
        return [{"actor_id": "analyst_national"}]


class _DictCache:
    def __init__(self) -> None:
        self.data = {}

    def get(self, key: str):
        return self.data.get(key)

    def setex(self, key: str, ttl_sec: int, value: str) -> None:
        self.data[key] = value


class _RecordingAudit:
    def __init__(self) -> None:
        self.entries = []

    def record(self, entry: AuditEntry) -> None:
        self.entries.append(entry)


class ReadGatewayTests(unittest.TestCase):
    def setUp(self) -> None:
        self.store = _FakeReadStore()
        self.cache = _DictCache()
        self.audit = _RecordingAudit()
        self.gw = ReadGateway(store=self.store, cache=self.cache, audit=self.audit)
        self.analyst = Actor("a1", ROLE_ANALYST, None)
        self.officer = Actor("o1", ROLE_OFFICER, "D001")
        self.public = Actor("p1", ROLE_PUBLIC, None)
        self.unknown = Actor("u1", "SHADOW_ROLE", None)

    def test_public_viewer_blocked_from_alerts_and_facilities_and_audited(self) -> None:
        self.gw.national_summary(self.public)
        self.gw.list_districts(self.public)
        self.gw.district_detail(self.public, district_id="D002")
        for call in (
            lambda: self.gw.list_facilities(self.public),
            lambda: self.gw.cold_chain_alerts(self.public),
            lambda: self.gw.recent_rejects(self.public),
            lambda: self.gw.audit_logs(self.public),
        ):
            with self.assertRaises(AccessDeniedError):
                call()
        denied = [e for e in self.audit.entries if (e.district_scope or "").startswith("DENIED:")]
        self.assertEqual(len(denied), 4)
        self.assertEqual({e.endpoint for e in denied}, {"/v1/facilities", "/v1/alerts/cold-chain", "/v1/rejects", "/v1/audit-logs"})

    def test_unknown_role_fails_closed_everywhere_and_audit_logs_read_is_audited(self) -> None:
        for call in (
            lambda: self.gw.national_summary(self.unknown),
            lambda: self.gw.list_districts(self.unknown),
            lambda: self.gw.district_detail(self.unknown, district_id="D001"),
            lambda: self.gw.list_facilities(self.unknown),
            lambda: self.gw.cold_chain_alerts(self.unknown),
            lambda: self.gw.recent_rejects(self.unknown),
            lambda: self.gw.audit_logs(self.unknown),
        ):
            with self.assertRaises(AccessDeniedError):
                call()
        self.assertEqual(len(self.audit.entries), 7)

        self.gw.audit_logs(self.analyst)
        self.assertEqual(self.audit.entries[-1].endpoint, "/v1/audit-logs")
        self.assertEqual(self.audit.entries[-1].district_scope, "NATIONAL")

    def test_officer_scoped_to_assigned_district(self) -> None:
        self.assertEqual(self.gw.list_districts(self.officer)["scope"], "D001")
        with self.assertRaises(AccessDeniedError):
            self.gw.district_detail(self.officer, district_id="D002")
        with self.assertRaises(AccessDeniedError):
            self.gw.list_facilities(Actor("o_bad", ROLE_OFFICER, None))

    def test_corrupt_cache_entry_falls_back_to_miss_and_single_flight_evicts_locks(self) -> None:
        self.cache.data["nidh:national_summary"] = "{not-valid-json"
        res = self.gw.national_summary(self.analyst)
        self.assertFalse(res["cache_hit"])
        self.assertTrue(self.gw.national_summary(self.analyst)["cache_hit"])

        slow_store = _FakeReadStore(delay_sec=0.05)
        slow_gw = ReadGateway(store=slow_store, cache=_DictCache(), audit=self.audit)
        threads = [threading.Thread(target=slow_gw.national_summary, args=(self.analyst,)) for _ in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(slow_store.national_calls, 1)
        self.assertEqual(slow_gw.locks.active_count(), 0)

    def test_queued_audit_sink_counts_drops_and_drains_on_close(self) -> None:
        gate = threading.Event()
        written = []
        dropped = [0]

        def writer(batch):
            gate.wait(timeout=2.0)
            written.extend(batch)

        sink = QueuedAuditSink(writer, maxsize=2, poll_timeout_sec=0.02, on_dropped=lambda: dropped.__setitem__(0, dropped[0] + 1))
        for i in range(10):
            sink.record(AuditEntry(f"a{i}", ROLE_ANALYST, "NATIONAL", "/v1/audit-logs", 1))
        gate.set()
        sink.close(timeout_sec=2.0)
        self.assertGreater(dropped[0], 0)
        self.assertEqual(len(written) + dropped[0], 10)


if __name__ == "__main__":
    unittest.main()
