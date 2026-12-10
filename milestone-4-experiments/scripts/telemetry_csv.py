"""Shared CSV telemetry parsers filtering Prometheus -1 query-failure sentinels."""

from collections import defaultdict
import csv
from pathlib import Path
from typing import Any, Dict, List


def _parse_non_negative_ints(rows: List[Dict[str, str]], column: str) -> List[int]:
    values: List[int] = []
    for row in rows:
        raw = row.get(column)
        if raw in (None, ""):
            continue
        try:
            val = int(float(raw))
        except ValueError:
            continue
        if val >= 0:
            values.append(val)
    return values


def parse_kafka_lag(csv_path: Path) -> Dict[str, Any]:
    if not csv_path.exists():
        return {"rows": 0}
    with csv_path.open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        return {"rows": 0}
    vacc_lag = _parse_non_negative_ints(rows, "vacc_lag")
    sensor_lag = _parse_non_negative_ints(rows, "sensor_lag")
    live_db = _parse_non_negative_ints(rows, "live_db_nodes")
    return {
        "rows": len(rows),
        "ts_first": rows[0].get("ts_utc", ""),
        "ts_last": rows[-1].get("ts_utc", ""),
        "max_vacc_lag": max(vacc_lag) if vacc_lag else None,
        "end_vacc_lag": vacc_lag[-1] if vacc_lag else None,
        "max_sensor_lag": max(sensor_lag) if sensor_lag else None,
        "end_sensor_lag": sensor_lag[-1] if sensor_lag else None,
        "min_live_db_nodes": min(live_db) if live_db else None,
        "max_live_db_nodes": max(live_db) if live_db else None,
    }


def parse_docker_stats(csv_path: Path) -> Dict[str, Any]:
    if not csv_path.exists():
        return {"samples": 0}
    with csv_path.open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        return {"samples": 0}

    by_ts: Dict[str, List[Any]] = defaultdict(lambda: [0.0, 0.0, set()])
    cont_max_cpu: Dict[str, float] = defaultdict(float)
    for row in rows:
        ts = row.get("ts_utc", "")
        container = row.get("container", "")
        try:
            cpu = float(row["cpu_pct"])
            mem = float(row["mem_mib"])
        except (KeyError, TypeError, ValueError):
            continue
        by_ts[ts][0] += cpu
        by_ts[ts][1] += mem
        by_ts[ts][2].add(container)
        if cpu > cont_max_cpu[container]:
            cont_max_cpu[container] = cpu

    if not by_ts:
        return {"samples": 0}

    totals_cpu = [entry[0] for entry in by_ts.values()]
    totals_mem = [entry[1] for entry in by_ts.values()]
    db_counts = [sum(1 for name in entry[2] if name.startswith("nidh-db-")) for entry in by_ts.values()]
    top_cpu = sorted(cont_max_cpu.items(), key=lambda pair: -pair[1])
    return {
        "samples": len(by_ts),
        "containers_seen": len(cont_max_cpu),
        "min_db_seen_in_stats": min(db_counts),
        "max_db_seen_in_stats": max(db_counts),
        "peak_total_mem_mib": round(max(totals_mem), 1),
        "mean_total_mem_mib": round(sum(totals_mem) / len(totals_mem), 1),
        "peak_total_cpu_pct": round(max(totals_cpu), 1),
        "mean_total_cpu_pct": round(sum(totals_cpu) / len(totals_cpu), 1),
        "top_cpu_container": top_cpu[0][0] if top_cpu else "",
        "top_cpu_pct": round(top_cpu[0][1], 2) if top_cpu else None,
        "top_cpu_containers": top_cpu[:5],
        "db1_max_cpu_pct": round(cont_max_cpu.get("nidh-db-1", 0.0), 2),
        "db2_max_cpu_pct": round(cont_max_cpu.get("nidh-db-2", 0.0), 2),
        "db3_max_cpu_pct": round(cont_max_cpu.get("nidh-db-3", 0.0), 2),
        "broker1_max_cpu_pct": round(cont_max_cpu.get("nidh-broker-1", 0.0), 2),
        "read_api_max_cpu_pct": round(cont_max_cpu.get("nidh-read-api", 0.0), 2),
        "ingest2_max_cpu_pct": round(cont_max_cpu.get("nidh-ingest-2", 0.0), 2),
    }
