#!/usr/bin/env python3
"""
Generates the redesigned, uncluttered, icon-enriched Milestone 2 Tool Architecture Diagram:
  - milestone-2-tool-selection/diagrams/01-tool-architecture.drawio (native Draw.io XML with inline SVG icons)
  - milestone-2-tool-selection/diagrams/01-tool-architecture.png    (matching crisp 240-DPI PNG for Word/Slides)

Design goals:
  - Mirrors Milestone 1's calm 3-swimlane layout for instant 1-to-1 examiner traceability.
  - Every component card carries a clean circular vector icon + tool name + <=2 concise lines (low eye strain).
  - 100% aligned to verified Milestone 1 updates, ADR 0003, GLOSSARY.md, and real Milestone 3 code
    (3 Kafka KRaft brokers, FastAPI envelope+skew check, Python processor SYN-* validation & Reject Store,
    CockroachDB hash-sharded Raft, Valkey 8 BSD-3, embedded Mock SMS logger, Prometheus+Grafana).
"""

import base64
import html
import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/nidh_mpl_cache")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Ellipse, FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle

M2_DIR = Path(__file__).resolve().parent.parent
DIAG_DIR = M2_DIR / "diagrams"
DRAWIO_PATH = DIAG_DIR / "01-tool-architecture.drawio"
PNG_PATH = DIAG_DIR / "01-tool-architecture.png"

# Minimalist SVG Vector Icons (32x32 circular badges — crisp in Draw.io & VS Code)
def make_svg_b64(bg: str, inner_svg: str) -> str:
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 36 36">'
        f'<circle cx="18" cy="18" r="17" fill="{bg}"/>'
        f'{inner_svg}</svg>'
    )
    return base64.b64encode(svg.encode("utf-8")).decode("ascii")


ICONS_SVG = {
    "tablet": make_svg_b64("#2c5aa0", '<rect x="11" y="7" width="14" height="22" rx="2.5" fill="none" stroke="#fff" stroke-width="2"/><circle cx="18" cy="25.5" r="1.2" fill="#fff"/>'),
    "shield": make_svg_b64("#495057", '<path d="M18 7 L27 11 V18 C27 23.5 23 27 18 29 C13 27 9 23.5 9 18 V11 Z" fill="none" stroke="#fff" stroke-width="2"/><path d="M14.5 18 L17 20.5 L22 15" fill="none" stroke="#fff" stroke-width="2"/>'),
    "api": make_svg_b64("#2c5aa0", '<path d="M19.5 7 L11 19.5 H17.5 L16 29 L25 16.5 H18.5 Z" fill="#fff"/>'),
    "stream": make_svg_b64("#b8860b", '<line x1="9" y1="12" x2="23" y2="12" stroke="#fff" stroke-width="2.2"/><polygon points="23,9 28,12 23,15" fill="#fff"/><line x1="9" y1="18" x2="23" y2="18" stroke="#fff" stroke-width="2.2"/><polygon points="23,15 28,18 23,21" fill="#fff"/><line x1="9" y1="24" x2="23" y2="24" stroke="#fff" stroke-width="2.2"/><polygon points="23,21 28,24 23,27" fill="#fff"/>'),
    "ack": make_svg_b64("#b8860b", '<circle cx="18" cy="18" r="9.5" fill="none" stroke="#fff" stroke-width="2.2"/><path d="M13.5 18 L16.8 21.5 L23 14.5" fill="none" stroke="#fff" stroke-width="2.4"/>'),
    "worker": make_svg_b64("#2c5aa0", '<circle cx="18" cy="18" r="5" fill="none" stroke="#fff" stroke-width="2.2"/><path d="M18 8 V11 M18 25 V28 M8 18 H11 M25 18 H28 M11 11 L13 13 M23 23 L25 25 M25 11 L23 13 M13 23 L11 25" stroke="#fff" stroke-width="2.2" stroke-linecap="round"/>'),
    "dlq": make_svg_b64("#b85450", '<polygon points="18,8 28,26 8,26" fill="none" stroke="#fff" stroke-width="2.2" stroke-linejoin="round"/><line x1="18" y1="14" x2="18" y2="20" stroke="#fff" stroke-width="2.2"/><circle cx="18" cy="23.2" r="1.2" fill="#fff"/>'),
    "db": make_svg_b64("#1b365d", '<ellipse cx="18" cy="11" rx="8.5" ry="3.2" fill="none" stroke="#fff" stroke-width="2"/><path d="M9.5 11 V25 C9.5 26.8 13.3 28.2 18 28.2 C22.7 28.2 26.5 26.8 26.5 25 V11" fill="none" stroke="#fff" stroke-width="2"/><path d="M9.5 18 C9.5 19.8 13.3 21.2 18 21.2 C22.7 21.2 26.5 19.8 26.5 18" fill="none" stroke="#fff" stroke-width="1.8"/>'),
    "sensor": make_svg_b64("#2d6a4f", '<rect x="15.5" y="8" width="5" height="13" rx="2.5" fill="none" stroke="#fff" stroke-width="2"/><circle cx="18" cy="23.5" r="4" fill="#fff"/><line x1="18" y1="14" x2="18" y2="21" stroke="#fff" stroke-width="2"/>'),
    "filter": make_svg_b64("#2d6a4f", '<polygon points="9,10 27,10 20.5,18.5 20.5,26 15.5,24 15.5,18.5" fill="none" stroke="#fff" stroke-width="2" stroke-linejoin="round"/>'),
    "api_g": make_svg_b64("#2d6a4f", '<path d="M19.5 7 L11 19.5 H17.5 L16 29 L25 16.5 H18.5 Z" fill="#fff"/>'),
    "stream_g": make_svg_b64("#2d6a4f", '<line x1="9" y1="13" x2="23" y2="13" stroke="#fff" stroke-width="2.2"/><polygon points="23,10 28,13 23,16" fill="#fff"/><line x1="9" y1="23" x2="23" y2="23" stroke="#fff" stroke-width="2.2"/><polygon points="23,20 28,23 23,26" fill="#fff"/>'),
    "worker_g": make_svg_b64("#2d6a4f", '<circle cx="18" cy="18" r="5" fill="none" stroke="#fff" stroke-width="2.2"/><path d="M18 8 V11 M18 25 V28 M8 18 H11 M25 18 H28" stroke="#fff" stroke-width="2.2" stroke-linecap="round"/>'),
    "cloud": make_svg_b64("#495057", '<path d="M12 24 H25 C27.8 24 29.5 22 29.5 19.5 C29.5 17.2 27.8 15.4 25.5 15.2 C24.8 11.6 21.8 9.2 18.2 9.2 C14.6 9.2 11.7 11.8 11.3 15.2 C9 15.6 7.5 17.5 7.5 19.7 C7.5 22.1 9.5 24 12 24 Z" fill="none" stroke="#fff" stroke-width="2"/>'),
    "chart": make_svg_b64("#7d3c98", '<rect x="10" y="19" width="3.5" height="8" fill="#fff"/><rect x="16.2" y="14" width="3.5" height="13" fill="#fff"/><rect x="22.5" y="9" width="3.5" height="18" fill="#fff"/>'),
    "cache": make_svg_b64("#7d3c98", '<path d="M19.5 7 L11 19.5 H17.5 L16 29 L25 16.5 H18.5 Z" fill="#fff"/>'),
    "views": make_svg_b64("#5b2c6f", '<rect x="9" y="10" width="18" height="16" rx="2" fill="none" stroke="#fff" stroke-width="2"/><line x1="9" y1="15.5" x2="27" y2="15.5" stroke="#fff" stroke-width="1.8"/><line x1="15.5" y1="15.5" x2="15.5" y2="26" stroke="#fff" stroke-width="1.8"/>'),
    "bell": make_svg_b64("#b8860b", '<path d="M18 9 C14 9 11.5 12 11.5 16 V21 L9.5 23.5 H26.5 L24.5 21 V16 C24.5 12 22 9 18 9 Z" fill="none" stroke="#fff" stroke-width="2"/><circle cx="18" cy="26.2" r="1.7" fill="#fff"/>'),
    "ops": make_svg_b64("#495057", '<circle cx="18" cy="18" r="9.5" fill="none" stroke="#fff" stroke-width="2"/><path d="M18 18 L23 13" stroke="#fff" stroke-width="2.2" stroke-linecap="round"/><circle cx="18" cy="18" r="1.8" fill="#fff"/>'),
}


def draw_mpl_icon(ax, icon_key: str, cx: float, cy: float, r: float = 15.0):
    """Draws crisp matching Matplotlib vector icons so the PNG mirrors the Draw.io SVG icons."""
    colors = {
        "tablet": "#2c5aa0", "shield": "#495057", "api": "#2c5aa0", "api_g": "#2d6a4f", "stream": "#b8860b",
        "ack": "#b8860b", "worker": "#2c5aa0", "dlq": "#b85450", "db": "#1b365d",
        "sensor": "#2d6a4f", "filter": "#2d6a4f", "stream_g": "#2d6a4f", "worker_g": "#2d6a4f",
        "cloud": "#495057", "chart": "#7d3c98", "cache": "#7d3c98", "views": "#5b2c6f",
        "bell": "#b8860b", "ops": "#495057",
    }
    bg = colors[icon_key]
    ax.add_patch(Circle((cx, cy), r, facecolor=bg, edgecolor="white", linewidth=1.2, zorder=5))

    s = r / 18.0  # coordinate scale matching 36x36 viewBox centered at (cx, cy)
    def pt(vx, vy):
        return (cx + (vx - 18.0) * s, cy + (vy - 18.0) * s)

    if icon_key == "tablet":
        ax.add_patch(FancyBboxPatch(pt(11.5, 8), 13 * s, 20 * s, boxstyle="round,pad=0,rounding_size=2", facecolor="none", edgecolor="white", linewidth=1.4, zorder=6))
        ax.add_patch(Circle(pt(18, 25), 1.3 * s, facecolor="white", edgecolor="none", zorder=6))
    elif icon_key == "shield":
        poly = Polygon([pt(18, 7.5), pt(26.5, 11), pt(25.5, 20.5), pt(18, 28), pt(10.5, 20.5), pt(9.5, 11)], closed=True, facecolor="none", edgecolor="white", linewidth=1.4, zorder=6)
        ax.add_patch(poly)
        xs, ys = zip(pt(14, 18), pt(17, 21), pt(22.5, 14.5))
        ax.plot(xs, ys, color="white", linewidth=1.5, zorder=6)
    elif icon_key in ("api", "api_g", "cache"):
        bolt = Polygon([pt(19.5, 7.5), pt(11.5, 19.5), pt(17.5, 19.5), pt(16, 28.5), pt(24.5, 16.5), pt(18.5, 16.5)], closed=True, facecolor="white", edgecolor="none", zorder=6)
        ax.add_patch(bolt)
    elif icon_key in ("stream", "stream_g"):
        ys_rows = [12, 18, 24] if icon_key == "stream" else [13.5, 22.5]
        for vy in ys_rows:
            x1, y1 = pt(9.5, vy)
            x2, y2 = pt(23.5, vy)
            ax.plot([x1, x2], [y1, y2], color="white", linewidth=1.5, zorder=6)
            ax.add_patch(Polygon([pt(22.5, vy - 2.6), pt(27.5, vy), pt(22.5, vy + 2.6)], closed=True, facecolor="white", edgecolor="none", zorder=6))
    elif icon_key == "ack":
        ax.add_patch(Circle((cx, cy), 9 * s, facecolor="none", edgecolor="white", linewidth=1.4, zorder=6))
        xs, ys = zip(pt(13.5, 18), pt(16.8, 21.5), pt(23, 14))
        ax.plot(xs, ys, color="white", linewidth=1.8, zorder=6)
    elif icon_key in ("worker", "worker_g"):
        ax.add_patch(Circle((cx, cy), 5 * s, facecolor="none", edgecolor="white", linewidth=1.6, zorder=6))
        for p_a, p_b in [((18, 8.5), (18, 11.5)), ((18, 24.5), (18, 27.5)), ((8.5, 18), (11.5, 18)), ((24.5, 18), (27.5, 18))]:
            xs, ys = zip(pt(*p_a), pt(*p_b))
            ax.plot(xs, ys, color="white", linewidth=1.6, zorder=6)
    elif icon_key == "dlq":
        ax.add_patch(Polygon([pt(18, 8.5), pt(27.5, 25.5), pt(8.5, 25.5)], closed=True, facecolor="none", edgecolor="white", linewidth=1.5, zorder=6))
        xs, ys = zip(pt(18, 14), pt(18, 20.5))
        ax.plot(xs, ys, color="white", linewidth=1.6, zorder=6)
        ax.add_patch(Circle(pt(18, 23.2), 1.2 * s, facecolor="white", edgecolor="none", zorder=6))
    elif icon_key == "db":
        ax.add_patch(Ellipse(pt(18, 11.5), 16 * s, 5.5 * s, facecolor="none", edgecolor="white", linewidth=1.4, zorder=6))
        ax.add_patch(Rectangle(pt(10, 11.5), 16 * s, 13 * s, facecolor="none", edgecolor="white", linewidth=1.3, zorder=6))
        ax.add_patch(Ellipse(pt(18, 18), 16 * s, 4.5 * s, facecolor="none", edgecolor="white", linewidth=1.1, zorder=6))
        ax.add_patch(Ellipse(pt(18, 24.5), 16 * s, 5.5 * s, facecolor="none", edgecolor="white", linewidth=1.4, zorder=6))
    elif icon_key == "sensor":
        ax.add_patch(FancyBboxPatch(pt(15.5, 8.5), 5 * s, 13 * s, boxstyle="round,pad=0,rounding_size=2", facecolor="none", edgecolor="white", linewidth=1.4, zorder=6))
        ax.add_patch(Circle(pt(18, 23.5), 4.2 * s, facecolor="white", edgecolor="none", zorder=6))
    elif icon_key == "filter":
        ax.add_patch(Polygon([pt(9.5, 10.5), pt(26.5, 10.5), pt(20.5, 18.5), pt(20.5, 26), pt(15.5, 24), pt(15.5, 18.5)], closed=True, facecolor="none", edgecolor="white", linewidth=1.4, zorder=6))
    elif icon_key == "cloud":
        ax.add_patch(Circle(pt(13.5, 20), 4.5 * s, facecolor="white", edgecolor="none", zorder=6))
        ax.add_patch(Circle(pt(18.5, 16.5), 5.5 * s, facecolor="white", edgecolor="none", zorder=6))
        ax.add_patch(Circle(pt(24, 20), 4.2 * s, facecolor="white", edgecolor="none", zorder=6))
        ax.add_patch(Rectangle(pt(13.5, 19.5), 10.5 * s, 5 * s, facecolor="white", edgecolor="none", zorder=6))
    elif icon_key == "chart":
        ax.add_patch(Rectangle(pt(10, 19), 3.6 * s, 8 * s, facecolor="white", edgecolor="none", zorder=6))
        ax.add_patch(Rectangle(pt(16.2, 14), 3.6 * s, 13 * s, facecolor="white", edgecolor="none", zorder=6))
        ax.add_patch(Rectangle(pt(22.4, 9.5), 3.6 * s, 17.5 * s, facecolor="white", edgecolor="none", zorder=6))
    elif icon_key == "views":
        ax.add_patch(Rectangle(pt(9.5, 10.5), 17 * s, 15 * s, facecolor="none", edgecolor="white", linewidth=1.4, zorder=6))
        xs, ys = zip(pt(9.5, 15.5), pt(26.5, 15.5))
        ax.plot(xs, ys, color="white", linewidth=1.3, zorder=6)
        xs2, ys2 = zip(pt(15.5, 15.5), pt(15.5, 25.5))
        ax.plot(xs2, ys2, color="white", linewidth=1.3, zorder=6)
    elif icon_key == "bell":
        ax.add_patch(Polygon([pt(18, 9.5), pt(24, 14), pt(25.5, 22.5), pt(10.5, 22.5), pt(12, 14)], closed=True, facecolor="none", edgecolor="white", linewidth=1.5, zorder=6))
        ax.add_patch(Circle(pt(18, 25.5), 1.8 * s, facecolor="white", edgecolor="none", zorder=6))
    elif icon_key == "ops":
        ax.add_patch(Circle((cx, cy), 9 * s, facecolor="none", edgecolor="white", linewidth=1.4, zorder=6))
        xs, ys = zip(pt(18, 18), pt(23.5, 13))
        ax.plot(xs, ys, color="white", linewidth=1.8, zorder=6)
        ax.add_patch(Circle((cx, cy), 1.8 * s, facecolor="white", edgecolor="none", zorder=6))


# Diagram Specification (1460 x 845 — airy, low-text, zero crossing wires)
PAGE_W, PAGE_H = 1460, 845

LANES = [
    ("title", 20, 14, 1420, 48, "#1b365d", "#0f2342", "#ffffff", 15, False, 1.5, "middle", "center",
     "<b>NIDH Tool Architecture (Milestone 2) — Concrete Production &amp; Prototype Stack</b>"),
    ("lane_vacc", 20, 74, 1420, 302, "#f0f6fc", "#6c8ebf", "#1b365d", 12, True, 1.4, "top", "left",
     "<b>1. CRITICAL VACCINATION PATH — FastAPI -> Kafka 3.9 KRaft -> Python Processor -> CockroachDB (RPO = 0 • p95 ≤ 500 ms)</b>"),
    ("lane_sens", 20, 390, 1420, 172, "#f2faf2", "#82b366", "#2d6a4f", 12, True, 1.4, "top", "left",
     "<b>2. ISOLATED COLD-CHAIN SENSOR BULKHEAD (HTTP 429 Sheddable First)</b>"),
    ("lane_read", 20, 576, 1420, 200, "#f7f3fa", "#9673a6", "#5b2c6f", 12, True, 1.4, "top", "left",
     "<b>3. ISOLATED CQRS READ PATH, MOCK SMS &amp; OPS (Zero Write-Shard Queries)</b>"),
    ("footer", 20, 790, 1420, 40, "#ffffff", "#cbd5e1", "#1e293b", 10.2, False, 1.2, "middle", "center",
     "<b>Prod:</b> AWS af-south-1 (3 AZs) + eu-west-1 DR • $5,921/mo ($6,810 w/ 15% buffer &lt; $8,000 cap)   |   <b>Proto:</b> M1 Pro ARM64 Compose (16 containers + 2 init, k=10, $0/mo, 3.39 GiB idle)   |   <b>Fallback:</b> YugabyteDB"),
]

# Cards: (id, x, y, w, h, fill, stroke, lw, shape, icon_key, html_label)
CARDS = [
    # Lane 1 — Vaccination Path
    ("c_tab",  40, 122, 180,  96, "#dae8fc", "#2c5aa0", 1.5, "round", "tablet",
     "<b>Clinic Tablets &amp; SMS</b><br>Prod: 3,200 facilities<br>Proto: workload_harness"),
    ("gw",    270, 122, 178,  96, "#ffffff", "#495057", 1.5, "round", "shield",
     "<b>ALB+WAF / Nginx</b><br>TLS 1.3 • Pool A<br>Rolling drain (E5)"),
    ("api_v", 498, 122, 184,  96, "#dae8fc", "#2c5aa0", 1.8, "round", "api",
     "<b>FastAPI Ingest (2×)</b><br>nidh_contract • Skew tag<br>Bounded <b>202</b> • Poller"),
    ("k_vacc",736, 118, 196, 104, "#fff2cc", "#d6b656", 2.5, "round", "stream",
     "<b>MSK / Kafka 3.9</b><br>3× KRaft • 6–12 parts<br><b>RF=3, minISR=2</b>"),
    ("ack1",  726, 266, 216,  62, "#fff8dc", "#d6b656", 2.0, "round", "ack",
     "<b>BARRIER #1: HTTP 202</b><br>acks=all • RPO=0 (F2 safe)"),
    ("p_vacc",984, 122, 184,  96, "#dae8fc", "#2c5aa0", 1.8, "round", "worker",
     "<b>vacc-processor (2×)</b><br>Dedup -&gt; Merge • Outbox<br>Delta views • B#2 commit"),
    ("dlq",   980, 268, 192,  82, "#f8cecc", "#b85450", 1.6, "cyl",   "dlq",
     "<b>Reject Store</b><br>Bad SYN-* • Dups • E6<br>+ poison_batches.log"),
    ("crdb", 1220, 108, 198, 124, "#dae8fc", "#1b365d", 2.5, "cyl",   "db",
     "<b>CockroachDB (3×)</b><br>Cloud Std / v24.1 Raft<br><b>hash(child_id)</b> • 2/3"),

    # Lane 2 — Isolated Sensors + S3/Athena DR Archive
    ("c_sen",  40, 436, 180,  94, "#d5e8d4", "#5b8a42", 1.5, "round", "sensor",
     "<b>Fridge Sensors</b><br>3,200 units (k=10: 320)<br>WHO 2–8 °C • 53/s"),
    ("lim_s", 270, 436, 178,  94, "#ffffff", "#5b8a42", 1.5, "round", "filter",
     "<b>Pool B Limiter</b><br>Nginx sensor_zone<br>Sheds HTTP 429 first"),
    ("api_s", 498, 436, 184,  94, "#d5e8d4", "#5b8a42", 1.5, "round", "api_g",
     "<b>FastAPI /v1/sensors</b><br>Own producer + poller<br>acks=1 • UNKNOWN dist."),
    ("k_sen", 736, 436, 196,  94, "#d5e8d4", "#5b8a42", 1.5, "round", "stream_g",
     "<b>Kafka sensor-readings</b><br>3–6 parts • 3d retain<br>Key: hash(sensor_id)"),
    ("p_sen", 984, 436, 184,  94, "#d5e8d4", "#5b8a42", 1.5, "round", "worker_g",
     "<b>sensor-processor</b><br>WHO 2–8 °C peak tracker<br>ISO check • Write-isolated"),
    ("s3_dr",1220, 426, 198, 114, "#f1f5f9", "#475569", 1.8, "cyl",   "cloud",
     "<b>S3 WORM + Athena</b><br>Parquet (&gt;90d) • $5/TB<br><b>eu-west-1 DR</b> (≤5m)"),

    # Lane 3 — CQRS Read Path, Mock SMS & Ops
    ("c_usr",  40, 632, 184, 102, "#e1d5e7", "#7d3c98", 1.5, "round", "chart",
     "<b>Web UI &amp; Grafana</b><br>20k public • 500 analysts<br>p95 ≤ 2 s • E3: 200 VU"),
    ("rd_api",302, 628, 238, 110, "#e1d5e7", "#7d3c98", 2.2, "round", "cache",
     "<b>Read API + Valkey 8</b><br>20s TTL • Bounded SF • SET LOCAL<br>Fail-closed RBAC + Full audit"),
    ("views", 598, 620, 224, 124, "#e1d5e7", "#5b2c6f", 1.8, "cyl",   "views",
     "<b>SQL Summary Views</b><br>mv_national • mv_district<br>mv_facility (Delta upsert)"),
    ("sms",   968, 632, 216, 102, "#fff2cc", "#d6b656", 1.6, "round", "bell",
     "<b>Outbox &amp; Mock SMS</b><br>Reminders &amp; 2–8 °C alerts<br>flock: logs/mock_sms.log"),
    ("ops",  1220, 632, 198, 102, "#f1f5f9", "#475569", 1.6, "round", "ops",
     "<b>Ops &amp; Quality</b><br>EKS/Compose (16) • Prom<br>Grafana • 25 stdlib tests"),
]

# Edges: (id, src, tgt, color, lw, dashed, label, style_extra, pts)
EDGES = [
    # Lane 1
    ("ev1", "c_tab",  "gw",     "#2c5aa0", 2.0, False, "HTTPS",      "exitX=1;exitY=0.5;entryX=0;entryY=0.5;", []),
    ("ev2", "gw",     "api_v",  "#2c5aa0", 2.0, False, "Pool A",     "exitX=1;exitY=0.5;entryX=0;entryY=0.5;", []),
    ("ev3", "api_v",  "k_vacc", "#2c5aa0", 2.0, False, "acks=all",   "exitX=1;exitY=0.5;entryX=0;entryY=0.5;", []),
    ("ev4", "ack1",   "k_vacc", "#b8860b", 2.0, True,  "202 ACK",    "exitX=0.5;exitY=0;entryX=0.5;entryY=1;", []),
    ("ev5", "k_vacc", "p_vacc", "#2c5aa0", 2.0, False, "Consume",    "exitX=1;exitY=0.5;entryX=0;entryY=0.5;", []),
    ("ev6", "p_vacc", "dlq",    "#b85450", 1.8, True,  "Rejects",    "exitX=0.5;exitY=1;entryX=0.5;entryY=0;", []),
    ("ev7", "p_vacc", "crdb",   "#1b365d", 2.2, False, "Barrier #2", "exitX=1;exitY=0.5;entryX=0;entryY=0.5;", []),

    # Lane 2
    ("es1", "c_sen",  "lim_s",  "#5b8a42", 2.0, False, "",           "exitX=1;exitY=0.5;entryX=0;entryY=0.5;", []),
    ("es2", "lim_s",  "api_s",  "#5b8a42", 2.0, False, "",           "exitX=1;exitY=0.5;entryX=0;entryY=0.5;", []),
    ("es3", "api_s",  "k_sen",  "#5b8a42", 2.0, False, "",           "exitX=1;exitY=0.5;entryX=0;entryY=0.5;", []),
    ("es4", "k_sen",  "p_sen",  "#5b8a42", 2.0, False, "",           "exitX=1;exitY=0.5;entryX=0;entryY=0.5;", []),
    ("es5", "p_sen",  "s3_dr",  "#5b8a42", 1.8, True,  ">90d",       "exitX=1;exitY=0.5;entryX=0;entryY=0.5;", []),

    # Cross-lane edges routed through gutters
    ("edr", "crdb",   "s3_dr",  "#475569", 1.8, True,  "WAL / Snap", "exitX=0.72;exitY=1;entryX=0.72;entryY=0;", []),
    ("er3", "crdb",   "views",  "#7d3c98", 1.8, True,  "Delta (<1s)", "exitX=0.35;exitY=1;entryX=0.50;entryY=0;", [(1289, 360), (710, 360)]),
    ("ea1", "p_sen",  "sms",    "#b8860b", 1.8, True,  "Breaches",   "exitX=0.5;exitY=1;entryX=0.5;entryY=0;", []),

    # Lane 3
    ("er1", "c_usr",  "rd_api", "#7d3c98", 2.0, False, "JWT HTTPS",  "exitX=1;exitY=0.5;entryX=0;entryY=0.5;", []),
    ("er2", "rd_api", "views",  "#7d3c98", 2.0, False, "Cached",     "exitX=1;exitY=0.5;entryX=0;entryY=0.5;", []),
]


def write_drawio():
    lines = [
        '<mxfile host="app.diagrams.net" modified="2026-12-10T12:10:00.000Z" agent="NIDH-M2-Icons" version="24.7.17" type="device">',
        '  <diagram id="nidh-m2-tool-arch" name="Selected Tool Architecture (M2)">',
        f'    <mxGraphModel dx="{PAGE_W}" dy="{PAGE_H}" grid="1" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="{PAGE_W}" pageHeight="{PAGE_H}" math="0" shadow="0">',
        '      <root>',
        '        <mxCell id="0" />',
        '        <mxCell id="1" parent="0" />',
    ]

    for lid, x, y, w, h, fill, stroke, fcol, fsize, dashed, lw, valign, halign, val in LANES:
        d_str = "dashed=1;" if dashed else ""
        sp_str = "spacingLeft=14;spacingTop=6;" if valign == "top" else ""
        style = f"rounded=1;whiteSpace=wrap;html=1;fillColor={fill};strokeColor={stroke};strokeWidth={lw};{d_str}verticalAlign={valign};align={halign};{sp_str}fontSize={fsize};fontColor={fcol};"
        esc = html.escape(val, quote=True)
        lines.append(f'        <mxCell id="{lid}" value="{esc}" style="{style}" vertex="1" parent="1">')
        lines.append(f'          <mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry" />')
        lines.append('        </mxCell>')

    for cid, x, y, w, h, fill, stroke, lw, shape, icon_key, val in CARDS:
        if shape == "cyl":
            style = f"shape=cylinder3;whiteSpace=wrap;html=1;boundedLbl=1;backgroundOutline=1;size=11;fillColor={fill};strokeColor={stroke};strokeWidth={lw};fontSize=11;spacingTop=8;"
        else:
            style = f"rounded=1;whiteSpace=wrap;html=1;fillColor={fill};strokeColor={stroke};strokeWidth={lw};fontSize=11;spacingTop=10;"
        esc = html.escape(val, quote=True)
        lines.append(f'        <mxCell id="{cid}" value="{esc}" style="{style}" vertex="1" parent="1">')
        lines.append(f'          <mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry" />')
        lines.append('        </mxCell>')

        # Embedded crisp circular SVG icon badge docked cleanly at top-center edge of card
        ico_sz = 28
        ix = int(x + w / 2 - ico_sz / 2)
        iy = int(y - 12 if shape != "cyl" else y - 8)
        b64 = ICONS_SVG[icon_key]
        ico_style = f"shape=image;verticalLabelPosition=bottom;verticalAlign=top;imageAspect=0;aspect=fixed;image=data:image/svg+xml,{b64};"
        lines.append(f'        <mxCell id="ico_{cid}" value="" style="{ico_style}" vertex="1" parent="1">')
        lines.append(f'          <mxGeometry x="{ix}" y="{iy}" width="{ico_sz}" height="{ico_sz}" as="geometry" />')
        lines.append('        </mxCell>')

    for eid, src, tgt, col, lw, dashed, lbl, extra, pts in EDGES:
        d_str = "dashed=1;" if dashed else ""
        style = f"edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;strokeColor={col};strokeWidth={lw};{d_str}fontSize=9;{extra}"
        esc_lbl = html.escape(lbl, quote=True)
        lines.append(f'        <mxCell id="{eid}" value="{esc_lbl}" style="{style}" edge="1" parent="1" source="{src}" target="{tgt}">')
        if pts:
            lines.append('          <mxGeometry relative="1" as="geometry">')
            lines.append('            <Array as="points">')
            for px, py in pts:
                lines.append(f'              <mxPoint x="{px}" y="{py}" />')
            lines.append('            </Array>')
            lines.append('          </mxGeometry>')
        else:
            lines.append('          <mxGeometry relative="1" as="geometry" />')
        lines.append('        </mxCell>')

    lines.extend([
        '      </root>',
        '    </mxGraphModel>',
        '  </diagram>',
        '</mxfile>',
    ])
    DRAWIO_PATH.write_text("\n".join(lines), encoding="utf-8")
    ET.parse(DRAWIO_PATH)  # Validate XML cleanly
    print(f"Wrote & XML-validated {DRAWIO_PATH}")


HTML_TAG_RE = re.compile(r"</?(?:b|i|u|span|div|font|p|strong|em)\b[^>]*>", flags=re.IGNORECASE)


def strip_html(val: str) -> list[tuple[str, bool]]:
    raw_lines = re.split(r"<br\s*/?>|\n", val, flags=re.IGNORECASE)
    out = []
    for ln in raw_lines:
        is_bold = bool(re.search(r"<(?:b|strong)\b", ln, flags=re.IGNORECASE))
        clean = html.unescape(HTML_TAG_RE.sub("", ln)).strip()
        if clean:
            out.append((clean, is_bold))
    return out


def render_png():
    fig, ax = plt.subplots(figsize=(PAGE_W / 110.0, PAGE_H / 110.0), dpi=240)
    fig.patch.set_facecolor("white")
    ax.set_xlim(0, PAGE_W)
    ax.set_ylim(PAGE_H, 0)
    ax.axis("off")

    boxes = {}
    # Draw lanes & banners
    for _lid, x, y, w, h, fill, stroke, fcol, fsize, dashed, lw, valign, halign, val in LANES:
        ls = "--" if dashed else "-"
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=8",
                                    facecolor=fill, edgecolor=stroke, linewidth=lw, linestyle=ls, zorder=1))
        lines = strip_html(val)
        fs = fsize * 0.78
        tx = x + 14 if halign == "left" else x + w / 2.0
        ty = y + 16 if valign == "top" else y + h / 2.0
        for idx, (txt, bold) in enumerate(lines):
            ax.text(tx, ty + idx * fs * 1.9, txt, ha=halign, va="center", fontsize=fs,
                    fontweight="bold" if bold else "normal", color=fcol, family="Trebuchet MS",
                    parse_math=False, zorder=3)

    # Draw cards + docked circular vector icons
    for cid, x, y, w, h, fill, stroke, lw, shape, icon_key, val in CARDS:
        boxes[cid] = {"x": x, "y": y, "w": w, "h": h}
        if shape == "cyl":
            cap_h = min(18.0, h * 0.20)
            ax.add_patch(Rectangle((x, y + cap_h / 2), w, h - cap_h, facecolor=fill, edgecolor=stroke, linewidth=lw, zorder=2))
            ax.add_patch(Ellipse((x + w / 2, y + h - cap_h / 2), w, cap_h, facecolor=fill, edgecolor=stroke, linewidth=lw, zorder=2))
            ax.add_patch(Rectangle((x + lw * 0.6, y + cap_h / 2), w - lw * 1.2, h - cap_h, facecolor=fill, edgecolor="none", zorder=2.1))
            ax.add_patch(Ellipse((x + w / 2, y + cap_h / 2), w, cap_h, facecolor=fill, edgecolor=stroke, linewidth=lw, zorder=2.5))
            icon_cy = y + 2
            text_cy = y + h / 2.0 + 10.0
        else:
            ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=8",
                                        facecolor=fill, edgecolor=stroke, linewidth=lw, zorder=2))
            icon_cy = y
            text_cy = y + h / 2.0 + 6.0

        draw_mpl_icon(ax, icon_key, x + w / 2.0, icon_cy, r=14.0)

        lines = strip_html(val)
        fs = 8.4
        step = 15.2
        ty0 = text_cy - (len(lines) - 1) * step / 2.0
        for idx, (txt, bold) in enumerate(lines):
            ax.text(x + w / 2.0, ty0 + idx * step, txt, ha="center", va="center",
                    fontsize=fs + (0.3 if idx == 0 else 0.0),
                    fontweight="bold" if bold else "normal",
                    color="#111827", family="Trebuchet MS", parse_math=False, zorder=4)

    # Draw edges cleanly
    def parse_anchors(extra_str):
        d = {}
        for part in extra_str.split(";"):
            if "=" in part:
                k, v = part.split("=", 1)
                d[k.strip()] = float(v.strip())
        return d

    for _eid, src_id, tgt_id, col, lw, dashed, lbl, extra, pts in EDGES:
        s = boxes[src_id]
        t = boxes[tgt_id]
        anc = parse_anchors(extra)
        p1 = (s["x"] + anc["exitX"] * s["w"], s["y"] + anc["exitY"] * s["h"])
        p2 = (t["x"] + anc["entryX"] * t["w"], t["y"] + anc["entryY"] * t["h"])
        # Nudge slightly outside docked top icons so arrows never clip the badge
        if anc["entryY"] == 0 and abs(anc["entryX"] - 0.5) < 0.15:
            p2 = (p2[0], p2[1] - 14)
        if anc["exitY"] == 0 and abs(anc["exitX"] - 0.5) < 0.15:
            p1 = (p1[0], p1[1] - 14)
        ls = "--" if dashed else "-"

        if pts:
            all_pts = [p1] + pts + [p2]
            xs = [p[0] for p in all_pts]
            ys = [p[1] for p in all_pts]
            ax.plot(xs[:-1], ys[:-1], color=col, linewidth=lw, linestyle=ls, zorder=3)
            ax.add_patch(FancyArrowPatch(all_pts[-2], all_pts[-1], arrowstyle="-|>", mutation_scale=12, color=col, linewidth=lw, linestyle=ls, zorder=3))
            if lbl:
                mx, my = (pts[0][0] + pts[1][0]) / 2.0, pts[0][1] - 9
                ax.text(mx, my, lbl, ha="center", va="center", fontsize=7.6, color=col, fontweight="bold",
                        family="Trebuchet MS", bbox=dict(boxstyle="round,pad=0.16", facecolor="white", edgecolor="none", alpha=0.92), zorder=5)
        else:
            ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle="-|>", mutation_scale=12, color=col, linewidth=lw, linestyle=ls, zorder=3))
            if lbl:
                horiz = abs(p2[0] - p1[0]) >= abs(p2[1] - p1[1])
                mx = (p1[0] + p2[0]) / 2.0
                my = (p1[1] + p2[1]) / 2.0 - (11 if horiz else 0)
                ax.text(mx, my, lbl, ha="center", va="center", fontsize=7.4, color=col, fontweight="bold",
                        family="Trebuchet MS", bbox=dict(boxstyle="round,pad=0.16", facecolor="white", edgecolor="none", alpha=0.92), zorder=5)

    plt.subplots_adjust(left=0, right=1, top=1, bottom=0)
    plt.savefig(PNG_PATH, dpi=240, bbox_inches="tight", pad_inches=0.06)
    plt.close(fig)
    print(f"Rendered {PNG_PATH}")


if __name__ == "__main__":
    write_drawio()
    render_png()
