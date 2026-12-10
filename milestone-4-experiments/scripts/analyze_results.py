#!/usr/bin/env python3
"""
NIDH Milestone 4 Honest Results Analyzer & SVG Chart Generator (Stdlib Only)
----------------------------------------------------------------------------
Reads ONLY real measurement files under `milestone-4-experiments/results/` (or `--results-dir`).
Never invents or fabricates numbers: missing runs are reported explicitly as PENDING.
Generates:
  - `results/measured_summary.json`
  - Clean SVG charts under `charts/` for whichever experiments have measured CSV/JSON data.
  - Prints a Markdown-ready summary report of all Measured numbers and Calculated spreads.
"""

import argparse
import csv
import json
from pathlib import Path
import statistics
import sys
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import telemetry_csv


def load_json(path: Path) -> Optional[Dict[str, Any]]:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def parse_docker_stats(csv_path: Path) -> Dict[str, Any]:
    parsed = telemetry_csv.parse_docker_stats(csv_path)
    if parsed.get("samples", 0) == 0:
        return {}
    return {
        "peak_total_mem_mib": parsed["peak_total_mem_mib"],
        "mean_total_mem_mib": parsed["mean_total_mem_mib"],
        "peak_total_cpu_pct": parsed["peak_total_cpu_pct"],
        "mean_total_cpu_pct": parsed["mean_total_cpu_pct"],
        "top_cpu_containers": parsed["top_cpu_containers"],
    }


def parse_max_lag(csv_path: Path) -> Dict[str, int]:
    parsed = telemetry_csv.parse_kafka_lag(csv_path)
    if parsed.get("rows", 0) == 0:
        return {}
    return {
        "max_vacc_lag": parsed["max_vacc_lag"] if parsed["max_vacc_lag"] is not None else 0,
        "max_sensor_lag": parsed["max_sensor_lag"] if parsed["max_sensor_lag"] is not None else 0,
        "min_live_db_nodes": parsed["min_live_db_nodes"] if parsed["min_live_db_nodes"] is not None else -1,
    }


def write_line_svg(
    out_path: Path,
    title: str,
    x_label: str,
    y_label: str,
    series: List[Tuple[str, str, List[Tuple[float, float]]]],
    sla_line: Optional[Tuple[float, str]] = None,
) -> None:
    """Writes a clean, self-contained SVG chart with zero external plotting dependencies."""
    w, h = 840, 380
    ml, mr, mt, mb = 72, 30, 50, 62
    pw, ph = w - ml - mr, h - mt - mb

    all_x = [x for _, _, pts in series for x, _ in pts]
    all_y = [y for _, _, pts in series for _, y in pts]
    if sla_line:
        all_y.append(sla_line[0])
    if not all_x or not all_y:
        return

    xmin, xmax = min(all_x), max(all_x)
    ymin, ymax = 0.0, max(all_y) * 1.15
    if xmax <= xmin:
        xmax = xmin + 1.0
    if ymax <= ymin:
        ymax = 1.0

    def sx(x: float) -> float:
        return ml + (x - xmin) / (xmax - xmin) * pw

    def sy(y: float) -> float:
        return mt + ph - (y - ymin) / (ymax - ymin) * ph

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="{w/2}" y="26" text-anchor="middle" font-family="sans-serif" font-size="15" font-weight="bold" fill="#1b365d">{title}</text>',
    ]
    # Grid & Y ticks
    for i in range(6):
        yv = ymin + (ymax - ymin) * i / 5.0
        yp = sy(yv)
        lines.append(f'<line x1="{ml}" y1="{yp:.1f}" x2="{ml+pw}" y2="{yp:.1f}" stroke="#e9ecef" stroke-width="1"/>')
        lines.append(f'<text x="{ml-8}" y="{yp+4:.1f}" text-anchor="end" font-family="sans-serif" font-size="11" fill="#495057">{yv:.1f}</text>')
    # X ticks
    for i in range(6):
        xv = xmin + (xmax - xmin) * i / 5.0
        xp = sx(xv)
        lines.append(f'<line x1="{xp:.1f}" y1="{mt}" x2="{xp:.1f}" y2="{mt+ph}" stroke="#f1f3f5" stroke-width="1"/>')
        lines.append(f'<text x="{xp:.1f}" y="{mt+ph+18}" text-anchor="middle" font-family="sans-serif" font-size="11" fill="#495057">{xv:.0f}</text>')

    # Axes
    lines.append(f'<line x1="{ml}" y1="{mt}" x2="{ml}" y2="{mt+ph}" stroke="#343a40" stroke-width="1.5"/>')
    lines.append(f'<line x1="{ml}" y1="{mt+ph}" x2="{ml+pw}" y2="{mt+ph}" stroke="#343a40" stroke-width="1.5"/>')
    lines.append(f'<text x="{ml+pw/2}" y="{h-12}" text-anchor="middle" font-family="sans-serif" font-size="12" fill="#212529">{x_label}</text>')
    lines.append(f'<text x="18" y="{mt+ph/2}" text-anchor="middle" font-family="sans-serif" font-size="12" fill="#212529" transform="rotate(-90 18 {mt+ph/2})">{y_label}</text>')

    if sla_line:
        yp = sy(sla_line[0])
        lines.append(f'<line x1="{ml}" y1="{yp:.1f}" x2="{ml+pw}" y2="{yp:.1f}" stroke="#d62828" stroke-width="1.5" stroke-dasharray="6,4"/>')
        lines.append(f'<text x="{ml+pw-4}" y="{yp-5:.1f}" text-anchor="end" font-family="sans-serif" font-size="11" fill="#d62828">{sla_line[1]}</text>')

    # Data series + legend
    lx = ml + 10
    for name, color, pts in series:
        if not pts:
            continue
        path_d = " ".join(f"{'M' if idx == 0 else 'L'}{sx(x):.1f},{sy(y):.1f}" for idx, (x, y) in enumerate(pts))
        lines.append(f'<path d="{path_d}" fill="none" stroke="{color}" stroke-width="2.2"/>')
        lines.append(f'<rect x="{lx}" y="{mt+6}" width="12" height="10" fill="{color}"/>')
        lines.append(f'<text x="{lx+16}" y="{mt+15}" font-family="sans-serif" font-size="11" fill="#212529">{name}</text>')
        lx += len(name) * 7 + 36

    lines.append("</svg>")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    p = argparse.ArgumentParser(description="Analyze Milestone 4 real experiment logs")
    p.add_argument("--results-dir", default="results")
    p.add_argument("--charts-dir", default="charts")
    args = p.parse_args()

    base = Path(__file__).resolve().parent.parent
    rdir = base / args.results_dir
    cdir = base / args.charts_dir
    cdir.mkdir(parents=True, exist_ok=True)

    summary: Dict[str, Any] = {}

    # 1. E1 Baseline (3 runs)
    e1_runs = []
    for i in (1, 2, 3):
        d = rdir / f"e1_run{i}"
        s = load_json(d / "summary.json")
        if s:
            s["reconciliation"] = load_json(d / "reconciliation.json")
            s["resources"] = parse_docker_stats(d / "docker_stats.csv")
            s["lag_stats"] = parse_max_lag(d / "kafka_lag.csv")
            e1_runs.append(s)
    if e1_runs:
        tputs = [r["vacc_throughput_rec_s"] for r in e1_runs]
        p95s = [r["latency_ms"]["p95"] for r in e1_runs]
        summary["e1"] = {
            "runs_completed": len(e1_runs),
            "throughput_mean_rec_s": round(statistics.mean(tputs), 2),
            "throughput_spread_rec_s": [min(tputs), max(tputs)],
            "p95_mean_ms": round(statistics.mean(p95s), 2),
            "p95_spread_ms": [min(p95s), max(p95s)],
            "runs": e1_runs,
        }

    # 2. E2 Campaign Burst + Step-Stress + Chart
    e2_dir = rdir / "e2_campaign_burst"
    e2_s = load_json(e2_dir / "summary.json")
    if e2_s:
        e2_s["reconciliation"] = load_json(e2_dir / "reconciliation.json")
        e2_s["resources"] = parse_docker_stats(e2_dir / "docker_stats.csv")
        e2_s["lag_stats"] = parse_max_lag(e2_dir / "kafka_lag.csv")
        summary["e2"] = e2_s
        ts_file = e2_dir / "timeseries.csv"
        if ts_file.exists():
            pts_target, pts_ach, pts_p95 = [], [], []
            with open(ts_file, encoding="utf-8") as fh:
                for row in csv.DictReader(fh):
                    x = float(row["elapsed_sec"])
                    pts_target.append((x, float(row["target_rec_s"])))
                    pts_ach.append((x, float(row["achieved_rec_s"])))
                    pts_p95.append((x, float(row["p95_ms"])))
            write_line_svg(
                cdir / "e2_throughput.svg",
                "E2 Campaign Burst (5/15/10) + 2x/3x Step-Stress Throughput (k=10, Measured)",
                "Elapsed Time (seconds)",
                "Vaccination Records / sec",
                [("Target Rate", "#6c757d", pts_target), ("Achieved Rate", "#1d4ed8", pts_ach)],
            )
            write_line_svg(
                cdir / "e2_latency_p95.svg",
                "E2 Ingestion Acknowledgement p95 Latency vs 500 ms SLA (Measured)",
                "Elapsed Time (seconds)",
                "p95 Latency (ms)",
                [("Vaccination Batch p95 (ms)", "#2c5aa0", pts_p95)],
                sla_line=(500.0, "SLA Target: 500 ms"),
            )

    # 3. E3 Concurrent Users
    e3_dir = rdir / "e3_concurrent_users"
    e3_w = load_json(e3_dir / "summary.json")
    e3_r = load_json(e3_dir / "e3_summary.json")
    if e3_w or e3_r:
        summary["e3"] = {
            "writes": e3_w,
            "reads": e3_r,
            "reconciliation": load_json(e3_dir / "reconciliation.json"),
            "resources": parse_docker_stats(e3_dir / "docker_stats.csv"),
        }

    # 4. E4 Fault Injection (F1, F5, F2)
    e4_out = {}
    for fid in ("F1", "F5", "F2", "F3", "F4", "F6"):
        fd = rdir / f"e4_{fid}"
        fs = load_json(fd / "summary.json")
        if fs:
            e4_out[fid] = {
                "summary": fs,
                "timeline": load_json(fd / "fault_timeline.json"),
                "reconciliation": load_json(fd / "reconciliation.json"),
                "lag_stats": parse_max_lag(fd / "kafka_lag.csv"),
            }
    if e4_out:
        summary["e4"] = e4_out

    # 5. E5 Planned Downtime
    e5_dir = rdir / "e5_planned_downtime"
    e5_s = load_json(e5_dir / "summary.json")
    if e5_s:
        summary["e5"] = {
            "summary": e5_s,
            "timeline": load_json(e5_dir / "rolling_timeline.json"),
            "reconciliation": load_json(e5_dir / "reconciliation.json"),
        }

    # 6. E6 Duplicates & Conflicts
    e6_dir = rdir / "e6_duplicates_conflicts"
    e6_s = load_json(e6_dir / "summary.json")
    if e6_s:
        summary["e6"] = {"summary": e6_s, "reconciliation": load_json(e6_dir / "reconciliation.json")}

    # 7. D1 Durability (20x kill)
    d1_dir = rdir / "d1_durability"
    d1_s = load_json(d1_dir / "summary.json")
    if d1_s:
        summary["d1"] = {"summary": d1_s, "reconciliation": load_json(d1_dir / "reconciliation.json")}

    out_file = rdir / "measured_summary.json"
    rdir.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print("=== NIDH Milestone 4 Measured Evidence Summary ===")
    for exp in ("e1", "e2", "e3", "e4", "e5", "e6", "d1"):
        status = "MEASURED" if exp in summary else "PENDING"
        print(f"  {exp.upper():3s} : {status}")
    print(f"Full structured output written to: {out_file}")
    svgs = sorted(cdir.glob("*.svg"))
    if svgs:
        print("Charts generated:", ", ".join(s.name for s in svgs))


if __name__ == "__main__":
    main()
