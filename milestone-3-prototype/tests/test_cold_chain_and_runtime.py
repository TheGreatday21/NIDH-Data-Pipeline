from collections import defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
import unittest

import tests  # noqa: F401
from cold_chain import ColdChainBatchEngine, ColdChainMutations, OpenAlert
from nidh_contract.cold_chain import encode_cold_chain_reading
from worker_runtime import BatchOutcome, LockedJsonlSink, StreamWorkerConfig, StreamWorkerRuntime


class InMemoryColdChainStore:
    def __init__(self) -> None:
        self.readings = []
        self.alerts = {}
        self.outbox = []

    def load_open_alerts(self, sensor_ids):
        return {
            al.sensor_id: al
            for al in self.alerts.values()
            if al.sensor_id in sensor_ids and al.state == "OPEN"
        }

    def commit_mutations(self, m: ColdChainMutations) -> None:
        self.readings.extend(m.readings)
        for aid, sid, fid, did, extreme, state, ref in m.new_alerts:
            self.alerts[aid] = OpenAlert(aid, sid, fid, did, extreme, ref, state)
        for extreme, aid in m.updated_alerts:
            self.alerts[aid].extreme_temp_c = extreme
        for aid in m.resolved_alert_ids:
            self.alerts[aid].state = "RESOLVED"
        self.outbox.extend(m.outbox_rows)


class _RetryableError(RuntimeError):
    pass


class _FakeConsumer:
    def __init__(self, batches, events) -> None:
        self._batches = list(batches)
        self._events = events
        self.commits = 0

    def poll_batch(self, max_messages, timeout_sec):
        return self._batches.pop(0) if self._batches else []

    def commit(self) -> None:
        self.commits += 1
        self._events.append("offset_commit")

    def close(self) -> None:
        pass


class _FakeTxRunner:
    def __init__(self, outcomes, events) -> None:
        self._outcomes = list(outcomes)
        self._events = events
        self.resets = 0

    def run(self, fn):
        action = self._outcomes.pop(0)
        result = fn(None)
        if isinstance(action, BaseException):
            self._events.append(f"rollback:{type(action).__name__}")
            raise action
        self._events.append("db_commit")
        return result

    def reset(self) -> None:
        self.resets += 1

    def close(self) -> None:
        pass


class _ListSink:
    def __init__(self, label, events) -> None:
        self.items = []
        self._label = label
        self._events = events

    def write_many(self, entries) -> None:
        self._events.append(self._label)
        self.items.extend(entries)


class ColdChainAndRuntimeTests(unittest.TestCase):
    def test_peak_excursion_preserved_for_heat_and_freeze_and_bad_timestamp_quarantined(self) -> None:
        t0 = datetime(2026, 12, 1, 10, 0, 0, tzinfo=timezone.utc)
        store = InMemoryColdChainStore()
        engine = ColdChainBatchEngine()

        def msg(sid: str, temp: float, dist=None) -> bytes:
            _, raw = encode_cold_chain_reading(
                sensor_id=sid, facility_id="F0001", district_id=dist, ts=t0.isoformat(), temp_c=temp, server_dt=t0
            )
            return raw

        bad = json.dumps({"sensor_id": "S1", "facility_id": "F0001", "ts": "bad-ts", "temp_c": 12.0}).encode()
        out = engine.process([msg("S1", 11.4), msg("S1", 14.5), msg("S1", 8.2), msg("S2", -3.0), msg("S2", 0.5), bad], store, t0)
        by_sensor = {al.sensor_id: al for al in store.alerts.values()}
        self.assertEqual(by_sensor["S1"].extreme_temp_c, 14.5)
        self.assertEqual(by_sensor["S1"].district_id, "UNKNOWN")
        self.assertEqual(by_sensor["S2"].extreme_temp_c, -3.0)
        self.assertEqual(out.counters[("invalid", ())], 1)
        self.assertEqual(len(out.poison), 1)

        engine.process([msg("S1", 5.0)], store, t0)
        self.assertEqual(by_sensor["S1"].state, "RESOLVED")

    def test_runtime_barrier_order_and_single_metric_count_on_retry(self) -> None:
        t0 = datetime(2026, 12, 1, 10, 0, 0, tzinfo=timezone.utc)
        events = []
        totals = defaultdict(int)
        consumer = _FakeConsumer([[b"one"]], events)
        tx = _FakeTxRunner([_RetryableError("conflict"), "ok"], events)
        notif = _ListSink("notify", events)
        poison = _ListSink("poison", events)

        def handler(_msgs, _store, _now):
            out = BatchOutcome()
            out.inc("profile_merges", 1, outcome="server_ts_win")
            out.notifications.append({"message": "hi"})
            return out

        def apply_metrics(out: BatchOutcome) -> None:
            events.append("metrics")
            for k, v in out.counters.items():
                totals[k] += v

        runtime = StreamWorkerRuntime(
            config=StreamWorkerConfig(name="test", topic="t", max_transient_retries=3),
            consumer=consumer,
            tx_runner=tx,
            handler=handler,
            notification_sink=notif,
            poison_sink=poison,
            apply_metrics=apply_metrics,
            retryable_tx_errors=(_RetryableError,),
            clock=lambda: t0,
            sleep_fn=lambda _s: None,
            log_fn=lambda _m: None,
        )
        self.assertEqual(runtime.process_once(), "committed")
        self.assertEqual(events, ["rollback:_RetryableError", "db_commit", "offset_commit", "metrics", "notify"])
        self.assertEqual(totals[("profile_merges", (("outcome", "server_ts_win"),))], 1)
        self.assertEqual(len(notif.items), 1)
        self.assertEqual(poison.items, [])

    def test_runtime_quarantines_non_retryable_error_and_advances_offset(self) -> None:
        t0 = datetime(2026, 12, 1, 10, 0, 0, tzinfo=timezone.utc)
        events = []
        consumer = _FakeConsumer([[b"bad-row"]], events)
        tx = _FakeTxRunner([ValueError("bad timestamptz")], events)
        poison = _ListSink("poison", events)

        runtime = StreamWorkerRuntime(
            config=StreamWorkerConfig(name="sensor", topic="sensor-readings"),
            consumer=consumer,
            tx_runner=tx,
            handler=lambda _m, _s, _n: BatchOutcome(),
            notification_sink=_ListSink("notify", events),
            poison_sink=poison,
            clock=lambda: t0,
            sleep_fn=lambda _s: None,
            log_fn=lambda _m: None,
        )
        self.assertEqual(runtime.process_once(), "quarantined")
        self.assertEqual(consumer.commits, 1)
        self.assertEqual(len(poison.items), 1)
        self.assertIn("ValueError", poison.items[0]["reason"])

    def test_locked_jsonl_sink_appends_parseable_lines(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "mock_sms.log"
            LockedJsonlSink(str(path)).write_many([{"a": 1}, {"b": 2}])
            rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(rows, [{"a": 1}, {"b": 2}])


if __name__ == "__main__":
    unittest.main()
