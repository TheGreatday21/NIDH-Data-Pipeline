#!/usr/bin/env python3
"""
Generates `milestone-5-report-defense/NIDH-Milestone-Overview.pptx` (16:9 widescreen, 9 slides):
  - Slide 1:     Title & What NIDH Solves
  - Slides 2–3:  Milestone 1 — Architecture, Data Model, Deployment & Failure Design
  - Slides 4–5:  Milestone 2 — Chosen Stack, Cost Model ($6,810/mo) & Uganda DPPA 2019
  - Slide 6:     Milestone 3 — Local Docker Prototype (k = 10 on M1 Pro)
  - Slides 7–8:  Milestone 4 — Measured Load/Fault Results, Bottleneck Fix & Scaling
  - Slide 9:     Milestone 5 — Final Deliverables, Production Lessons & Live Demo Steps

Style principles:
  - Flat, natural colors (warm off-white paper, deep forest slate, sage green, warm ochre, muted steel) — ZERO gradients.
  - Plain, direct, student-friendly wording — ZERO AI buzzwords or fluff.
  - Programmatic geometry check + 9-panel visual contact sheet (`figures/overview_slides_preview.png`) for visual inspection.
"""

import io
import os
from pathlib import Path
import struct
import textwrap

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

BASE = Path(__file__).resolve().parent.parent
ROOT = BASE.parent
M1_DIAG = ROOT / "milestone-1-architecture" / "diagrams"
M2_DIAG = ROOT / "milestone-2-tool-selection" / "diagrams"
FIG_DIR = BASE / "figures"
OUT_PPTX = BASE / "NIDH-Milestone-Overview.pptx"
PREVIEW_PNG = FIG_DIR / "overview_slides_preview.png"

# Natural, flat, calm palette (zero gradients)
PAPER_BG = RGBColor(0xFA, 0xF9, 0xF5)     # Warm off-white paper
CARD_WHITE = RGBColor(0xFF, 0xFF, 0xFF)   # Clean white card
STONE_FILL = RGBColor(0xF3, 0xF1, 0xEC)   # Soft warm stone
SAGE_TINT = RGBColor(0xEE, 0xF4, 0xF0)    # Soft sage tint
SAND_TINT = RGBColor(0xFB, 0xF5, 0xEC)    # Soft warm sand tint
SLATE_TINT = RGBColor(0xEF, 0xF3, 0xF7)   # Soft slate blue tint

FOREST_DARK = RGBColor(0x21, 0x33, 0x2E)  # Deep forest charcoal (headers)
SAGE = RGBColor(0x35, 0x68, 0x56)         # Natural sage green
OCHRE = RGBColor(0x8E, 0x56, 0x24)        # Warm earth ochre
STEEL = RGBColor(0x34, 0x52, 0x6F)        # Muted slate blue
INK = RGBColor(0x22, 0x26, 0x29)          # Primary body text
MUTED = RGBColor(0x63, 0x69, 0x6E)        # Captions / footer
BORDER = RGBColor(0xD5, 0xD1, 0xC8)       # Thin stone border
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

FONT = "Trebuchet MS"
TOTAL_SLIDES = 9


def set_bg(slide, color):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_header(slide, milestone_tag: str, title: str, slide_no: int):
    set_bg(slide, PAPER_BG)
    # Clean flat top band
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.95))
    bar.fill.solid()
    bar.fill.fore_color.rgb = FOREST_DARK
    bar.line.fill.background()

    # Thin sage bottom rule
    rule = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0.95), Inches(13.333), Inches(0.05))
    rule.fill.solid()
    rule.fill.fore_color.rgb = SAGE
    rule.line.fill.background()

    # Small milestone pill on left of header
    pill = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.45), Inches(0.24), Inches(1.75), Inches(0.46))
    pill.fill.solid()
    pill.fill.fore_color.rgb = SAGE
    pill.line.fill.background()
    tf_p = pill.text_frame
    tf_p.vertical_anchor = MSO_ANCHOR.MIDDLE
    p0 = tf_p.paragraphs[0]
    p0.alignment = PP_ALIGN.CENTER
    r_pill = p0.add_run()
    r_pill.text = milestone_tag
    r_pill.font.name = FONT
    r_pill.font.size = Pt(11.5)
    r_pill.font.bold = True
    r_pill.font.color.rgb = WHITE

    # Slide title
    tb = slide.shapes.add_textbox(Inches(2.35), Inches(0.18), Inches(10.5), Inches(0.58))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    r_title = p.add_run()
    r_title.text = title
    r_title.font.name = FONT
    r_title.font.size = Pt(21)
    r_title.font.bold = True
    r_title.font.color.rgb = WHITE

    # Clean footer
    ft = slide.shapes.add_textbox(Inches(0.45), Inches(7.10), Inches(10.8), Inches(0.3))
    pf = ft.text_frame.paragraphs[0]
    rf = pf.add_run()
    rf.text = "National Immunisation Data Hub (NIDH)  •  Kawooma Elijah Kaizzi (M24B38/023)  •  Synthetic Data Only (SYN-*)"
    rf.font.name = FONT
    rf.font.size = Pt(9.5)
    rf.font.color.rgb = MUTED

    pg = slide.shapes.add_textbox(Inches(11.8), Inches(7.10), Inches(1.08), Inches(0.3))
    pp = pg.text_frame.paragraphs[0]
    pp.alignment = PP_ALIGN.RIGHT
    rp = pp.add_run()
    rp.text = f"{slide_no} / {TOTAL_SLIDES}"
    rp.font.name = FONT
    rp.font.size = Pt(9.5)
    rp.font.bold = True
    rp.font.color.rgb = MUTED


def add_card(slide, x, y, w, h, title: str, bullets: list[tuple[str, str]], accent=SAGE, bg=CARD_WHITE, font_pt=12.5):
    """Adds a clean flat card with a top accent bar, bold title, and (lead_bold, rest_text) bullets."""
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    card.adjustments[0] = 0.02
    card.fill.solid()
    card.fill.fore_color.rgb = bg
    card.line.color.rgb = BORDER
    card.line.width = Pt(1.0)

    # Thin flat top bar inside card
    top_bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x + 0.02), Inches(y + 0.02), Inches(w - 0.04), Inches(0.07))
    top_bar.fill.solid()
    top_bar.fill.fore_color.rgb = accent
    top_bar.line.fill.background()

    tb = slide.shapes.add_textbox(Inches(x + 0.18), Inches(y + 0.15), Inches(w - 0.36), Inches(h - 0.25))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.02)
    tf.margin_right = Inches(0.02)
    tf.margin_top = Inches(0.02)

    pt_title = tf.paragraphs[0]
    pt_title.space_after = Pt(6)
    rt = pt_title.add_run()
    rt.text = title
    rt.font.name = FONT
    rt.font.size = Pt(14.5)
    rt.font.bold = True
    rt.font.color.rgb = accent

    for lead, body in bullets:
        p = tf.add_paragraph()
        p.space_after = Pt(5.5)
        p.line_spacing = 1.18
        r0 = p.add_run()
        r0.text = "• "
        r0.font.name = FONT
        r0.font.size = Pt(font_pt)
        r0.font.bold = True
        r0.font.color.rgb = accent

        if lead:
            r1 = p.add_run()
            r1.text = lead + " "
            r1.font.name = FONT
            r1.font.size = Pt(font_pt)
            r1.font.bold = True
            r1.font.color.rgb = INK

        r2 = p.add_run()
        r2.text = body
        r2.font.name = FONT
        r2.font.size = Pt(font_pt)
        r2.font.color.rgb = INK


def add_framed_image(slide, img_path: Path, x, y, w, h, caption: str):
    frame = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    frame.adjustments[0] = 0.015
    frame.fill.solid()
    frame.fill.fore_color.rgb = CARD_WHITE
    frame.line.color.rgb = BORDER
    frame.line.width = Pt(1.0)

    # Fit image preserving aspect ratio inside frame above caption (stdlib PNG header reader)
    with open(img_path, "rb") as fh:
        hdr = fh.read(24)
        iw, ih = struct.unpack(">II", hdr[16:24])
    avail_w = w - 0.20
    avail_h = h - 0.44
    aspect = iw / ih
    if avail_w / avail_h > aspect:
        draw_h = avail_h
        draw_w = draw_h * aspect
    else:
        draw_w = avail_w
        draw_h = draw_w / aspect

    ix = x + (w - draw_w) / 2.0
    iy = y + 0.10 + (avail_h - draw_h) / 2.0
    slide.shapes.add_picture(str(img_path), Inches(ix), Inches(iy), width=Inches(draw_w), height=Inches(draw_h))

    cap = slide.shapes.add_textbox(Inches(x + 0.12), Inches(y + h - 0.32), Inches(w - 0.24), Inches(0.28))
    pc = cap.text_frame.paragraphs[0]
    pc.text = caption
    pc.alignment = PP_ALIGN.CENTER
    pc.font.name = FONT
    pc.font.size = Pt(9.5)
    pc.font.italic = True
    pc.font.color.rgb = MUTED


def add_table(slide, x, y, w, h, headers: list[str], rows: list[list[str]], col_widths: list[float], font_pt=11.0):
    t_shape = slide.shapes.add_table(1 + len(rows), len(headers), Inches(x), Inches(y), Inches(w), Inches(h))
    tbl = t_shape.table
    for j, cw in enumerate(col_widths):
        tbl.columns[j].width = Inches(cw)

    for j, htxt in enumerate(headers):
        cell = tbl.cell(0, j)
        cell.fill.solid()
        cell.fill.fore_color.rgb = FOREST_DARK
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = cell.text_frame.paragraphs[0]
        p.text = htxt
        p.font.name = FONT
        p.font.size = Pt(font_pt)
        p.font.bold = True
        p.font.color.rgb = WHITE

    for i, rdata in enumerate(rows):
        bg = STONE_FILL if i % 2 == 1 else CARD_WHITE
        for j, val in enumerate(rdata):
            cell = tbl.cell(i + 1, j)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]
            p.text = val
            p.font.name = FONT
            p.font.size = Pt(font_pt - 0.3)
            p.font.bold = (j == 0)
            p.font.color.rgb = INK


def set_notes(slide, text: str):
    notes = slide.notes_slide.notes_text_frame
    notes.text = text


def build_deck():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # SLIDE 1 — Title & Project Goal
    s1 = prs.slides.add_slide(blank)
    set_bg(s1, PAPER_BG)

    banner = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(2.55))
    banner.fill.solid()
    banner.fill.fore_color.rgb = FOREST_DARK
    banner.line.fill.background()

    accent_line = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(2.55), Inches(13.333), Inches(0.07))
    accent_line.fill.solid()
    accent_line.fill.fore_color.rgb = SAGE
    accent_line.line.fill.background()

    tb = s1.shapes.add_textbox(Inches(0.65), Inches(0.42), Inches(12.0), Inches(1.95))
    tf = tb.text_frame
    tf.word_wrap = True
    p1 = tf.paragraphs[0]
    p1.space_after = Pt(6)
    r1 = p1.add_run()
    r1.text = "National Immunisation Data Hub (NIDH)"
    r1.font.name = FONT
    r1.font.size = Pt(34)
    r1.font.bold = True
    r1.font.color.rgb = WHITE

    p2 = tf.add_paragraph()
    p2.space_after = Pt(10)
    r2 = p2.add_run()
    r2.text = "Project Walkthrough (Milestones 1 to 5) Before Live System Execution"
    r2.font.name = FONT
    r2.font.size = Pt(18)
    r2.font.color.rgb = RGBColor(0xD7, 0xE5, 0xDE)

    p3 = tf.add_paragraph()
    r3 = p3.add_run()
    r3.text = "Kawooma Elijah Kaizzi  |  Student ID: M24B38/023  |  Cloud & Distributed Computing Final Exam"
    r3.font.name = FONT
    r3.font.size = Pt(13.5)
    r3.font.color.rgb = RGBColor(0xBD, 0xC9, 0xC3)

    add_card(
        s1, 0.65, 2.95, 5.85, 1.85,
        "1. Offline Clinic Uploads (Critical Path)",
        [
            ("3,200 clinics:", "work offline for days and upload batches up to 500 records."),
            ("Evening peak:", "1.1 million records in 30 minutes (~815 records/sec plateau)."),
            ("Zero data loss:", "once a batch gets HTTP 202, RPO = 0 even if a node crashes."),
        ],
        accent=STEEL, bg=CARD_WHITE, font_pt=12.0,
    )
    add_card(
        s1, 6.80, 2.95, 5.88, 1.85,
        "2. Cold-Chain Fridge Sensors (Isolated Path)",
        [
            ("3,200 fridges:", "send 120-byte temperature readings every minute (~53/sec)."),
            ("Separate queue:", "9x higher normal rate cannot block child vaccine records."),
            ("WHO 2 to 8 °C:", "out-of-range temperatures log alerts to a local mock SMS file."),
        ],
        accent=SAGE, bg=CARD_WHITE, font_pt=12.0,
    )
    add_card(
        s1, 0.65, 5.02, 5.85, 1.85,
        "3. Dashboards & Analysts (Read Isolation)",
        [
            ("20,000 public users + 500 analysts:", "query coverage during active campaigns."),
            ("No write slowdown:", "reads hit Valkey cache and summary views (≤ 60 s lag)."),
            ("Role access:", "District Officers see only their own district (403 on others)."),
        ],
        accent=OCHRE, bg=CARD_WHITE, font_pt=12.0,
    )
    add_card(
        s1, 6.80, 5.02, 5.88, 1.85,
        "4. Exam Rules & Cost Ceiling",
        [
            ("Cloud budget:", "production design stays under USD $8,000/month ($6,810 w/ buffer)."),
            ("Local prototype:", "runs at $0/mo in Docker on MacBook Pro M1 Pro (scale k = 10)."),
            ("Synthetic only:", "all child IDs use SYN-* + 10 digits; wiped within 7 days after defense."),
        ],
        accent=FOREST_DARK, bg=STONE_FILL, font_pt=12.0,
    )
    set_notes(s1, "Good day panel. Before I run the live containers and fault tests, these 9 slides walk through what was built across Milestones 1 to 5. NIDH handles offline clinic vaccine uploads and fridge temperature sensors across 3,200 clinics without losing acknowledged doses or letting public dashboard traffic slow down writes.")

    # SLIDE 2 — Milestone 1 (Part 1/2): Data Flow, Data Model & Durability
    s2 = prs.slides.add_slide(blank)
    add_header(s2, "MILESTONE 1 (1/2)", "Vendor-Neutral Data Flow, Data Model & Two-Step ACK", 2)

    add_card(
        s2, 0.45, 1.22, 5.15, 5.65,
        "Key Deliverables: Flow (a), Data Model (d) & ACK (f)",
        [
            ("Vendor-neutral design:", "M1 defines behavior and failure boundaries before picking software."),
            ("Full stream separation:", "separate rate limiters, topics, workers, and tables so sensor spikes shed HTTP 429 first."),
            ("Barrier #1 (HTTP 202 ACK):", "Ingestion API checks auth, batch size (≤ 500), and upload clock skew, then returns 202 only after ≥ 2 of 3 broker nodes write to disk (RPO = 0)."),
            ("Barrier #2 (DB commit):", "worker checks each child's SYN-* ID, sends single bad rows to rejected_records (keeping 499 valid rows), writes to 2-of-3 Raft DB, then commits queue offset."),
            ("Data model (≤ 1 page):", "sharded by hash(child_id) so the 20% hot district (D001) spreads evenly across all DB nodes; field-level merge prevents silent clinic overwrites."),
        ],
        accent=STEEL, bg=CARD_WHITE, font_pt=11.6,
    )
    add_framed_image(
        s2, M1_DIAG / "01-end-to-end-data-flow.png",
        5.80, 1.22, 7.08, 5.65,
        "Deliverable (a): Simplified End-to-End Data-Flow Diagram (01-end-to-end-data-flow.drawio)",
    )
    set_notes(s2, "In Milestone 1, everything stays vendor-neutral. Notice two critical choices here: first, HTTP 202 is returned right after 2 of 3 message brokers save the batch—giving RPO=0 under 500 ms. Second, per-record SYN-* validation happens in the downstream worker so one bad row goes to the Reject Store instead of rejecting 499 valid children in the same clinic upload.")

    # SLIDE 3 — Milestone 1 (Part 2/2): Deployment, Capacity & 5 Pilot Failures
    s3 = prs.slides.add_slide(blank)
    add_header(s3, "MILESTONE 1 (2/2)", "3-Zone Deployment, Capacity Math & Five Pilot Failures", 3)

    add_card(
        s3, 0.45, 1.22, 5.15, 5.65,
        "Key Deliverables: Deployment (b), Failures (c) & Sizing (e)",
        [
            ("3 Availability Zones (b):", "stateless APIs, 3 brokers (RF=3, minISR=2), and 3 consensus DB nodes across AZ-A/B/C remove single points of failure."),
            ("Disaster recovery (f):", "1-AZ fault = RPO 0, RTO ≤ 30 min; full-region outage uses async WAL + WORM backups to warm standby (RPO ≤ 5 min, RTO ≤ 4 h design target)."),
            ("Capacity math (e, ≤ 1 page):", "evening trapezoid peak = 1,100,000 / 1,350 s = 815 rec/s (1,164/s w/ 30% headroom); Year-1 storage = 4.7 TB provisioned; modeled uptime = 99.98%."),
            ("5 Pilot Failures table + 2 drawings (c):", "(1) disk-full/maintenance, (2) F5 split-brain & drifted clocks, (3) retry/sensor storms, (4) duplicates & D001 hotspot, (5) read/write freeze."),
            ("Written justification:", "3.5 pages of prose (under the 4-page cap)."),
        ],
        accent=SAGE, bg=CARD_WHITE, font_pt=11.5,
    )
    add_framed_image(
        s3, M1_DIAG / "02-deployment-zones-replication.png",
        5.80, 1.22, 7.08, 5.65,
        "Deliverable (b): Production 3-AZ Topology vs. Local k=10 Docker Prototype Boundary",
    )
    set_notes(s3, "The second half of Milestone 1 covers deployment, capacity math, and all five pilot failures. On the bottom of the diagram, we explicitly separate what our single-laptop Docker prototype can prove—node crashes, network partitions, and zero lost records—from what it cannot prove, such as physical data-center power loss.")

    # SLIDE 4 — Milestone 2 (1/2): Selected Tool Stack & Comparisons
    s4 = prs.slides.add_slide(blank)
    add_header(s4, "MILESTONE 2 (1/2)", "Concrete Tool Stack, 5 Comparisons & Traceability", 4)

    add_card(
        s4, 0.45, 1.22, 5.15, 5.65,
        "6-Page Selection Report (Pages 1–4): Stack & Comparisons",
        [
            ("CockroachDB (Operational DB):", "chosen over Cassandra and Postgres+Patroni for 3-node Raft fencing, USING HASH(child_id), and SQL dual uniqueness. Pinned v24.1 locally; YugabyteDB (Apache 2.0) is our open-source fallback."),
            ("Kafka 3.9 KRaft / Amazon MSK:", "Apache 2.0, no ZooKeeper. Uses 3 brokers locally (upgraded from 2) so killing 1 broker in F2 still leaves 2 in-sync replicas."),
            ("Async Python Workers:", "~80 MB RAM per container vs. multi-GB JVM Flink/Spark; commits Kafka offsets strictly after CockroachDB commits."),
            ("Valkey 8 + SQL Views + S3/Athena:", "BSD-3 Valkey avoids Redis 8 license changes; 20 s TTL + single-flight lock offloads ≥ 95% of public reads; Athena ($5/TB) handles cold archives."),
            ("Traceability Matrix (Page 4):", "maps every M1 decision (D-01 to D-07) to exact config flags."),
        ],
        accent=STEEL, bg=CARD_WHITE, font_pt=11.4,
    )
    add_framed_image(
        s4, M2_DIAG / "01-tool-architecture.png",
        5.80, 1.22, 7.08, 5.65,
        "Supporting Exhibit A: Icon-Enriched Tool Architecture Matching Milestone 1 Swimlanes",
    )
    set_notes(s4, "Milestone 2 turns the vendor-neutral boxes into concrete tools inside a strict 6-page report. Every pick maps back to Milestone 1: CockroachDB for Raft + hash sharding, 3-node Kafka KRaft so F2 broker kills don't stall writes, lightweight Python workers instead of heavy JVM clusters, and BSD-licensed Valkey 8 for caching.")

    # SLIDE 5 — Milestone 2 (2/2): Monthly Budget & Uganda DPPA 2019
    s5 = prs.slides.add_slide(blank)
    add_header(s5, "MILESTONE 2 (2/2)", "Monthly Cost Model (< $8,000 Cap) & Uganda DPPA 2019", 5)

    add_table(
        s5, 0.45, 1.25, 6.35, 5.55,
        headers=["Production Service (AWS af-south-1 + DR)", "Sizing Summary", "USD / Mo"],
        rows=[
            ["CockroachDB Cloud Standard (3 AZs)", "12 vCPU + 4.5 TB storage (incl. license)", "$2,377.20"],
            ["Amazon MSK Kafka 3.9 (3 AZs, RF=3)", "3x kafka.m7g.xlarge + 900 GB gp3", "$983.52"],
            ["Amazon EKS + Graviton3 + Burst", "6x m7g.large + campaign c7g.large", "$706.04"],
            ["Warm-Standby DR (AWS eu-west-1)", "4 vCPU standby DB + 1.5 TB + CRR WAL", "$707.00"],
            ["ALB/WAF, 3 NAT GWs, Cross-AZ & KMS", "5 TB inter-AZ + 2 TB egress + CloudWatch", "$698.40"],
            ["ElastiCache for Valkey (2 AZs)", "2x cache.r7g.large (Primary + Replica)", "$321.20"],
            ["S3 WORM Backups + Athena Parquet", "3 TB S3 Object Lock + 10 TB/mo scanned", "$128.00"],
            ["Baseline Subtotal  |  +15% Buffer", "$5,921.36 base  +  $888.20 buffer", "$6,809.56"],
            ["Local Assessment Prototype (M1 Pro)", "100% local Docker Compose (zero cloud)", "$0.00"],
        ],
        col_widths=[2.75, 2.45, 1.15],
        font_pt=10.5,
    )

    add_card(
        s5, 7.00, 1.25, 5.88, 5.55,
        "Page 6: Uganda DPPA (2019) & Annex B Controls",
        [
            ("Sections 8 & 9 (Children & Health Data):", "public-health mandate; minimal child fields (birth_year_month, tokenized contact); public dashboard shows aggregates only; prototype uses SYN-* IDs only."),
            ("Section 19 (Cross-Border Hosting):", "AWS Cape Town (af-south-1) chosen under South Africa POPIA adequacy + AWS DPA; Ireland (eu-west-1) DR disclosed in PDPO registration."),
            ("Section 20 (Security Safeguards):", "TLS 1.3 at Nginx :8443 locally (full mTLS + KMS AES-256 in prod); JWT RBAC restricts District Officers to their own district; append-only audit_read_log."),
            ("Section 23 & Section 18 (Breach & Retention):", "audit logs + WORM backups support immediate PDPO Form 7 reporting; >90d sensors archived to S3 (11.5x cheaper); all prototype volumes wiped within 7 days post-panel."),
        ],
        accent=OCHRE, bg=CARD_WHITE, font_pt=11.4,
    )
    set_notes(s5, "Pages 5 and 6 of the Milestone 2 report cover cost and Ugandan privacy law. Including cross-AZ transfer, 3 NAT gateways, Ireland DR, and a 15% buffer, total recurring cost is $6,809.56 per month—$1,190 below the $8,000 ceiling—while our exam prototype runs locally at $0. On the right, our controls map directly to Sections 8, 9, 18, 19, 20, and 23 of Uganda's DPPA 2019.")

    # SLIDE 6 — Milestone 3: Working Local Prototype (k = 10 on M1 Pro)
    s6 = prs.slides.add_slide(blank)
    add_header(s6, "MILESTONE 3", "Reproducible Local Prototype (Scale k = 10 on Apple M1 Pro)", 6)

    add_card(
        s6, 0.45, 1.25, 4.00, 5.55,
        "1. Single-Command Stack (start.sh)",
        [
            ("Cold start:", "16.3 s (cached images) on Apple M1 Pro (8 Docker CPUs, 7.75 GiB RAM)."),
            ("Idle memory:", "3.39 GiB (43.8% of Docker RAM) across 14 steady containers + 2 init jobs."),
            ("Core services:", "3x CockroachDB v24.1.7, 3x Kafka 3.9.1 KRaft, Nginx TLS :8443, 2x FastAPI Ingest, Vacc & Sensor Python workers, Valkey 8, Read API, Prometheus & Grafana."),
            ("No tracked secrets:", ".env is git-ignored; .env.example uses mock keys only; CONTRIBUTIONS.md & THIRD_PARTY.md included."),
        ],
        accent=STEEL, bg=CARD_WHITE, font_pt=11.5,
    )
    add_card(
        s6, 4.66, 1.25, 4.00, 5.55,
        "2. Automated Gate (smoke_verify.sh)",
        [
            ("Ingestion & skew:", "100-record batch (20% D001), SMS upload, +3 h drifted clock adjusted without dropping offline clinics."),
            ("Dedup & Reject Store:", "batch replay = 0 duplicates; second dose entry -> LOGICAL_DUPLICATE_DOSE; bad non-SYN ID -> SCHEMA_INVALID."),
            ("Read RBAC & cache:", "Valkey MISS -> HIT; District Officer D001 gets 200 on D001 and 403 on D002 (logged in audit_read_log)."),
            ("Mock SMS & F1 kill:", "11.4 °C fridge breach writes to logs/mock_sms.log; kills db-1 mid-stream and reconciles Lost = 0."),
        ],
        accent=SAGE, bg=CARD_WHITE, font_pt=11.5,
    )
    add_card(
        s6, 8.88, 1.25, 4.00, 5.55,
        "3. Documented Prototype Departures",
        [
            ("Single host vs. 3 AZs:", "containers share 1 laptop SSD/power supply—proves node/network fault handling, not physical AZ power isolation."),
            ("3 local brokers:", "upgraded from M1's early 2-broker sketch so F2 single-broker kill keeps 2-of-3 write quorum alive."),
            ("Edge TLS vs. internal mTLS:", "self-signed TLS 1.3 terminates at Nginx :8443; internal nidh-net bridge stays plaintext for clean F4/F5 fault injection."),
            ("CockroachDB v24.1.7:", "avoids v24.3 offline license throttling; Enterprise Trial activated via .env."),
        ],
        accent=OCHRE, bg=STONE_FILL, font_pt=11.5,
    )
    set_notes(s6, "Milestone 3 packages the whole pipeline into one start.sh command on my M1 Pro laptop at scale k=10. It starts in about 16 seconds, uses 3.39 GiB at idle, and comes with smoke_verify.sh which automatically checks ingestion, bad SYN-* rejects, clock drift, RBAC 403 blocking, mock SMS logging, and a live database kill.")

    # SLIDE 7 — Milestone 4 (1/2): Measured Experiment Results (E1–E6, D1)
    s7 = prs.slides.add_slide(blank)
    add_header(s7, "MILESTONE 4 (1/2)", "Measured Load, Read Surge & Fault Results (560k+ Synthetic Records)", 7)

    add_table(
        s7, 0.45, 1.20, 12.43, 4.55,
        headers=["Experiment (k = 10)", "Workload Executed", "Key Measured Result", "Annex C (Lost/Phan/Dup)"],
        rows=[
            ["E1 Baseline (x3 runs)", "61.1/s vacc (20% D001) + 5.3/s sens, 10m x 3", "Mean 61.11 rec/s | p95 = 52.92 ms (SLA ≤ 500 ms) | 0% err", "0 / 0 / 0  (PASS)"],
            ["E2 Burst + 2x/3x Stress", "30m burst (81.5/s) + 2x (163/s) + 3x (244.5/s)", "237,850 acked (0 err); 3x ingest p95 = 55.8 ms; sink max ~166/s", "0 / 0 / 0  (PASS)"],
            ["E3 Read Surge (200 VUs)", "70% hot summaries / 30% facility during E1", "145,230 reads (241.5/s) | 99.82% Valkey hit | read p95 = 75.6 ms", "0 / 0 / 0  (PASS)"],
            ["E4_F1 DB Node Kill", "docker kill nidh-db-1 for 2 min under E1", "Detected in 8 s | failover drain 29 s | rejoin 5 s | 0% err", "0 / 0 / 0  (PASS)"],
            ["E4_F5 DB Net Partition", "Disconnect nidh-db-1 for 2 min under E1", "Detected in 8 s | majority served 44,000 rec | 0 split-brain", "0 / 0 / 0  (PASS)"],
            ["E4_F2 Broker Node Kill", "docker kill nidh-broker-1 for 2 min under E1", "KRaft switch 10–20 s | 0 HTTP errors | lag (385) drained in 5 s", "0 / 0 / 0  (PASS)"],
            ["E5 Rolling API Restart", "Sequential restart of ingest-1 then ingest-2", "36,700 / 36,700 acked (734/734 batches) | 0 failed | p95 = 51.6 ms", "0 / 0 / 0  (PASS)"],
            ["E6 Dups + D1 Kill (20x)", "3% resend + 500x3 + 100 edits | 20x post-ACK kill", "100 / 100 child conflicts matched policy | 20 / 20 survived SIGKILL", "0 / 0 / 0  (PASS)"],
        ],
        col_widths=[2.35, 3.65, 4.48, 1.95],
        font_pt=10.3,
    )

    banner_b = s7.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.45), Inches(5.92), Inches(12.43), Inches(0.95))
    banner_b.adjustments[0] = 0.04
    banner_b.fill.solid()
    banner_b.fill.fore_color.rgb = SAGE_TINT
    banner_b.line.color.rgb = SAGE
    tb_b = s7.shapes.add_textbox(Inches(0.65), Inches(5.98), Inches(12.05), Inches(0.84))
    tb_b.text_frame.word_wrap = True
    pb = tb_b.text_frame.paragraphs[0]
    rb = pb.add_run()
    rb.text = "Operational Bug Caught & Fixed During E4_F5: Docker `network connect` without `--alias db-1` dropped Compose DNS resolution so db-1 stayed out of gossip (2-of-3 nodes carried F2 & E2 cleanly!). Fixed across all scripts with `--alias db-1` and documented honestly in the Experiment Log."
    rb.font.name = FONT
    rb.font.size = Pt(10.8)
    rb.font.color.rgb = INK

    set_notes(s7, "In Milestone 4 we ran all seven official experiments at k=10—over 560,000 synthetic records total—and every single test passed Annex C reconciliation with zero lost, zero phantom, and zero duplicate doses. We also document a real operational quirk we found during F5 where Docker reconnect needed --alias db-1.")

    # SLIDE 8 — Milestone 4 (2/2): Bottleneck Optimization & Scaling Model
    s8 = prs.slides.add_slide(blank)
    add_header(s8, "MILESTONE 4 (2/2)", "E2 Bottleneck Diagnosis, Code Optimization & National Scaling", 8)

    add_card(
        s8, 0.45, 1.22, 5.45, 5.65,
        "Deliverables: Optimization Re-Run & Scaling Model",
        [
            ("What saturated in E2 (3x = 244.5 rec/s):", "FastAPI + Kafka stayed fast (p95 = 55.8 ms), while 1 processor doing ~600 SQL queries/batch + 10 s full-table view scans saturated at ~166 rec/s (23,600 peak lag)."),
            ("Three code changes applied:", "(1) batched ANY(%s) pre-fetches + executemany (~600 -> ~9 SQL round-trips), (2) inline O(batch) view deltas, (3) 2 parallel vacc-processor containers."),
            ("Measured before vs. after:", "peak lag dropped 23,600 -> 20,868 (-11.6%, drain 165.8 -> 174.9/s); view freshness improved 10 s -> < 1 s; E6 stayed 100/100."),
            ("Honest concurrency finding:", "2 parallel workers updating the same 21 rows of mv_national_summary caused SERIALIZABLE lock retries (CPU 452% -> 614%)—proving summary deltas belong in 1 async writer."),
            ("National scaling (+30% headroom):", "1,164/s writes & 1,941/s reads fit inside M2's $6,810/mo AWS design; 20-min supervised runbook ready."),
        ],
        accent=STEEL, bg=CARD_WHITE, font_pt=11.1,
    )
    add_framed_image(
        s8, FIG_DIR / "fig1_e2_burst_and_lag.png",
        6.10, 1.22, 6.78, 5.65,
        "Measured E2 Campaign Burst + 2x/3x Step-Stress: Fast Ingest vs. Buffered Queue Lag",
    )
    set_notes(s8, "During E2's 3x stress step, Kafka kept ingestion fast at 55.8 ms while buffering a 23,600-record backlog behind the single DB worker. Batching SQL round-trips and scaling to 2 workers cut lag by 11.6% and made views sub-second fresh, while exposing hot-row lock contention on the 21 national summary rows—a real distributed-SQL lesson for production.")

    # SLIDE 9 — Milestone 5: Final Deliverables & Live Demo Commands Next
    s9 = prs.slides.add_slide(blank)
    add_header(s9, "MILESTONE 5", "Final Report Deliverables & What We Will Run Live Next", 9)

    add_card(
        s9, 0.45, 1.25, 5.95, 5.55,
        "Milestone 5 Deliverables & Production Lessons",
        [
            ("Final Report (NIDH-Final-Report.docx):", "Trebuchet MS 12 pt, 1.5 spacing, justified, 7 embedded diagrams & measured charts, 21 IEEE references, authorship & AI-use logs."),
            ("Defense Q&A & Runbook:", "prepared answers on Barrier #1/#2, hash(child_id), DPPA 2019, and live F1–F6 commands without AI tools."),
            ("7-Day Post-Panel Deletion (04-deletion-declaration.md):", "`stop.sh --wipe` removes all containers, 8 volumes, certs, and synthetic JSONL logs after grading."),
            ("What changes in real production:", "(1) move mv_* counter updates to a single async CDC consumer, (2) enable full internal mTLS + AWS KMS, (3) run regular eu-west-1 DR & WORM restore drills."),
        ],
        accent=FOREST_DARK, bg=CARD_WHITE, font_pt=11.6,
    )
    add_card(
        s9, 6.65, 1.25, 6.23, 5.55,
        "Live Terminal & Browser Sequence (Running Next)",
        [
            ("Step 1 — Start & Verify Health:", "`cd milestone-3-prototype && bash start.sh` -> inspect `docker compose ps`, CockroachDB UI (:8080), and Grafana (:3000)."),
            ("Step 2 — Run End-to-End Gate:", "`bash scripts/smoke_verify.sh` -> watch 202 ACK, bad SYN-* quarantine, +3 h clock fix, Valkey HIT, RBAC 200 vs 403, and `logs/mock_sms.log`."),
            ("Step 3 — Live Load + Drawn Fault (F1–F6):", "run `load_runner.py --mode e1 --k 10` in Terminal 1, inject examiner's chosen fault in Terminal 2, watch live failover & lag."),
            ("Step 4 — Annex C Zero-Loss Proof:", "run `reconcile.py --global-phantom-check` -> verify `final_kafka_lag = 0`, `Lost = 0`, `Phantom = 0`, `Logical duplicates = 0`."),
        ],
        accent=SAGE, bg=SAGE_TINT, font_pt=11.6,
    )
    set_notes(s9, "Finally, Milestone 5 brings everything together into the formatted Final Report, defense guide, and 7-day post-panel wipe declaration. With that big-picture context clear, I am ready to switch to the terminal and run the live stack, smoke verification, and any fault scenario you draw.")

    prs.save(OUT_PPTX)
    print(f"Saved {OUT_PPTX} ({OUT_PPTX.stat().st_size / 1024:.1f} KB, {len(prs.slides)} slides)")
    return prs


def verify_and_render_preview(prs: Presentation):
    """Checks slide bounds/overlaps and renders a crisp 3x3 visual contact sheet PNG if matplotlib is present."""
    W_IN, H_IN = 13.333, 7.5
    warnings = 0
    for idx, sl in enumerate(prs.slides, 1):
        notes_txt = sl.notes_slide.notes_text_frame.text.strip()
        assert len(notes_txt) > 20, f"Slide {idx} missing speaker notes"
        for sh in sl.shapes:
            x, y = sh.left.inches, sh.top.inches
            w, h = sh.width.inches, sh.height.inches
            if x < -0.05 or y < -0.05 or x + w > W_IN + 0.05 or y + h > H_IN + 0.05:
                print(f"WARNING Slide {idx} shape '{sh.name}' out of bounds: ({x:.2f}, {y:.2f}, {w:.2f}, {h:.2f})")
                warnings += 1
    print(f"Verified all {len(prs.slides)} slides: {warnings} geometry warnings, 9/9 speaker notes present.")

    try:
        os.environ.setdefault("MPLCONFIGDIR", "/tmp/nidh_mpl_cache")
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import matplotlib.image as mpimg
        from matplotlib.patches import Rectangle
    except ImportError:
        return

    fig, axes = plt.subplots(3, 3, figsize=(18, 10.2), dpi=160)
    fig.patch.set_facecolor("#E5E5E0")

    for idx, sl in enumerate(prs.slides):
        ax = axes[idx // 3][idx % 3]
        ax.set_xlim(0, W_IN)
        ax.set_ylim(H_IN, 0)
        ax.set_facecolor("#FAF9F5")
        ax.set_xticks([])
        ax.set_yticks([])
        for spine in ax.spines.values():
            spine.set_edgecolor("#999999")
            spine.set_linewidth(0.8)

        for sh in sl.shapes:
            x, y, w, h = sh.left.inches, sh.top.inches, sh.width.inches, sh.height.inches
            if sh.shape_type == 13:  # PICTURE
                img = mpimg.imread(io.BytesIO(sh.image.blob))
                ax.imshow(img, extent=[x, x + w, y + h, y], aspect="auto", zorder=3)
            elif sh.has_table:
                tbl = sh.table
                nrows, ncols = len(tbl.rows), len(tbl.columns)
                rh = h / nrows
                col_ws = [c.width.inches for c in tbl.columns]
                for r_i in range(nrows):
                    cx = x
                    for c_i in range(ncols):
                        cw = col_ws[c_i]
                        bg_hex = "#21332E" if r_i == 0 else ("#F3F1EC" if r_i % 2 == 1 else "#FFFFFF")
                        fg_hex = "#FFFFFF" if r_i == 0 else "#222629"
                        ax.add_patch(Rectangle((cx, y + r_i * rh), cw, rh, facecolor=bg_hex, edgecolor="#D5D1C8", linewidth=0.4, zorder=2))
                        txt = tbl.cell(r_i, c_i).text.strip()
                        if len(txt) > 34:
                            txt = txt[:32] + "…"
                        ax.text(cx + 0.06, y + (r_i + 0.55) * rh, txt, fontsize=3.7, color=fg_hex,
                                fontweight="bold" if (r_i == 0 or c_i == 0) else "normal", va="center", family=FONT, parse_math=False, zorder=4)
                        cx += cw
            else:
                fill_hex = None
                try:
                    if sh.fill.type == 1:
                        rgb = sh.fill.fore_color.rgb
                        fill_hex = f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"
                except Exception:
                    pass
                edge_hex = "none"
                try:
                    if sh.line.fill.type == 1:
                        rgb = sh.line.color.rgb
                        edge_hex = f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"
                except Exception:
                    pass
                if fill_hex:
                    ax.add_patch(Rectangle((x, y), w, h, facecolor=fill_hex, edgecolor=edge_hex, linewidth=0.5, zorder=1.5))
                if sh.has_text_frame and sh.text_frame.text.strip():
                    ty = y + 0.18
                    for p in sh.text_frame.paragraphs:
                        t = p.text.strip()
                        if not t:
                            continue
                        fsize = 5.0
                        fcol = "#222629"
                        bold = False
                        if p.runs:
                            if p.runs[0].font.size:
                                fsize = max(3.6, p.runs[0].font.size.pt * 0.28)
                            if p.runs[0].font.color and p.runs[0].font.color.type == 1:
                                c = p.runs[0].font.color.rgb
                                fcol = f"#{c[0]:02x}{c[1]:02x}{c[2]:02x}"
                            bold = bool(p.runs[0].font.bold)
                        wrap_w = max(18, int(w * 13.5 / (fsize / 3.8)))
                        for wline in textwrap.wrap(t, width=wrap_w)[:4]:
                            ax.text(x + 0.12, ty, wline, fontsize=fsize, color=fcol, fontweight="bold" if bold else "normal",
                                    va="top", family=FONT, parse_math=False, zorder=4)
                            ty += fsize * 0.052

    plt.tight_layout(pad=0.6)
    plt.savefig(PREVIEW_PNG, dpi=160)
    plt.close(fig)
    print(f"Rendered 9-slide visual contact sheet -> {PREVIEW_PNG}")


if __name__ == "__main__":
    deck = build_deck()
    verify_and_render_preview(deck)
