from pathlib import Path
import tempfile
import unittest

import tests  # noqa: F401
from reconciler import evaluate_reconciliation
import telemetry_csv
from workload_harness import AnnexCLogger, RateSegment, send_batch, target_rate_at


class HarnessReconcilerTelemetryTests(unittest.TestCase):
    def test_reconciler_fails_when_valid_acked_event_is_only_in_reject_store(self) -> None:
        report, passed = evaluate_reconciliation(
            log_dir="tmp",
            final_lag=0,
            sent_rows=[{"record_id": "AAA"}, {"record_id": "BBB"}],
            ack_rows=[{"record_id": "AAA", "expect_valid": True}, {"record_id": "BBB", "expect_valid": True}],
            db_ids={"aaa"},
            rej_ids={"bbb"},
            rej_counts={"SCHEMA_INVALID": 1},
            dup_rids=0,
            dup_doses=0,
        )
        self.assertFalse(passed)
        self.assertEqual(report["lost_acknowledged_ids"], 1)
        self.assertEqual(report["unexpected_valid_rejected_ids"], 1)

    def test_reconciler_allows_profile_conflict_audit_row_when_event_is_in_db_and_gates_e6(self) -> None:
        expected = [{"child_id": "SYN-0000000001", "expected_contact": "A", "expected_birth": "2025-06", "expected_home_facility": "F2"}]
        _, passed_ok = evaluate_reconciliation(
            log_dir="tmp",
            final_lag=0,
            sent_rows=[{"record_id": "r1"}],
            ack_rows=[{"record_id": "r1", "expect_valid": True}],
            db_ids={"r1"},
            rej_ids={"r1"},
            rej_counts={"PROFILE_CONFLICT_SUPERSEDED": 1},
            dup_rids=0,
            dup_doses=0,
            expected_conflicts=expected,
            actual_profiles={"SYN-0000000001": {"contact": "A", "birth": "2025-06", "home_facility": "F2"}},
        )
        self.assertTrue(passed_ok)

        report_bad, passed_bad = evaluate_reconciliation(
            log_dir="tmp",
            final_lag=0,
            sent_rows=[{"record_id": "r1"}],
            ack_rows=[{"record_id": "r1", "expect_valid": True}],
            db_ids={"r1"},
            rej_ids=set(),
            rej_counts={},
            dup_rids=0,
            dup_doses=0,
            expected_conflicts=expected,
            actual_profiles={"SYN-0000000001": {"contact": "WRONG", "birth": "2025-06", "home_facility": "F2"}},
        )
        self.assertFalse(passed_bad)
        self.assertEqual(report_bad["e6_conflicts_matched_policy"], 0)

    def test_rate_segment_and_send_batch_retries(self) -> None:
        seg = RateSegment("ramp", 100.0, 20.0, 120.0)
        self.assertEqual(target_rate_at(seg, 0.0), 20.0)
        self.assertEqual(target_rate_at(seg, 50.0), 70.0)
        self.assertEqual(target_rate_at(seg, 150.0), 120.0)

        responses = [
            (503, {"detail": "busy"}, 12.0),
            (202, {"acked_record_ids": ["r1"], "handled_by": "ingest-1"}, 8.0),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            logger = AnnexCLogger(Path(tmp))
            st, _, _, retries = send_batch(
                "https://example.test",
                "k",
                {"batch_no": "B1", "records": [{"record_id": "r1"}]},
                logger,
                max_retries=2,
                transport=lambda *_a: responses.pop(0),
                sleep_fn=lambda _s: None,
            )
            logger.close()
            self.assertEqual((st, retries), (202, 1))
            self.assertEqual(len((Path(tmp) / "ack.jsonl").read_text(encoding="utf-8").splitlines()), 1)

    def test_telemetry_csv_filters_negative_prometheus_sentinels(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            lag_csv = Path(tmp) / "kafka_lag.csv"
            lag_csv.write_text(
                "ts_utc,vacc_lag,sensor_lag,live_db_nodes\n"
                "t1,-1,-1,-1\n"
                "t2,12,0,3\n"
                "t3,4,2,0\n",
                encoding="utf-8",
            )
            lag = telemetry_csv.parse_kafka_lag(lag_csv)
            self.assertEqual(lag["max_vacc_lag"], 12)
            self.assertEqual(lag["end_vacc_lag"], 4)
            self.assertEqual(lag["min_live_db_nodes"], 0)

            stats_csv = Path(tmp) / "docker_stats.csv"
            stats_csv.write_text(
                "ts_utc,container,cpu_pct,mem_mib\n"
                "t1,nidh-vacc-processor,10.0,100.0\n"
                "t1,nidh-vacc-processor-2,15.5,110.0\n",
                encoding="utf-8",
            )
            stats = telemetry_csv.parse_docker_stats(stats_csv)
            self.assertEqual(stats["containers_seen"], 2)
            self.assertEqual(stats["peak_total_cpu_pct"], 25.5)


if __name__ == "__main__":
    unittest.main()
