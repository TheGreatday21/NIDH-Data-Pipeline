"""Pure-stdlib Annex C reconciliation evaluator separated from container-exec queries."""

import json
from pathlib import Path
import time
from typing import Any, Callable, Dict, List, Optional, Protocol, Sequence, Set, Tuple


class ClusterQueryAdapter(Protocol):
    def get_vacc_lag(self) -> int: ...
    def fetch_vacc_record_ids(self) -> Set[str]: ...
    def fetch_rejected_records(self) -> Tuple[Set[str], Dict[str, int]]: ...
    def fetch_duplicate_counts(self) -> Tuple[int, int]: ...
    def fetch_children_profiles(self, child_ids: Sequence[str]) -> Dict[str, Dict[str, str]]: ...


def load_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    rows: List[Dict[str, Any]] = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            stripped = line.strip()
            if stripped:
                rows.append(json.loads(stripped))
    return rows


def wait_for_drain(
    get_lag: Callable[[], int],
    *,
    timeout_sec: int = 120,
    poll_interval_sec: float = 2.0,
    sleep_fn: Callable[[float], None] = time.sleep,
    monotonic: Callable[[], float] = time.monotonic,
    log_fn: Callable[[str], None] = lambda msg: print(msg, flush=True),
) -> int:
    started = monotonic()
    while monotonic() - started < timeout_sec:
        lag = get_lag()
        if lag == 0:
            sleep_fn(poll_interval_sec)
            if get_lag() == 0:
                return 0
        log_fn(f"[reconcile] Waiting for cg-vacc queue lag to drain (current lag={lag})...")
        sleep_fn(poll_interval_sec)
    return get_lag()


def evaluate_reconciliation(
    *,
    log_dir: str,
    final_lag: int,
    sent_rows: Sequence[Dict[str, Any]],
    ack_rows: Sequence[Dict[str, Any]],
    db_ids: Set[str],
    rej_ids: Set[str],
    rej_counts: Dict[str, int],
    dup_rids: int,
    dup_doses: int,
    global_phantom_check: bool = False,
    expected_conflicts: Optional[Sequence[Dict[str, str]]] = None,
    actual_profiles: Optional[Dict[str, Dict[str, str]]] = None,
) -> Tuple[Dict[str, Any], bool]:
    """Compute Annex C counts and fail-closed pass/fail verdict."""
    norm_db = {rid.lower() for rid in db_ids}
    norm_rej = {rid.lower() for rid in rej_ids}
    sent_ids = {str(r["record_id"]).lower() for r in sent_rows if r.get("record_id")}
    acked_valid = {str(r["record_id"]).lower() for r in ack_rows if r.get("record_id") and r.get("expect_valid", True)}
    acked_expected_reject = {
        str(r["record_id"]).lower() for r in ack_rows if r.get("record_id") and not r.get("expect_valid", True)
    }

    missing_valid = acked_valid - norm_db
    unexpected_valid_rejected = sorted(missing_valid & norm_rej)
    lost_valid = sorted(missing_valid)
    unaccounted_rejects = sorted(acked_expected_reject - norm_rej)
    phantom = sorted(norm_db - sent_ids) if global_phantom_check else []

    report: Dict[str, Any] = {
        "log_dir": log_dir,
        "final_kafka_lag": final_lag,
        "sent_unique_ids": len(sent_ids),
        "acked_valid_unique_ids": len(acked_valid),
        "db_total_rows": len(norm_db),
        "lost_acknowledged_ids": len(lost_valid),
        "unexpected_valid_rejected_ids": len(unexpected_valid_rejected),
        "phantom_ids": len(phantom),
        "logical_duplicate_record_ids": dup_rids,
        "logical_duplicate_doses": dup_doses,
        "expected_rejects_unaccounted": len(unaccounted_rejects),
        "rejected_records_by_reason": dict(rej_counts),
    }

    conflicts_ok = True
    if expected_conflicts is not None:
        profiles = actual_profiles or {}
        matched = sum(
            1
            for exp in expected_conflicts
            if (act := profiles.get(exp["child_id"])) is not None
            and act.get("contact") == exp["expected_contact"]
            and act.get("birth") == exp["expected_birth"]
            and act.get("home_facility") == exp["expected_home_facility"]
        )
        report["e6_conflicts_checked"] = len(expected_conflicts)
        report["e6_conflicts_matched_policy"] = matched
        conflicts_ok = matched == len(expected_conflicts)

    passed = (
        final_lag == 0
        and report["lost_acknowledged_ids"] == 0
        and report["unexpected_valid_rejected_ids"] == 0
        and report["phantom_ids"] == 0
        and report["logical_duplicate_record_ids"] == 0
        and report["logical_duplicate_doses"] == 0
        and report["expected_rejects_unaccounted"] == 0
        and conflicts_ok
    )
    return report, passed


def reconcile_directory(
    log_dir: Path,
    adapter: ClusterQueryAdapter,
    *,
    drain_timeout: int = 120,
    global_phantom_check: bool = False,
) -> Tuple[Dict[str, Any], bool]:
    final_lag = wait_for_drain(adapter.get_vacc_lag, timeout_sec=drain_timeout)
    print(f"[reconcile] Queue lag after drain: {final_lag}")

    sent_rows = load_jsonl(log_dir / "sent.jsonl")
    ack_rows = load_jsonl(log_dir / "ack.jsonl")
    db_ids = adapter.fetch_vacc_record_ids()
    rej_ids, rej_counts = adapter.fetch_rejected_records()
    dup_rids, dup_doses = adapter.fetch_duplicate_counts()

    e6_path = log_dir / "e6_expected_conflicts.json"
    expected_conflicts = json.loads(e6_path.read_text(encoding="utf-8")) if e6_path.exists() else None
    actual_profiles = (
        adapter.fetch_children_profiles([entry["child_id"] for entry in expected_conflicts])
        if expected_conflicts
        else None
    )

    report, passed = evaluate_reconciliation(
        log_dir=str(log_dir),
        final_lag=final_lag,
        sent_rows=sent_rows,
        ack_rows=ack_rows,
        db_ids=db_ids,
        rej_ids=rej_ids,
        rej_counts=rej_counts,
        dup_rids=dup_rids,
        dup_doses=dup_doses,
        global_phantom_check=global_phantom_check,
        expected_conflicts=expected_conflicts,
        actual_profiles=actual_profiles,
    )
    (log_dir / "reconciliation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report, passed
