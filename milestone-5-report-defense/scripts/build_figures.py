#!/usr/bin/env python3
"""Rebuild all 6 Milestone 5 analytical PNG figures from evidence/results.csv and M4 CSVs."""
import csv
import datetime
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np

M5_DIR = Path(__file__).resolve().parents[1]
REPO = M5_DIR.parent
RESULTS_CSV = M5_DIR / "evidence" / "results.csv"
FIG_DIR = M5_DIR / "figures"

# Cohesive natural editorial palette
NAVY = "#1E3A5F"
TEAL = "#2B6E6C"
TERRA = "#C06C3E"
SAGE = "#4E8260"
AMBER = "#B88A2E"
SLATE = "#5B6770"
LIGHT_BG = "#FAFBFC"
GRID = "#DCE2E8"
CRIMSON = "#A63A3A"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "text.parse_math": False,
    "axes.edgecolor": "#B8C2CC",
    "axes.linewidth": 0.9,
    "axes.facecolor": LIGHT_BG,
    "figure.facecolor": "white",
    "grid.color": GRID,
    "grid.linestyle": "--",
    "grid.linewidth": 0.7,
})


def load_results():
    data = {}
    with RESULTS_CSV.open() as fp:
        for row in csv.DictReader(fp):
            data[(row["experiment"], row["metric"])] = row
    return data


def val_f(data, exp, metric):
    return float(data[(exp, metric)]["value"])


def fig1_e1_e3_e5_latency(data):
    groups = [
        ("E1R1\n(3 DB)", "e1_run1", "latency_p50_ms", "latency_p95_ms", "latency_p99_ms"),
        ("E1R2\n(3 DB)", "e1_run2", "latency_p50_ms", "latency_p95_ms", "latency_p99_ms"),
        ("E1R3\n(3 DB)", "e1_run3", "latency_p50_ms", "latency_p95_ms", "latency_p99_ms"),
        ("E1 Mean\n(Calc.)", None, None, None, None),
        ("E3 Writes\n(200 VUs)", "e3_concurrent_users", "latency_p50_ms", "latency_p95_ms", "latency_p99_ms"),
        ("E3 Reads\n(99.82% Hit)", "e3_concurrent_users", "read_latency_p50_ms", "read_latency_p95_ms", "read_latency_p99_ms"),
        ("E5 Rolling\nRestart", "e5_planned_downtime", "latency_p50_ms", "latency_p95_ms", "latency_p99_ms"),
    ]
    p50, p95, p99 = [], [], []
    for _label, exp, m50, m95, m99 in groups:
        if exp is None:
            p50.append(round(sum(val_f(data, f"e1_run{i}", "latency_p50_ms") for i in (1, 2, 3)) / 3, 2))
            p95.append(val_f(data, "e1_aggregate", "p95_mean_ms"))
            p99.append(round(sum(val_f(data, f"e1_run{i}", "latency_p99_ms") for i in (1, 2, 3)) / 3, 2))
        else:
            p50.append(val_f(data, exp, m50))
            p95.append(val_f(data, exp, m95))
            p99.append(val_f(data, exp, m99))

    x = np.arange(len(groups))
    w = 0.26
    fig, ax = plt.subplots(figsize=(11.2, 5.2), dpi=300)
    b1 = ax.bar(x - w, p50, w, label="p50 (ms)", color=TEAL, edgecolor="white", linewidth=0.6)
    b2 = ax.bar(x, p95, w, label="p95 (ms)", color=NAVY, edgecolor="white", linewidth=0.6)
    b3 = ax.bar(x + w, p99, w, label="p99 (ms)", color=TERRA, edgecolor="white", linewidth=0.6)

    ax.axhline(500.0, color=CRIMSON, linestyle="--", linewidth=1.4, zorder=4)
    ax.text(len(groups) - 0.55, 512.0, "Write Ingestion p95 SLA Ceiling: 500 ms", color=CRIMSON, fontsize=8.5, fontweight="bold", ha="right")

    for bars in (b1, b2, b3):
        for bar in bars:
            h = bar.get_height()
            ax.text(
                bar.get_x() + bar.get_width() / 2, h + 7,
                f"{h:.1f}", ha="center", va="bottom", fontsize=7.2, color="#222222",
            )

    ax.set_xticks(x)
    ax.set_xticklabels([g[0] for g in groups], fontsize=9)
    ax.set_ylabel("Latency (ms)", fontsize=10, fontweight="bold", color="#222222")
    ax.set_ylim(0, 565)
    ax.grid(axis="y", zorder=0)
    ax.set_axisbelow(True)
    ax.legend(loc="upper left", frameon=True, facecolor="white", edgecolor=GRID, ncol=3, fontsize=9)
    ax.text(
        0.012, 0.80,
        "E1 Mean: 61.11 rec/s | E3 Reads: 241.47 req/s, p95 = 75.60 ms (26x below 2,000 ms Read SLA) | 0.0% Errors Across All Runs",
        transform=ax.transAxes, fontsize=8.3, color="#2D3748",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="white", edgecolor=GRID, alpha=0.95),
    )
    fig.suptitle("Baseline (E1), Concurrent Dashboard Surge (E3), and Rolling Restart (E5) Latencies", fontsize=12.5, fontweight="bold", color=NAVY, y=0.98)
    ax.set_title("[Measured] / [Calculated] k=10 Prototype Latency Percentiles (3 Live CockroachDB Nodes)", fontsize=9.5, color=SLATE, pad=10)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(FIG_DIR / "fig01_e1_e3_e5_latency.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def fig2_e2_burst_and_lag():
    ts_path = REPO / "milestone-4-experiments/results/e2_campaign_burst/timeseries.csv"
    lag_path = REPO / "milestone-4-experiments/results/e2_campaign_burst/kafka_lag.csv"
    t_min, target, achieved, p95 = [], [], [], []
    with ts_path.open() as fp:
        for r in csv.DictReader(fp):
            t_min.append(float(r["elapsed_sec"]) / 60.0)
            target.append(float(r["target_rec_s"]))
            achieved.append(float(r["achieved_rec_s"]))
            p95.append(float(r["p95_ms"]))

    lag_min, vlag = [], []
    with lag_path.open() as fp:
        rows = list(csv.DictReader(fp))
    t0 = datetime.datetime.fromisoformat(rows[0]["ts_utc"].replace("Z", "+00:00"))
    for r in rows:
        t = datetime.datetime.fromisoformat(r["ts_utc"].replace("Z", "+00:00"))
        lag_min.append((t - t0).total_seconds() / 60.0)
        vlag.append(int(r["vacc_lag"]))

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10.8, 6.4), dpi=300, sharex=True, gridspec_kw={"height_ratios": [1.15, 1.0], "hspace": 0.16})

    phases = [
        (0, 5, "Ramp-Up\n(5 m)", "#EEF3F7"),
        (5, 20, "1x Plateau (15 m)\n81.5 rec/s", "#F4F7F4"),
        (20, 30, "Ramp-Down\n(10 m)", "#EEF3F7"),
        (30, 35, "Step 2x\n163 rec/s", "#FDF7EC"),
        (35, 40, "Step 3x\n244.5 rec/s", "#FDF0EC"),
        (40, 44.3, "Post-Load\nDrain", "#F2F4F6"),
    ]
    for a, b, lbl, col in phases:
        ax1.axvspan(a, b, color=col, alpha=0.85, zorder=0)
        ax2.axvspan(a, b, color=col, alpha=0.85, zorder=0)
        ax1.text((a + b) / 2, 278, lbl, ha="center", va="top", fontsize=7.8, color="#374151", fontweight="bold")

    l1, = ax1.plot(t_min, target, linestyle="--", color=SLATE, linewidth=1.3, label="Target Rate (rec/s)")
    l2, = ax1.plot(t_min, achieved, color=NAVY, linewidth=2.0, label="Achieved Ingest Rate (rec/s)")
    ax1.set_ylabel("Ingest Rate (events/s)", fontsize=9.5, fontweight="bold", color=NAVY)
    ax1.set_ylim(0, 290)
    ax1.grid(axis="y", zorder=0)

    ax1r = ax1.twinx()
    l3, = ax1r.plot(t_min, p95, color=TERRA, linewidth=1.5, alpha=0.9, label="Ingestion p95 Latency (ms)")
    ax1r.set_ylabel("Ingestion p95 Latency (ms)", fontsize=9.5, fontweight="bold", color=TERRA)
    ax1r.set_ylim(0, 210)
    ax1r.spines["right"].set_color(TERRA)

    lines = [l1, l2, l3]
    ax1.legend(lines, [l.get_label() for l in lines], loc="upper left", bbox_to_anchor=(0.01, 0.84), frameon=True, facecolor="white", edgecolor=GRID, fontsize=8.2)

    ax2.fill_between(lag_min, vlag, color=TERRA, alpha=0.28, zorder=2)
    ax2.plot(lag_min, vlag, color=TERRA, linewidth=2.0, label="Kafka Consumer Lag (vaccination-events)", zorder=3)
    peak_i = int(np.argmax(vlag))
    ax2.annotate(
        f"Sink saturated at ~165.8 rec/s [Calculated]\nPeak lag = {vlag[peak_i]:,} events -> drained to 0 in 180 s [Measured]",
        xy=(lag_min[peak_i], vlag[peak_i]),
        xytext=(10.5, 18500),
        arrowprops=dict(arrowstyle="->", color=NAVY, lw=1.2),
        fontsize=8.3, color="#1A202C", fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="white", edgecolor=NAVY, alpha=0.95),
    )
    ax2.set_ylabel("Kafka Queue Lag (events)", fontsize=9.5, fontweight="bold", color="#222222")
    ax2.set_xlabel("Elapsed Experiment Time (minutes)", fontsize=9.5, fontweight="bold", color="#222222")
    ax2.set_ylim(0, 26800)
    ax2.set_xlim(0, 44.3)
    ax2.grid(axis="y", zorder=0)
    ax2.legend(loc="upper left", frameon=True, facecolor="white", edgecolor=GRID, fontsize=8.2)

    fig.suptitle("E2 Campaign Burst (5/15/10 m) & 2x/3x Step-Stress: Ingest Throughput, p95 & Queue Lag", fontsize=12.2, fontweight="bold", color=NAVY, y=0.98)
    fig.text(0.5, 0.935, "[Measured] Pre-Optimization Stack: 1 Worker, 2 Live CockroachDB Nodes (237,850 Acked, 0 Errors, 0 HTTP 429 Shed)", ha="center", fontsize=9.0, color=SLATE)
    fig.savefig(FIG_DIR / "fig02_e2_burst_and_lag.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def fig3_opt_before_after_and_rerun(data):
    labels = [
        "E2 step_3x\n(Nov 30)\n1 Worker, 2 DB",
        "opt_e2_step3x\n(Nov 30 Primary)\n2 Workers, 3 DB",
        "s15_opt_e2_step3x\n(Dec 6 Re-Run*)\n2 Workers, 3 DB",
    ]
    colors = [NAVY, TERRA, TEAL]

    lags = [
        val_f(data, "e2_campaign_burst", "max_vacc_lag"),
        val_f(data, "opt_e2_step3x", "max_vacc_lag"),
        val_f(data, "s15_opt_e2_step3x", "max_vacc_lag"),
    ]
    p95s = [
        val_f(data, "e2_campaign_burst", "step_3x_p95_ms"),
        val_f(data, "opt_e2_step3x", "p95_ms"),
        val_f(data, "s15_opt_e2_step3x", "p95_ms"),
    ]
    cpus = [
        val_f(data, "e2_campaign_burst", "peak_total_cpu_pct"),
        val_f(data, "opt_e2_step3x", "peak_total_cpu_pct"),
        val_f(data, "s15_opt_e2_step3x", "peak_total_cpu_pct"),
    ]
    db_notes = [
        "db-2: 292.9%\nView <=10s",
        "db-2: 331.3%\n(40001 mv lock)\nView <1s",
        "db-1: 168.2%\nFresh vols\nView <1s",
    ]

    fig, axes = plt.subplots(1, 3, figsize=(11.8, 5.0), dpi=300, gridspec_kw={"wspace": 0.30})
    x = np.arange(3)

    # Panel A: Peak Lag
    b0 = axes[0].bar(x, lags, width=0.58, color=colors, edgecolor="white")
    axes[0].set_title("Peak Kafka vacc_lag (events)", fontsize=10, fontweight="bold", color=NAVY)
    axes[0].set_ylim(0, 27500)
    axes[0].grid(axis="y")
    axes[0].set_axisbelow(True)
    lag_tags = ["23,600\n(drain 180 s)", "20,868\n(-11.6%, 128 s)", "164\n(drained live)"]
    for bar, txt in zip(b0, lag_tags):
        axes[0].text(bar.get_x() + bar.get_width()/2, bar.get_height() + 500, txt, ha="center", va="bottom", fontsize=8.0, fontweight="bold", color="#222")

    # Panel B: Ingestion p95
    b1 = axes[1].bar(x, p95s, width=0.58, color=colors, edgecolor="white")
    axes[1].set_title("Ingestion p95 Latency (ms)", fontsize=10, fontweight="bold", color=NAVY)
    axes[1].set_ylim(0, 92)
    axes[1].grid(axis="y")
    axes[1].set_axisbelow(True)
    axes[1].axhline(80, color=SLATE, linestyle=":", linewidth=1.0)
    axes[1].text(2.32, 81.8, "Well below 500 ms SLA", ha="right", fontsize=7.6, color=SLATE)
    for bar, v in zip(b1, p95s):
        axes[1].text(bar.get_x() + bar.get_width()/2, v + 1.8, f"{v:.2f} ms", ha="center", va="bottom", fontsize=8.5, fontweight="bold", color="#222")

    # Panel C: Cluster Peak CPU
    b2 = axes[2].bar(x, cpus, width=0.58, color=colors, edgecolor="white")
    axes[2].set_title("Peak CPU % (13 Sampled Cont.)", fontsize=10, fontweight="bold", color=NAVY)
    axes[2].set_ylim(0, 760)
    axes[2].grid(axis="y")
    axes[2].set_axisbelow(True)
    for bar, v, note in zip(b2, cpus, db_notes):
        axes[2].text(bar.get_x() + bar.get_width()/2, v + 12, f"{v:.1f}%\n{note}", ha="center", va="bottom", fontsize=7.6, color="#222")

    for ax in axes:
        ax.set_xticks(x)
        ax.set_xticklabels(labels, fontsize=7.7)

    fig.suptitle("E2 3x Step-Stress (244.5 rec/s, 73,350 Events): Optimization & Supplementary Re-Run", fontsize=12.0, fontweight="bold", color=NAVY, y=0.985)
    fig.text(
        0.5, 0.895,
        "Caveat #5: Nov 30 comparison is NOT like-for-like (2 vs. 3 live DB nodes) & common.sh excludes vacc-processor-2.\n"
        "*Dec 6 s15_opt_e2_step3x is [Measured, supplementary re-run, 2026-12-06, 3 live DB nodes] run post-panel on fresh empty volumes.",
        ha="center", fontsize=8.2, color=CRIMSON,
    )
    fig.subplots_adjust(top=0.79, bottom=0.17, left=0.07, right=0.97, wspace=0.30)
    fig.savefig(FIG_DIR / "fig03_opt_before_after_and_rerun.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def fig4_e4_fault_resilience(data):
    faults = ["F1: Kill DB-1", "F5: Partition DB-1", "F2: Kill Broker-1"]
    orig_exps = ["e4_F1", "e4_F5", "e4_F2"]
    s15_exps = ["s15_e4_F1", "s15_e4_F5", "s15_e4_F2"]

    o_p95 = [val_f(data, e, "latency_p95_ms") for e in orig_exps]
    s_p95 = [val_f(data, e, "latency_p95_ms") for e in s15_exps]
    o_p99 = [val_f(data, e, "latency_p99_ms") for e in orig_exps]
    s_p99 = [val_f(data, e, "latency_p99_ms") for e in s15_exps]

    o_lag = [val_f(data, e, "max_vacc_lag") for e in orig_exps]
    s_lag = [val_f(data, e, "max_vacc_lag") for e in s15_exps]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.6, 5.1), dpi=300, gridspec_kw={"wspace": 0.25})
    x = np.arange(3)
    w = 0.20

    # Left Panel: p95 and p99 on log scale
    r1 = ax1.bar(x - 1.5*w, o_p95, w, label="Nov 29-30 p95 (Primary)", color=NAVY, edgecolor="white")
    r2 = ax1.bar(x - 0.5*w, s_p95, w, label="Dec 6 p95 (Supp. Re-Run)", color=TEAL, edgecolor="white")
    r3 = ax1.bar(x + 0.5*w, o_p99, w, label="Nov 29-30 p99 (Primary)", color=AMBER, edgecolor="white")
    r4 = ax1.bar(x + 1.5*w, s_p99, w, label="Dec 6 p99 (Supp. Re-Run)", color=TERRA, edgecolor="white")
    ax1.set_yscale("log")
    ax1.yaxis.set_major_locator(mticker.LogLocator(base=10.0, numticks=6))
    ax1.yaxis.set_major_formatter(mticker.FuncFormatter(lambda y, _: f"{int(y):,}" if y >= 1 else f"{y:g}"))
    ax1.yaxis.set_minor_formatter(mticker.NullFormatter())
    ax1.set_ylim(10, 14000)
    ax1.axhline(500, color=CRIMSON, linestyle="--", linewidth=1.2)
    ax1.text(0.05, 560, "Write p95 SLA: 500 ms", color=CRIMSON, fontsize=8.0, fontweight="bold")
    for bars in (r1, r2, r3, r4):
        for b in bars:
            h = b.get_height()
            lbl = f"{h:.0f}" if h >= 100 else f"{h:.1f}"
            ax1.text(b.get_x() + b.get_width()/2, h * 1.12, lbl, ha="center", va="bottom", fontsize=7.0, fontweight="bold", color="#222")
    ax1.set_xticks(x)
    ax1.set_xticklabels(["F1 (DB Kill)\n3->2->3 | 3->2->3", "F5 (DB Partition)\n2 DB | 3->2->3 DB", "F2 (Broker Kill)\n2 DB | 3 DB"], fontsize=8.4)
    ax1.set_ylabel("Latency (ms, log scale)", fontsize=9.5, fontweight="bold")
    ax1.set_title("Write Ingestion Latency (All 6 Runs = 0% Vacc Errors)", fontsize=10, fontweight="bold", color=NAVY)
    ax1.grid(axis="y", which="major")
    ax1.set_axisbelow(True)
    ax1.legend(loc="upper left", fontsize=7.3, ncol=2, frameon=True, facecolor="white", edgecolor=GRID)

    # Right Panel: Peak Kafka vacc_lag
    w2 = 0.34
    l1 = ax2.bar(x - w2/2, o_lag, w2, label="Nov 29-30 Peak Lag (1 worker)", color=NAVY, edgecolor="white")
    l2 = ax2.bar(x + w2/2, s_lag, w2, label="Dec 6 Peak Lag (2 opt workers*)", color=TEAL, edgecolor="white")
    ax2.set_ylim(0, 910)
    for b, n_txt in zip(l1, ["694\n(3->2->3)", "96\n(2 DB)", "385\n(2 DB, 1 err)"]):
        dx = -0.04 if "385" in n_txt else 0.0
        ax2.text(b.get_x() + b.get_width()/2 + dx, b.get_height() + 14, n_txt, ha="center", va="bottom", fontsize=7.2, color=NAVY, fontweight="bold")
    for b, n_txt in zip(l2, ["177\n(3->2->3)", "260\n(3->2->3, 6s)", "727\n(3 DB, 2 err)"]):
        ax2.text(b.get_x() + b.get_width()/2, b.get_height() + 14, n_txt, ha="center", va="bottom", fontsize=7.2, color=TEAL, fontweight="bold")

    ax2.set_xticks(x)
    ax2.set_xticklabels(faults, fontsize=8.7)
    ax2.set_ylabel("Peak Kafka vacc_lag (events)", fontsize=9.5, fontweight="bold")
    ax2.set_title("Peak Backlog & Live DB Node Count Verification", fontsize=10, fontweight="bold", color=NAVY)
    ax2.grid(axis="y")
    ax2.set_axisbelow(True)
    ax2.legend(loc="upper left", fontsize=8.0, frameon=True, facecolor="white", edgecolor=GRID)

    fig.suptitle("E4 Fault Injection: Primary Nov 29-30 [Measured] vs. Supplementary Dec 6 Re-Run*", fontsize=12.0, fontweight="bold", color=NAVY, y=0.98)
    fig.text(
        0.5, 0.910,
        "*Dec 6 supplementary re-runs resolved the 2-node confound on F5 (clean 3->2->3 heal in 6 s) & F2 (continuous 3 live DB nodes). Annex C = 0/0/0 on all 6 runs.",
        ha="center", fontsize=8.3, color=SLATE,
    )
    fig.subplots_adjust(top=0.83, bottom=0.14, left=0.07, right=0.97, wspace=0.25)
    fig.savefig(FIG_DIR / "fig04_e4_fault_resilience.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def fig5_cost_breakdown():
    items = [
        ("Local Prototype (Docker Compose, Measured)", 0.00, SAGE, "0% of ceiling ($0/mo spend)"),
        ("S3 WORM + Athena (3 TB + 10 TB scan)", 128.00, TEAL, "2.16% of base"),
        ("ElastiCache Valkey (2x cache.r7g.large)", 321.20, TEAL, "5.42% of base"),
        ("Networking, ALB+WAF, NAT, KMS, CloudWatch", 698.40, NAVY, "11.79% of base"),
        ("Amazon EKS + Graviton3 (6 m7g + Burst + EBS)", 706.04, NAVY, "11.92% of base"),
        ("Cross-Region Warm Standby DR (eu-west-1)", 707.00, NAVY, "11.94% of base"),
        ("15% Contingency Buffer (Calculated)", 888.20, AMBER, "15.0% of $5,921.36 base"),
        ("Amazon MSK KRaft (3x kafka.m7g.xlarge + 900 GB)", 983.52, NAVY, "16.61% of base"),
        ("CockroachDB Cloud Std (12 vCPU, 3 AZ, 4.5 TB)", 2377.20, TERRA, "40.15% of base"),
    ]
    labels = [x[0] for x in items]
    vals = [x[1] for x in items]
    cols = [x[2] for x in items]
    notes = [x[3] for x in items]

    y = np.arange(len(items))
    fig, ax = plt.subplots(figsize=(10.6, 5.2), dpi=300)
    bars = ax.barh(y, vals, height=0.62, color=cols, edgecolor="white")
    for b, v, n in zip(bars, vals, notes):
        ax.text(v + 45, b.get_y() + b.get_height()/2, f"${v:,.2f}   ({n})", va="center", ha="left", fontsize=8.3, color="#1F2933", fontweight="bold" if v in (0.0, 2377.2) else "normal")

    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=8.8)
    ax.set_xlim(0, 3550)
    ax.set_xlabel("Estimated Monthly Cost (USD / month, 730 h/mo basis)", fontsize=9.5, fontweight="bold")
    ax.grid(axis="x")
    ax.set_axisbelow(True)

    summary_txt = (
        "PRODUCTION ESTIMATE SUMMARY\n"
        "(Selected for production, NOT deployed)\n"
        "--------------------------------------\n"
        "Baseline Subtotal : $5,921.36 / mo\n"
        "15% Contingency   : $  888.20 / mo\n"
        "Total w/ Buffer   : $6,809.56 / mo\n"
        "Budget Ceiling    : $8,000.00 / mo\n"
        "Headroom          : $1,190.44 (14.9%)\n"
        "Local Prototype   : $    0.00 [Measured]"
    )
    ax.text(
        0.98, 0.06, summary_txt, transform=ax.transAxes,
        ha="right", va="bottom", multialignment="left", fontsize=8.2, family="monospace", color="#1A202C",
        bbox=dict(boxstyle="round,pad=0.45", facecolor="white", edgecolor=NAVY, linewidth=1.1),
    )
    fig.suptitle("Production Monthly Cost Estimate vs. USD $8,000 Ceiling (and $0 Local Prototype)", fontsize=12.0, fontweight="bold", color=NAVY, y=0.98)
    ax.set_title("Published On-Demand List-Price Estimates (NOT Billed Cloud Spend) — [Assumed] / [Assumed (Brief)] / [Calculated]", fontsize=8.8, color=SLATE, pad=10)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(FIG_DIR / "fig05_cost_breakdown.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def fig6_scaling_vs_cost_caveat6():
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.9), dpi=300, gridspec_kw={"width_ratios": [1.35, 0.95], "wspace": 0.30})

    # Left panel: CockroachDB vCPU scaling impact on total budget
    configs = [
        "12 vCPU\n(3x4 vCPU)\nM2 Budgeted",
        "16 vCPU\n(+$642.40 base)\nM4 Upper Bound",
        "24 vCPU\n(6x4 vCPU)\nBreaches Ceiling",
    ]
    bases = np.array([5921.36, 6563.76, 7848.56])
    conts = np.array([888.20, 984.56, 1177.28])
    tots = bases + conts

    x = np.arange(3)
    ax1.bar(x, bases, width=0.52, label="Baseline Monthly Subtotal", color=NAVY, edgecolor="white")
    ax1.bar(x, conts, width=0.52, bottom=bases, label="15% Contingency Buffer", color=[TEAL, AMBER, CRIMSON], edgecolor="white")
    ax1.axhline(8000.0, color=CRIMSON, linestyle="--", linewidth=1.5, label="USD $8,000 / mo Ceiling")

    label_specs = [
        (tots[0] + 95, f"${tots[0]:,.2f}\n+$1,190.44 (14.9%)", "#1A202C", 7.9),
        (8190.0, f"${tots[1]:,.2f}\n+$451.68 (5.6%)", "#1A202C", 7.9),
        (tots[2] + 170, f"${tots[2]:,.2f}\n-$1,025.84 OVER", CRIMSON, 8.0),
    ]
    for i, (y_pos, m_txt, col, fsz) in enumerate(label_specs):
        ax1.text(i, y_pos, m_txt, ha="center", va="bottom", fontsize=fsz, fontweight="bold", color=col)

    ax1.set_xticks(x)
    ax1.set_xticklabels(configs, fontsize=8.5)
    ax1.set_ylim(0, 11300)
    ax1.set_ylabel("Total Estimated Monthly Budget (USD)", fontsize=9.5, fontweight="bold")
    ax1.set_title("CockroachDB vCPU Scaling vs. $8,000 Ceiling [Calculated]", fontsize=9.8, fontweight="bold", color=NAVY)
    ax1.grid(axis="y")
    ax1.set_axisbelow(True)
    ax1.legend(loc="upper left", fontsize=7.8, frameon=True, facecolor="white", edgecolor=GRID)
    fig.text(
        0.5, 0.015,
        "EKS Worker Note: 6x m7g.large = 12 vCPU baseline\n"
        "(0.364 vCPU/pod at 33 linear single-worker pods; 0.727 vCPU/pod w/ 6x c7g.large burst) "
        "-> requires multi-worker Uvicorn packing or burst nodes ($195.35 per 14 d campaign month).",
        ha="center", va="bottom", fontsize=7.9, color="#2D3748",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#F4F6F8", edgecolor=GRID),
    )

    # Right panel: Storage unit cost (3x Replicated SSD vs S3 Parquet)
    st_labels = ["3x Replicated\nDB SSD\n(3 x $0.10)", "Compressed\nS3 Parquet\n(>90d / >3yr)"]
    st_vals = [0.300, 0.026]
    b_st = ax2.bar([0, 1], st_vals, width=0.50, color=[TERRA, TEAL], edgecolor="white")
    for b, v in zip(b_st, st_vals):
        ax2.text(b.get_x() + b.get_width()/2, v + 0.009, f"${v:.3f}\n/GB-mo", ha="center", va="bottom", fontsize=8.8, fontweight="bold", color="#222")
    ax2.annotate(
        "11.54x unit-cost\nreduction [Calculated]\n(avoids +$242/mo/yr SSD bloat)",
        xy=(1, 0.095), xytext=(0.52, 0.225),
        arrowprops=dict(arrowstyle="->", color=NAVY, lw=1.2),
        fontsize=8.2, fontweight="bold", color=NAVY, ha="center",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="white", edgecolor=NAVY),
    )
    ax2.set_xticks([0, 1])
    ax2.set_xticklabels(st_labels, fontsize=8.8)
    ax2.set_ylim(0, 0.36)
    ax2.set_ylabel("Unit Cost per Logical GB (USD / month)", fontsize=9.2, fontweight="bold")
    ax2.set_title("5-Year Storage Growth Control (Archive Tier)", fontsize=9.8, fontweight="bold", color=NAVY)
    ax2.grid(axis="y")
    ax2.set_axisbelow(True)

    fig.suptitle("Caveat #6 Audit: Scaling Model Sensitivity & Year 2-5 Storage Economics [Calculated]", fontsize=12.0, fontweight="bold", color=NAVY, y=0.98)
    fig.subplots_adjust(top=0.86, bottom=0.22, left=0.08, right=0.97, wspace=0.30)
    fig.savefig(FIG_DIR / "fig06_scaling_vs_cost_caveat6.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def main():
    data = load_results()
    fig1_e1_e3_e5_latency(data)
    fig2_e2_burst_and_lag()
    fig3_opt_before_after_and_rerun(data)
    fig4_e4_fault_resilience(data)
    fig5_cost_breakdown()
    fig6_scaling_vs_cost_caveat6()
    print("Generated all 6 PNG charts cleanly under", FIG_DIR)


if __name__ == "__main__":
    main()
