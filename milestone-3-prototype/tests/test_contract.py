from datetime import datetime, timedelta, timezone
import json
import re
import unittest

from tests import M3_ROOT
from nidh_contract.cold_chain import UNKNOWN_DISTRICT, decode_cold_chain_reading, normalize_district
from nidh_contract.vaccination import (
    CLOCK_STATUS_SKEW_ADJUSTED,
    DOSE_MAX,
    DOSE_MIN,
    POISON_PARTITION_KEY,
    VALID_VACCINES,
    assess_clock_skew,
    decode_vaccination_envelope,
    encode_vaccination_event,
    vaccination_partition_key,
)


class StreamContractTests(unittest.TestCase):
    def test_clock_skew_rounding_boundary_preserves_skew_adjusted_status(self) -> None:
        server_dt = datetime(2026, 12, 1, 12, 0, 0, tzinfo=timezone.utc)
        send_dt = server_dt + timedelta(seconds=300.0004)
        skew = assess_clock_skew(send_dt, server_dt, tolerance_sec=300.0)
        self.assertTrue(skew.flagged)
        self.assertEqual(skew.envelope_skew_sec, 300.0)
        self.assertEqual(skew.status, CLOCK_STATUS_SKEW_ADJUSTED)

        _, raw = encode_vaccination_event(
            batch_no="B1",
            device_id="DEV-1",
            facility_id="F0001",
            district_id="D001",
            device_send_ts=send_dt.isoformat(),
            server_dt=server_dt,
            skew=skew,
            source_channel="TABLET_BATCH",
            record_count_in_batch=1,
            record={"record_id": "abc", "child_id": "SYN-0000000001"},
        )
        decoded = decode_vaccination_envelope(raw, server_dt, tolerance_sec=300.0)
        self.assertEqual(decoded["clock_status"], CLOCK_STATUS_SKEW_ADJUSTED)

    def test_partition_key_defaults_blank_child_to_poison(self) -> None:
        self.assertEqual(vaccination_partition_key(""), POISON_PARTITION_KEY.encode("utf-8"))
        self.assertEqual(vaccination_partition_key(None), POISON_PARTITION_KEY.encode("utf-8"))
        self.assertEqual(vaccination_partition_key("   "), POISON_PARTITION_KEY.encode("utf-8"))
        self.assertEqual(vaccination_partition_key("SYN-0000000001"), b"SYN-0000000001")

    def test_cold_chain_district_and_timestamp_validation(self) -> None:
        now = datetime(2026, 12, 1, 12, 0, 0, tzinfo=timezone.utc)
        self.assertEqual(normalize_district(None), UNKNOWN_DISTRICT)
        self.assertEqual(normalize_district("  "), UNKNOWN_DISTRICT)
        self.assertEqual(normalize_district("D042"), "D042")

        bad_ts = json.dumps({"sensor_id": "S1", "facility_id": "F1", "ts": "not-a-date", "temp_c": 5.0}).encode()
        with self.assertRaises(ValueError):
            decode_cold_chain_reading(bad_ts, now)

        bool_temp = json.dumps({"sensor_id": "S1", "facility_id": "F1", "ts": now.isoformat(), "temp_c": True}).encode()
        with self.assertRaises(ValueError):
            decode_cold_chain_reading(bool_temp, now)

    def test_init_sql_matches_contract_constants(self) -> None:
        sql = (M3_ROOT / "db" / "init.sql").read_text(encoding="utf-8")
        enum_match = re.search(r"chk_vaccine_enum CHECK \(vaccine_code IN \(([^)]+)\)\)", sql)
        self.assertIsNotNone(enum_match)
        sql_vaccines = tuple(v.strip().strip("'") for v in enum_match.group(1).split(","))
        self.assertEqual(sql_vaccines, VALID_VACCINES)
        self.assertIn(f"CHECK (dose_no BETWEEN {DOSE_MIN} AND {DOSE_MAX})", sql)
        self.assertNotIn("DEFAULT 'D001'", sql)
        self.assertNotIn("latest_temp_c", sql)


if __name__ == "__main__":
    unittest.main()
