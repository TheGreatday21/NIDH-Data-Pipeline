#!/usr/bin/env python3
"""CLI entrypoint and docker-exec cluster query adapter for Annex C reconciliation."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
from typing import Dict, Sequence, Set, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reconciler import reconcile_directory


class DockerClusterAdapter:
    def __init__(
        self,
        db_containers: Sequence[str] = ("nidh-db-1", "nidh-db-2", "nidh-db-3"),
        broker_containers: Sequence[str] = ("nidh-broker-1", "nidh-broker-2", "nidh-broker-3"),
        consumer_group: str = "cg-vacc",
        topic: str = "vaccination-events",
    ) -> None:
        self._dbs = tuple(db_containers)
        self._brokers = tuple(broker_containers)
        self._group = consumer_group
        self._topic = topic

    def run_sql(self, sql: str) -> str:
        for container in self._dbs:
            try:
                proc = subprocess.run(
                    ["docker", "exec", container, "/cockroach/cockroach", "sql", "--insecure", "--format=tsv", "-d", "nidh", "-e", sql],
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                if proc.returncode == 0:
                    return proc.stdout.strip()
            except subprocess.TimeoutExpired:
                continue
        raise RuntimeError(f"Could not execute SQL against any CockroachDB node ({', '.join(self._dbs)})")

    def get_vacc_lag(self) -> int:
        for container in self._brokers:
            proc = subprocess.run(
                [
                    "docker", "exec", container, "/opt/kafka/bin/kafka-consumer-groups.sh",
                    "--bootstrap-server", f"{container.removeprefix('nidh-')}:29092",
                    "--describe", "--group", self._group,
                ],
                capture_output=True,
                text=True,
            )
            if proc.returncode != 0 or self._topic not in proc.stdout:
                continue
            total_lag = 0
            for line in proc.stdout.splitlines():
                parts = line.split()
                if len(parts) < 6 or parts[1] != self._topic:
                    continue
                try:
                    total_lag += int(parts[5])
                except ValueError:
                    pass
            return total_lag
        return -1

    def fetch_vacc_record_ids(self) -> Set[str]:
        out = self.run_sql("SELECT record_id FROM vaccination_events;")
        return {line.strip() for line in out.splitlines()[1:] if line.strip()}

    def fetch_rejected_records(self) -> Tuple[Set[str], Dict[str, int]]:
        out = self.run_sql("SELECT record_id, reason_code FROM rejected_records WHERE record_id IS NOT NULL;")
        rej_ids: Set[str] = set()
        rej_counts: Dict[str, int] = {}
        for line in out.splitlines()[1:]:
            parts = line.split("\t")
            if len(parts) >= 2:
                rej_ids.add(parts[0].strip())
                reason = parts[1].strip()
                rej_counts[reason] = rej_counts.get(reason, 0) + 1
        return rej_ids, rej_counts

    def fetch_duplicate_counts(self) -> Tuple[int, int]:
        rid_out = self.run_sql(
            "SELECT COUNT(*) FROM (SELECT record_id FROM vaccination_events GROUP BY record_id HAVING COUNT(*) > 1);"
        )
        dose_out = self.run_sql(
            "SELECT COUNT(*) FROM (SELECT child_id, vaccine_code, dose_no FROM vaccination_events GROUP BY child_id, vaccine_code, dose_no HAVING COUNT(*) > 1);"
        )
        return int(rid_out.splitlines()[1].strip()), int(dose_out.splitlines()[1].strip())

    def fetch_children_profiles(self, child_ids: Sequence[str]) -> Dict[str, Dict[str, str]]:
        if not child_ids:
            return {}
        escaped = ",".join("'" + cid.replace("'", "''") + "'" for cid in child_ids)
        out = self.run_sql(
            f"SELECT child_id, caregiver_contact_token, birth_year_month, home_facility_id FROM children WHERE child_id IN ({escaped});"
        )
        profiles: Dict[str, Dict[str, str]] = {}
        for line in out.splitlines()[1:]:
            parts = line.split("\t")
            if len(parts) >= 4:
                profiles[parts[0]] = {"contact": parts[1], "birth": parts[2], "home_facility": parts[3]}
        return profiles


def main() -> None:
    parser = argparse.ArgumentParser(description="NIDH Annex C Reconciliation Tool")
    parser.add_argument("--log-dir", required=True, help="Directory containing sent.jsonl and ack.jsonl")
    parser.add_argument("--drain-timeout", type=int, default=120)
    parser.add_argument("--global-phantom-check", action="store_true")
    args = parser.parse_args()

    report, passed = reconcile_directory(
        Path(args.log_dir),
        DockerClusterAdapter(),
        drain_timeout=args.drain_timeout,
        global_phantom_check=args.global_phantom_check,
    )
    print(json.dumps(report, indent=2))
    if not passed:
        print("[reconcile] FAILED Annex C integrity check!", file=sys.stderr)
        sys.exit(1)
    print("[reconcile] PASSED Annex C integrity check (Lost=0, Phantom=0, Logical Duplicates=0)!")


if __name__ == "__main__":
    main()
