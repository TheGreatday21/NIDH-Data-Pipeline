#!/usr/bin/env python3
"""Build Milestone 5 12-minute individual defense presentation (.pptx) and evidence/slides_claims.csv.

Enforces: 12 slides, 11:00 target speaking time, <= 1,600 speaker-notes words, zero rejected
alternatives on slides, and bounding-box overlap assertions.
"""
import csv
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

M5_DIR = Path(__file__).resolve().parents[1]
RESULTS_CSV = M5_DIR / "evidence" / "results.csv"
FIG_DIR = M5_DIR / "figures"
OUT_PPTX = M5_DIR / "NIDH_Presentation_12min.pptx"
OUT_CLAIMS = M5_DIR / "evidence" / "slides_claims.csv"

FONT_NAME = "Trebuchet MS"

# Cohesive flat editorial palette matching rebuilt Matplotlib figures
NAVY = RGBColor(0x1E, 0x3A, 0x5F)
TEAL = RGBColor(0x2B, 0x6E, 0x6C)
TERRA = RGBColor(0xC0, 0x6C, 0x3E)
SAGE = RGBColor(0x4E, 0x82, 0x60)
CRIMSON = RGBColor(0xA6, 0x3A, 0x3A)
DARK = RGBColor(0x1A, 0x20, 0x2C)
SLATE = RGBColor(0x5B, 0x67, 0x70)
BG_LIGHT = RGBColor(0xF8, 0xF9, 0xFA)
CARD_BG = RGBColor(0xFF, 0xFF, 0xFF)
SOFT_BLUE = RGBColor(0xEE, 0xF3, 0xF8)
SOFT_RED = RGBColor(0xFD, 0xF1, 0xF0)
BORDER = RGBColor(0xD5, 0xDC, 0xE4)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)


def load_results():
    out = {}
    with RESULTS_CSV.open() as fp:
        for r in csv.DictReader(fp):
            out[(r["experiment"], r["metric"])] = r["value"]
    return out


def set_slide_bg(slide, color: RGBColor):
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def mk_run(paragraph, text: str):
    r = paragraph.add_run()
    r.text = str(text)
    return r


def add_header(slide, title: str, tag: str, time_str: str, slide_num: int):
    # Top clean bar + accent line (flat editorial look, no gradients)
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.96))
    bar.fill.solid()
    bar.fill.fore_color.rgb = NAVY
    bar.line.fill.background()

    accent = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0.96), Inches(13.333), Inches(0.06))
    accent.fill.solid()
    accent.fill.fore_color.rgb = TERRA if "COST" in title or "OPTIMIZATION" in title.upper() else TEAL
    accent.line.fill.background()

    tb = slide.shapes.add_textbox(Inches(0.55), Inches(0.14), Inches(9.9), Inches(0.72))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]
    r1 = mk_run(p, title)
    r1.font.name = FONT_NAME
    r1.font.size = Pt(22)
    r1.font.bold = True
    r1.font.color.rgb = WHITE

    p2 = tf.add_paragraph()
    r2 = mk_run(p2, tag)
    r2.font.name = FONT_NAME
    r2.font.size = Pt(11.5)
    r2.font.color.rgb = RGBColor(0xD5, 0xE3, 0xF0)

    # Time + Slide pill on top right
    pill = slide.shapes.add_textbox(Inches(10.65), Inches(0.22), Inches(2.15), Inches(0.52))
    ptf = pill.text_frame
    ptf.margin_left = ptf.margin_right = ptf.margin_top = ptf.margin_bottom = 0
    pp = ptf.paragraphs[0]
    pp.alignment = PP_ALIGN.RIGHT
    rr = mk_run(pp, f"Slide {slide_num}/12  |  {time_str}")
    rr.font.name = FONT_NAME
    rr.font.size = Pt(12)
    rr.font.bold = True
    rr.font.color.rgb = RGBColor(0xE8, 0xEE, 0xF5)


def add_footer(slide, text: str):
    tb = slide.shapes.add_textbox(Inches(0.55), Inches(7.05), Inches(12.23), Inches(0.32))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]
    r = mk_run(p, text)
    r.font.name = FONT_NAME
    r.font.size = Pt(10)
    r.font.color.rgb = SLATE


def add_card(slide, left, top, width, height, title: str = "", bullets=None, bg: RGBColor = CARD_BG, border: RGBColor = BORDER, title_color: RGBColor = NAVY, body_pt: float = 14.0):
    box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
    box.adjustments[0] = 0.03
    box.fill.solid()
    box.fill.fore_color.rgb = bg
    box.line.color.rgb = border
    box.line.width = Pt(1.0)

    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.TOP
    tf.margin_left = Inches(0.18)
    tf.margin_right = Inches(0.18)
    tf.margin_top = Inches(0.14)
    tf.margin_bottom = Inches(0.10)

    first = True
    if title:
        p = tf.paragraphs[0]
        p.space_after = Pt(5)
        r = mk_run(p, title)
        r.font.name = FONT_NAME
        r.font.size = Pt(15.5)
        r.font.bold = True
        r.font.color.rgb = title_color
        first = False

    for b in (bullets or []):
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.space_after = Pt(4)
        p.line_spacing = 1.15
        if isinstance(b, tuple):
            lead, rest = b
            r0 = mk_run(p, lead)
            r0.font.name = FONT_NAME
            r0.font.size = Pt(body_pt)
            r0.font.bold = True
            r0.font.color.rgb = NAVY
            r1 = mk_run(p, rest)
            r1.font.name = FONT_NAME
            r1.font.size = Pt(body_pt)
            r1.font.color.rgb = DARK
        else:
            r1 = mk_run(p, b)
            r1.font.name = FONT_NAME
            r1.font.size = Pt(body_pt)
            r1.font.color.rgb = DARK
    return box


def add_picture_fitted(slide, filename: str, left: float, top: float, max_w: float, max_h: float):
    img_path = FIG_DIR / filename
    with Image.open(img_path) as im:
        iw, ih = im.size
    ratio = min(max_w / iw, max_h / ih)
    w = iw * ratio
    h = ih * ratio
    dx = left + (max_w - w) / 2.0
    dy = top + (max_h - h) / 2.0
    pic = slide.shapes.add_picture(str(img_path), Inches(dx), Inches(dy), width=Inches(w), height=Inches(h))
    return pic


def add_table(slide, left: float, top: float, width: float, height: float, headers, rows, col_widths, font_pt: float = 13.0):
    shape = slide.shapes.add_table(len(rows) + 1, len(headers), Inches(left), Inches(top), Inches(width), Inches(height))
    tbl = shape.table
    for ci, cw in enumerate(col_widths):
        tbl.columns[ci].width = Inches(cw)

    for ci, h in enumerate(headers):
        cell = tbl.cell(0, ci)
        cell.fill.solid()
        cell.fill.fore_color.rgb = NAVY
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.margin_left = Inches(0.10)
        cell.margin_right = Inches(0.10)
        cell.margin_top = Inches(0.05)
        cell.margin_bottom = Inches(0.05)
        p = cell.text_frame.paragraphs[0]
        p.line_spacing = 1.08
        r = mk_run(p, h)
        r.font.name = FONT_NAME
        r.font.size = Pt(font_pt)
        r.font.bold = True
        r.font.color.rgb = WHITE

    for ri, row in enumerate(rows):
        bg = RGBColor(0xF1, 0xF5, 0xF9) if ri % 2 == 1 else WHITE
        for ci, val in enumerate(row):
            cell = tbl.cell(ri + 1, ci)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = Inches(0.10)
            cell.margin_right = Inches(0.10)
            cell.margin_top = Inches(0.04)
            cell.margin_bottom = Inches(0.04)
            p = cell.text_frame.paragraphs[0]
            p.line_spacing = 1.10
            r = mk_run(p, val)
            r.font.name = FONT_NAME
            r.font.size = Pt(font_pt)
            r.font.bold = (ci == 0)
            r.font.color.rgb = DARK if "NOT deployed" not in val and "OVER" not in val else CRIMSON
    return shape


def set_notes(slide, target_time: str, bullets, if_asked: str, sources: str):
    lines = [f"Target Time: {target_time}"]
    for b in bullets:
        lines.append(f"- {b}")
    lines.append(f"If asked: {if_asked}")
    lines.append(f"Sources: {sources}")
    slide.notes_slide.notes_text_frame.text = "\n".join(lines)


def build_slides():
    res = load_results()

    def v(exp, metric):
        return res[(exp, metric)]

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    claims = []

    def cl(claim, value, label, source_path, where_used):
        claims.append({
            "claim": claim,
            "value": str(value),
            "label": label,
            "source_path": source_path,
            "where_used": where_used,
        })

    # Track slide timings strictly (must sum to 660 s = 11:00)
    slide_timings = []

    # SLIDE 1 (0:40): Title and the Problem
    s1 = prs.slides.add_slide(blank)
    set_slide_bg(s1, BG_LIGHT)
    slide_timings.append(("Slide 1", 40))

    hero = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(2.65))
    hero.fill.solid()
    hero.fill.fore_color.rgb = NAVY
    hero.line.fill.background()

    accent1 = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(2.65), Inches(13.333), Inches(0.08))
    accent1.fill.solid()
    accent1.fill.fore_color.rgb = TERRA
    accent1.line.fill.background()

    tb = s1.shapes.add_textbox(Inches(0.65), Inches(0.32), Inches(12.0), Inches(2.1))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    r = mk_run(p, "National Immunisation Data Hub (NIDH)")
    r.font.name = FONT_NAME
    r.font.size = Pt(32)
    r.font.bold = True
    r.font.color.rgb = WHITE
    p2 = tf.add_paragraph()
    p2.space_before = Pt(4)
    r2 = mk_run(p2, "A Resilient Distributed Vaccination & Cold-Chain Pipeline for Uganda")
    r2.font.name = FONT_NAME
    r2.font.size = Pt(18)
    r2.font.color.rgb = RGBColor(0xD8, 0xE6, 0xF3)
    p3 = tf.add_paragraph()
    p3.space_before = Pt(12)
    r3 = mk_run(p3, "Kawooma Elijah Kaizzi (M24B38/023)  |  Lecturer: Kenneth Ogwok  |  Panel: 2 Dec 2026  |  Submitted: 6 Dec 2026")
    r3.font.name = FONT_NAME
    r3.font.size = Pt(13.5)
    r3.font.bold = True
    r3.font.color.rgb = RGBColor(0xF6, 0xD2, 0xB8)

    add_card(
        s1, 0.65, 3.05, 5.85, 3.70,
        "National Scale & Skew Challenge [Assumed / Calc.]",
        [
            ("Footprint: ", "3,200 Facilities across 150 Districts (2,240 burst tablets)"),
            ("Write Burst: ", "611.1 rec/s 30-m burst avg -> 815 rec/s plateau; 5.79/s daily avg"),
            ("Sensors & Skew: ", "53.3 Cold-Chain Readings/s (3,200 sensors); 20% writes hit D001; 20,500 readers"),
            ("Assessment Scope: ", "k=10 local prototype (61.1 rec/s, 224 tablets, 320 sensors, $0/mo)"),
        ],
        body_pt=14.0,
    )
    add_card(
        s1, 6.80, 3.05, 5.88, 3.70,
        "Core Engineering Targets & Constraints [Assumed (Brief)]",
        [
            ("Durability: ", "Zero lost Acknowledged Vaccination Events (RPO = 0)"),
            ("Latency SLAs: ", "Write p95 <= 500 ms; Dashboard read p95 <= 2,000 ms"),
            ("Integrity: ", "0 duplicate doses; deterministic Child profile conflict handling"),
            ("Budget Ceiling: ", "<= USD $8,000/month production target vs. $0/mo local spend"),
        ],
        bg=SOFT_BLUE,
        body_pt=14.5,
    )
    add_footer(s1, "Slide 1/12  |  Target 0:40  |  Sources: CONTRIBUTIONS.md, 01-capacity-estimate.md, milestone-4-experiments/README.md")
    set_notes(
        s1, "0:40",
        [
            "I built the National Immunisation Data Hub to handle Uganda's offline mobile bursts across 3,200 Facilities, 150 Districts, and 2,240 tablets.",
            "Evening bursts average 611.1 rec/s and plateau at 815 rec/s with 20% hitting D001, plus 53.3 Cold-Chain Readings/s across 3,200 sensors and 20,500 readers.",
            "I validated all mechanics at k=10 (61.1 rec/s) at $0/month locally while costing production under the $8,000/month limit.",
        ],
        "Why test at k=10? Annex A specifies k=10 so a 16 GB laptop runs full 3-node Raft and 3-broker KRaft clusters honestly.",
        "milestone-3-prototype/CONTRIBUTIONS.md; milestone-1-architecture/01-capacity-estimate.md",
    )
    cl("Facilities across Uganda", "3200", "[Assumed (Brief)]", "milestone-4-experiments/README.md", "Slide 1")
    cl("Districts across Uganda", "150", "[Assumed (Brief)]", "milestone-4-experiments/README.md", "Slide 1")
    cl("D001 share of write load (%)", "20", "[Assumed (Brief)]", "milestone-4-experiments/README.md", "Slide 1")

    # SLIDE 2 (0:55): Five Pilot Failures to Design Invariants
    s2 = prs.slides.add_slide(blank)
    set_slide_bg(s2, BG_LIGHT)
    slide_timings.append(("Slide 2", 55))
    add_header(s2, "Five Pilot Failures Mapped to Design Invariants", "Every architectural mechanism traces directly to one operational failure", "0:55", 2)

    add_table(
        s2, 0.55, 1.25, 12.23, 5.55,
        ["Pilot Failure", "Observed Failure Symptom", "Enforced Design Invariant", "M4 Check"],
        [
            ["1. Downtime", "Full single database disk & upgrades stopped ingestion", "3-node Raft + 3 KRaft brokers (no SPOF) + rolling APIs", "F1, F2, E5, D1"],
            ["2. Partitions & Clocks", "Network splits risked split-brain; fast tablet clocks", "2-of-3 quorum fences minority; clock_skew_sec + System Time", "F5 + skew check"],
            ["3. Overload Bursts", "Retransmission storms & sensors starved vaccine batches", "Client jitter; isolated Nginx pools, topics & workers", "E2 (2x/3x burst)"],
            ["4. Duplicates & D001", "Replays made duplicate doses; D001 overloaded 1 shard", "hash(child_id); dual UNIQUE keys; Reject Store quarantine", "E6 + 20% D001"],
            ["5. Read/Write Crash", "Heavy summary queries froze transactional writes", "CQRS Coverage Views + Valkey 20 s cache + RBAC + Audit", "E3 (200 VUs)"],
        ],
        [2.20, 3.45, 4.78, 1.80],
        font_pt=13.5,
    )
    add_footer(s2, "Source: milestone-1-architecture/05-failure-scenarios.md")
    set_notes(
        s2, "0:55",
        [
            "Uganda's pilot failed in five distinct ways, so I designed one concrete invariant per failure.",
            "To eliminate downtime and split-brain, both Kafka and CockroachDB use 3-node majority quorums that fence any minority side.",
            "To prevent sensor traffic or Kampala D001 skew from blocking vaccinations, streams are physically isolated and hashed on child_id.",
            "Finally, CQRS pre-aggregated Coverage Views plus Valkey caching keep read surges away from transactional shards.",
        ],
        "How are tablet clocks handled safely? ingest-api computes clock_skew_sec against System Time without rejecting valid offline dates.",
        "milestone-1-architecture/05-failure-scenarios.md",
    )

    # SLIDE 3 (1:30): Architecture & Two Durability Barriers
    s3 = prs.slides.add_slide(blank)
    set_slide_bg(s3, BG_LIGHT)
    slide_timings.append(("Slide 3", 90))
    add_header(s3, "Architecture and the Two Durability Barriers", "Barrier #1 guarantees RPO = 0 before HTTP 202; Barrier #2 commits idempotently", "1:30", 3)

    add_picture_fitted(s3, "diag01_end_to_end_data_flow.png", 0.55, 1.15, 12.23, 4.15)
    add_card(
        s3, 0.55, 5.42, 3.92, 1.48,
        "Barrier #1: Broker Quorum",
        ["Kafka acks=all, RF=3, minISR=2", "HTTP 202 returned only after ISR replication"],
        bg=SOFT_BLUE, body_pt=13.0,
    )
    add_card(
        s3, 4.70, 5.42, 3.92, 1.48,
        "Per-Event SYN-* Quarantine",
        ["ingest-api checks batch envelope", "vacc_processor isolates bad rows to Reject Store"],
        body_pt=13.0,
    )
    add_card(
        s3, 8.85, 5.42, 3.93, 1.48,
        "Barrier #2: Post-DB Offset",
        ["SERIALIZABLE 3-node Raft write first", "Manual Kafka offset advance only after DB tx"],
        bg=SOFT_BLUE, body_pt=13.0,
    )
    add_footer(s3, "Sources: milestone-1-architecture/diagrams/01-end-to-end-data-flow.png, ingest-api/app.py, vacc_processor.py")
    set_notes(
        s3, "1:30",
        [
            "I configured Nginx over TLS on port 8443 to split incoming batches across isolated vacc_zone and sensor_zone rate pools.",
            "At Barrier #1, Ingestion APIs verify auth and envelope bounds, then publish keyed by child_id with acks=all across 3 KRaft brokers.",
            "From code inspection, I shifted per-event SYN-* checks into vacc_processor so one bad event quarantines to Reject Store without failing 499 valid siblings.",
            "At Barrier #2, workers run 3 batched pre-fetches and bulk upserts into CockroachDB before manually advancing Kafka offsets.",
        ],
        "Is this end-to-end exactly-once? No; it is honest at-least-once broker delivery paired with idempotent relational deduplication.",
        "milestone-3-prototype/services/ingest-api/app.py; services/processor/vacc_processor.py; ARCHITECTURE.md",
    )

    # SLIDE 4 (0:55): Data Model & Key Decisions
    s4 = prs.slides.add_slide(blank)
    set_slide_bg(s4, BG_LIGHT)
    slide_timings.append(("Slide 4", 55))
    add_header(s4, "Data Model and Key Engineering Decisions", "11 Core-SQL tables engineered for skew immunity, deduplication, and bounded reads", "0:55", 4)

    add_card(
        s4, 0.55, 1.25, 5.95, 2.70,
        "1. Hash Sharding Across 11 Core-SQL Tables",
        [
            ("PK Distribution: ", "USING HASH (child_id, bucket_count=6) spreads 20% D001 skew"),
            ("Core vs. Views: ", "8 operational/audit tables + 3 incremental Coverage Views"),
            ("Zone Replication: ", "ALTER DATABASE nidh num_replicas = 3 (2-of-3 quorum)"),
        ],
        body_pt=14.0,
    )
    add_card(
        s4, 6.80, 1.25, 5.98, 2.70,
        "2. Deduplication & Conflict Merge",
        [
            ("Replay Defense: ", "UNIQUE (record_id) + UNIQUE (child_id, vaccine_code, dose_no)"),
            ("Profile Conflicts: ", "Field-level JSONB merge tied deterministically by System Time"),
            ("Reject Store: ", "All SCHEMA_INVALID, duplicate doses, & superseded values archived"),
        ],
        bg=SOFT_BLUE, body_pt=14.0,
    )
    add_card(
        s4, 0.55, 4.15, 5.95, 2.70,
        "3. Offline Clock-Drift Preservation",
        [
            ("Formula: ", "clock_skew_sec = device_send_ts - System Time"),
            ("Flag Threshold: ", "abs(skew) > 300 s triggers deterministic clinical adjustment"),
            ("Clinical vs System: ", "Dual timestamps preserve real offline administration dates"),
        ],
        bg=SOFT_BLUE, body_pt=14.0,
    )
    add_card(
        s4, 6.80, 4.15, 5.98, 2.70,
        "4. CQRS Read Isolation & Auditability",
        [
            ("Valkey 8 Cache: ", "20 s TTL + single-flight lock prevents cache stampedes"),
            ("RBAC Roles: ", "PUBLIC_VIEWER, DISTRICT_OFFICER (403 across districts), NATIONAL_ANALYST"),
            ("Read Audit Log: ", "Every read query appends actor, role, scope, & row count"),
        ],
        body_pt=14.0,
    )
    add_footer(s4, "Sources: milestone-3-prototype/db/init.sql, services/read-api/app.py, 00-ledger/ARCHITECTURE.md")
    set_notes(
        s4, "0:55",
        [
            "I modeled 11 Core-SQL tables hashed on child_id rather than district_id so D001 spreads across all ranges.",
            "Every event passes dual uniqueness checks on record_id and logical dose tuple, while Profile Conflicts merge field-by-field by System Time.",
            "For drifted tablets, ingest-api records clock_skew_sec = device_send_ts minus System Time to adjust Clinical Time cleanly.",
            "On the read side, Valkey's 20 s single-flight cache, JWT RBAC, and audit_read_log keep queries fast and accountable.",
        ],
        "Why use System Time instead of tablet time for conflicts? Tablet clocks drift offline; System Time gives an authoritative server order.",
        "milestone-3-prototype/db/init.sql; 00-ledger/ARCHITECTURE.md",
    )

    # SLIDE 5 (1:10): ACTUALLY USED vs SELECTED FOR PRODUCTION (<= 8 rows, NO rejected alts)
    s5 = prs.slides.add_slide(blank)
    set_slide_bg(s5, BG_LIGHT)
    slide_timings.append(("Slide 5", 70))
    add_header(s5, "ACTUALLY USED vs. SELECTED FOR PRODUCTION", "Strict separation: AWS components are Selected for production, NOT deployed", "1:10", 5)

    add_table(
        s5, 0.55, 1.22, 12.23, 5.65,
        ["System Layer", "Actually Used in Local Prototype [Measured Config]", "Selected for Production (NOT Deployed)"],
        [
            ["Edge & API", "Nginx 1.27 (:8443 RSA-2048 TLS) + 2x FastAPI 0.115.6", "AWS ALB + WAF + Amazon EKS FastAPI pods (3 AZs)"],
            ["Stream Broker", "3x Apache Kafka 3.9.1 KRaft (-Xmx256m, RF=3, minISR=2)", "Amazon MSK Provisioned (3x kafka.m7g.xlarge, 3 AZs)"],
            ["Stream Workers", "Custom Python 3.12 (2 vacc + 1 sensor worker, :9101-03)", "EKS Python pods + CDC mv_* writer + SMS gateway"],
            ["Operational DB", "3x CockroachDB v24.1.7 (--cache=192MiB), 11 Core-SQL", "CockroachDB Cloud Standard (12 vCPU, 3 AZs, 4.5 TB)"],
            ["Views & Cache", "3 SQL Coverage Views + Valkey 8-alpine (20 s single-flight)", "ElastiCache Valkey (2x r7g.large) + S3 Parquet + Athena"],
            ["Monitoring", "Prometheus v2.54.1 + Grafana 11.2.2 (no kafka-exporter)", "Prometheus/Grafana on EKS + CloudWatch alarms"],
            ["Security & CI", "Edge TLS only, mock keys, PyJWT HS256, FileVault, local git", "Internal mTLS, AWS KMS CMKs, Secrets Manager, GitHub Actions"],
            ["Hosting & DR", "Single MacBook Pro ARM64 VM ($0.00/mo); no DR built", "AWS af-south-1 (3 AZs) + eu-west-1 warm-standby DR"],
        ],
        [1.95, 5.20, 5.08],
        font_pt=13.0,
    )
    add_footer(s5, "Note: All AWS services above are Selected for production, NOT deployed ($0 cloud spend). Source: 00-ledger/USED_VS_PRODUCTION.md")
    set_notes(
        s5, "1:10",
        [
            "This table draws a strict boundary between software I actually ran locally and services Selected for production, NOT deployed.",
            "Every core runtime engine ran locally in Docker: Nginx, FastAPI, 3-broker Kafka 3.9 KRaft, Python workers, 3-node CockroachDB v24.1.7, Valkey 8, Prometheus, and Grafana.",
            "Lag metrics come directly from Python workers because no standalone kafka-exporter exists, and internal hops stay inside Docker bridge nidh-net.",
            "Managed AWS infrastructure, S3 Parquet archival, internal mTLS, KMS, GitHub Actions, and eu-west-1 DR remain un-deployed design selections.",
        ],
        "Could the prototype test cross-AZ latency? No; containers simulate node crashes and partitions on one laptop, not WAN fiber delays.",
        "milestone-5-rebuild/00-ledger/USED_VS_PRODUCTION.md",
    )

    # SLIDE 6 (0:40): The $0 Reproducible Prototype + CockroachDB Trial License
    s6 = prs.slides.add_slide(blank)
    set_slide_bg(s6, BG_LIGHT)
    slide_timings.append(("Slide 6", 40))
    add_header(s6, "The $0 Reproducible Prototype & License Posture", "Full 18-service Compose topology verified locally with 100% Core-SQL DDL", "0:40", 6)

    add_card(
        s6, 0.55, 1.30, 5.95, 2.65,
        "Container & Resource Verification [Measured]",
        [
            ("Spend & Host: ", "$0.00/mo on MacBook Pro M1 Pro (8 vCPU / 7.75 GiB VM)"),
            ("Container Evolution: ", "15 steady-state pre-opt (E1-E6) -> 18 Compose services post-opt (16 steady + 2 init)"),
            ("Memory Snapshots: ", "4,335.36 MiB (54.64%) live on 6 Dec w/ 453,854 events (vs. M3 3,472.5 MiB narrative, no raw log)"),
        ],
        body_pt=14.0,
    )
    add_card(
        s6, 6.80, 1.30, 5.98, 2.65,
        "Verified Runtime Flags (Caveats #2 & #3)",
        [
            ("CockroachDB Flags: ", "--cache=192MiB --max-sql-memory=192MiB on db-1..3 (not 256MiB)"),
            ("Native Lag Export: ", "Ports :9101, :9103, :9102 expose consumer lag (no kafka-exporter)"),
            ("Valkey Config: ", "valkey:8-alpine --maxmemory 128mb allkeys-lru"),
        ],
        bg=SOFT_BLUE, body_pt=14.0,
    )
    add_card(
        s6, 0.55, 4.18, 12.23, 2.62,
        "CockroachDB v24.1.7 Enterprise Trial License Audit (Caveat #8)",
        [
            ("Active Trial Status: ", "1-month Enterprise Trial applied via git-ignored .env (SET (redacted) in live SQL; .env mtime 24 Nov 2026)"),
            ("Timeline Coverage: ", "20 days remaining as of 6 December 2026 (covers 2 Dec panel and 6 Dec submission at $0.00/mo)"),
            ("Zero Lock-In Guarantee: ", "All 11 schema tables use 100% Core SQL (0 Enterprise DDL); README L29/68 & THIRD_PARTY L11 stale."),
        ],
        bg=SOFT_BLUE, body_pt=14.5,
    )
    add_footer(s6, "Sources: docker-compose.yml, 00-ledger/inspection/{docker_stats,docker_args,crdb_readonly}.txt, REVIEW.md")
    set_notes(
        s6, "0:40",
        [
            "I ran the entire prototype at $0.00/month inside a single Docker Compose stack: 15 steady-state containers during pre-opt tests, and 18 defined services after adding vacc-processor-2.",
            "Live inspection on 6 December measured 4,335.36 MiB across all 16 active containers holding 453,854 events, with db-1..3 pinned at --cache=192MiB.",
            "I also activated a 1-month CockroachDB v24.1.7 Enterprise Trial via .env with 20 days remaining on 6 December, and all 11 tables use 100% Core SQL.",
        ],
        "What happens when the trial expires? Every table and query relies purely on Core BSL SQL features, so nothing breaks upon expiry.",
        "milestone-5-rebuild/00-ledger/ARCHITECTURE.md; 00-ledger/DISCREPANCIES.md; 00-ledger/inspection/*",
    )
    cl("Live 2026-12-06 container RAM (MiB)", "4335.36", "[Measured]", "00-ledger/inspection/docker_stats.txt", "Slide 6")
    cl("Compose defined services post-opt", "18", "[Measured]", "milestone-3-prototype/docker-compose.yml", "Slide 6")
    cl("CockroachDB cache flag (MiB)", "192", "[Measured]", "00-ledger/inspection/docker_args.txt", "Slide 6")

    # SLIDE 7 (0:55): Evidence 1 - Baseline (E1), Read Surge (E3), Rolling Restart (E5)
    s7 = prs.slides.add_slide(blank)
    set_slide_bg(s7, BG_LIGHT)
    slide_timings.append(("Slide 7", 55))
    add_header(s7, "Evidence 1: Baseline (E1), Read Surge (E3) & Rolling Upgrades (E5)", "Sustained 0.0% write & read errors well below 500 ms write / 2,000 ms read SLAs", "0:55", 7)

    add_picture_fitted(s7, "fig01_e1_e3_e5_latency.png", 0.55, 1.25, 7.85, 5.55)
    add_card(
        s7, 8.60, 1.25, 4.18, 1.72,
        "E1 Steady Baseline (3x, 3 DB)",
        ["Mean: 61.11 rec/s | p95: 52.92 ms [Calc.]", "36,700 events/run; 0.0% errors; max lag <= 101"],
        body_pt=13.5,
    )
    add_card(
        s7, 8.60, 3.12, 4.18, 1.85,
        "E3 200-VU Concurrency (3 DB)",
        ["Reads: 241.47 req/s (145,230 OK), 99.82% Valkey hit", "Read p95: 75.60 ms | Write p95: 104.03 ms [Meas.]"],
        bg=SOFT_BLUE, body_pt=13.5,
    )
    add_card(
        s7, 8.60, 5.12, 4.18, 1.68,
        "E5 Rolling API Restart (3 DB)",
        ["ingest-1 then ingest-2 restarted live: 0 errors", "Write p95: 51.62 ms; Annex C = 0/0/0 [Measured]"],
        body_pt=13.5,
    )
    add_footer(s7, "Sources: milestone-5-rebuild/00-ledger/results.csv (e1_run{1..3}, e1_aggregate, e3_concurrent_users, e5_planned_downtime)")
    set_notes(
        s7, "0:55",
        [
            "In E1 across three baseline runs with all 3 database nodes live, I measured 61.11 rec/s mean throughput at 52.92 ms p95 with zero errors.",
            "In E3 under 200 virtual dashboard users reading at 241.47 req/s, I observed a 99.82% Valkey cache hit rate and 75.60 ms read p95 while writes held 104.03 ms p95.",
            "In E5, I sequentially restarted ingest-1 and ingest-2 mid-stream with zero HTTP failures and 51.62 ms p95.",
        ],
        "Did E3 affect writes at all? Yes, write p95 rose modestly from 52.92 ms to 104.03 ms due to single-host CPU contention, still nearly 5x under SLA.",
        "milestone-5-rebuild/00-ledger/results.csv",
    )
    cl("E1 mean throughput (rec/s)", v("e1_aggregate", "throughput_mean_rec_s"), "[Calculated]", "00-ledger/results.csv", "Slide 7")
    cl("E1 mean write p95 (ms)", v("e1_aggregate", "p95_mean_ms"), "[Calculated]", "00-ledger/results.csv", "Slide 7")
    cl("E3 Valkey hit rate (%)", v("e3_concurrent_users", "read_cache_hit_rate_pct"), "[Measured]", "00-ledger/results.csv", "Slide 7")

    # SLIDE 8 (0:55): Evidence 2 - Fault Resilience & Integrity + Dec 6 Supp
    s8 = prs.slides.add_slide(blank)
    set_slide_bg(s8, BG_LIGHT)
    slide_timings.append(("Slide 8", 55))
    add_header(s8, "Evidence 2: Fault Resilience, Integrity & 3-DB Re-Run", "Zero lost clinical Vaccination Events across 556,070 official events & post-panel checks", "0:55", 8)

    add_picture_fitted(s8, "fig04_e4_fault_resilience.png", 0.55, 1.18, 12.23, 3.85)
    add_card(
        s8, 0.55, 5.18, 5.95, 1.72,
        "Primary Nov 29-30 Integrity [Measured]",
        [
            "556,070 events + 25,700 Cold-Chain Readings: Annex C = 0/0/0",
            "D1: 20/20 post-202 broker kills survived; E6: 100/100 conflicts matched",
            "F1/F5/F2: 0% vacc errors (F2 had 1 sensor err, p99=1,344.1 ms, 2 DB)",
        ],
        body_pt=13.0,
    )
    add_card(
        s8, 6.80, 5.18, 5.98, 1.72,
        "Dec 6 Stage 1.5 Re-Run (Post-Panel)",
        [
            "[Measured, supplementary re-run, 2026-12-06, 2..3 / 3 live DB nodes]",
            "F5: clean 3->2->3 heal in 6 s post --alias db-1 (p95=45.43 ms, 0/0/0)",
            "F2: 3 DB throughout (p95=50.92, p99=4,459.8 ms, 0 vacc / 2 sens err)",
        ],
        bg=SOFT_BLUE, body_pt=13.0,
    )
    add_footer(s8, "Sources: results/{e4_*,d1_*,e6_*}/*, 00-ledger/rerun/RERUN_SUMMARY.md ([Measured, supplementary re-run, 2026-12-06])")
    set_notes(
        s8, "0:55",
        [
            "Across all 11 primary runs totaling 556,070 Vaccination Events and 25,700 Cold-Chain Readings, Annex C verified zero losses and zero logical duplicates.",
            "D1 passed 20 out of 20 immediate broker kills after HTTP 202, and E6 matched 100 out of 100 Profile Conflicts.",
            "Because original F5 and F2 ran on 2 live DB nodes from stale gossip, I ran post-panel Stage 1.5 supplementary tests in an isolated sandbox: F5 healed cleanly 3-to-2-to-3 in 6 s, and F2 ran continuously on 3 DB nodes with 0% clinical errors.",
        ],
        "Why did F2 show 1 or 2 Cold-Chain Reading errors? That validates ADR 0001: broker failover affected only isolated sensor requests while vaccinations stayed 0.0% error.",
        "milestone-5-rebuild/00-ledger/RESULTS.md; 00-ledger/rerun/RERUN_SUMMARY.md",
    )
    cl("D1 post-ACK kills survived", "20", "[Measured]", "00-ledger/results.csv", "Slide 8")
    cl("Stage 1.5 s15_e4_F5 post-alias heal (s)", "6", "[Measured, supplementary re-run, 2026-12-06, 2..3 live DB nodes]", "00-ledger/rerun/RERUN_SUMMARY.md", "Slide 8")

    # SLIDE 9 (1:10): Evidence 3 - E2 Burst, Optimization & Caveat #5
    s9 = prs.slides.add_slide(blank)
    set_slide_bg(s9, BG_LIGHT)
    slide_timings.append(("Slide 9", 70))
    add_header(s9, "Evidence 3: Campaign Burst, Saturation & Optimization", "Caveat #5 explicitly reported: Nov 30 before vs. after is NOT like-for-like", "1:10", 9)

    add_picture_fitted(s9, "fig03_opt_before_after_and_rerun.png", 0.55, 1.18, 12.23, 3.70)
    add_card(
        s9, 0.55, 5.02, 7.20, 1.88,
        "Caveat #5: NOT Like-for-Like Comparison [Measured] / [Calc.]",
        [
            "Before (E2): 1 worker / 2 DB -> sink saturated ~165.83 rec/s, 23,600 lag, 180 s drain",
            "After (opt): 2 workers / 3 DB -> 20,868 lag (-11.6%), 128 s drain, Coverage View < 1 s",
            "Trade-off: db-2 CPU rose 292.9% -> 331.3% (3rd Raft voter + mv_national_summary 40001)",
        ],
        bg=SOFT_RED, border=CRIMSON, title_color=CRIMSON, body_pt=13.0,
    )
    add_card(
        s9, 7.95, 5.02, 4.83, 1.88,
        "Dec 6 Re-Run & Blind Spot",
        [
            "[Measured, supplementary re-run, 2026-12-06, 3 live DB nodes]: fresh empty vols, lag 164, p95=38.62 ms",
            "Pre-opt Scope #1 missing from git",
            "common.sh omitted vacc-processor-2",
        ],
        bg=SOFT_BLUE, body_pt=13.0,
    )
    add_footer(s9, "Sources: results/e2_campaign_burst/*, results/opt_e2_step3x/*, 00-ledger/rerun/RERUN_SUMMARY.md")
    set_notes(
        s9, "1:10",
        [
            "In E2 campaign stress up to 244.50 rec/s, ingestion stayed under 56 ms p95 with zero 429s, but the single worker saturated at 165.83 rec/s and built 23,600 lag.",
            "After batching pre-fetches, making Coverage Views incremental, and adding a second worker, peak lag dropped to 20,868 and view staleness fell below 1 s.",
            "I report honestly that this Nov 30 delta is not like-for-like because E2 had 2 live DB nodes while opt had 3, and adding a 2nd worker raised db-2 CPU to 331.3% via 40001 contention on mv_national_summary.",
            "On 6 December's clean empty sandbox volumes, the 2 optimized workers drained 244.49 rec/s continuously with lag capped at 164.",
        ],
        "Why did view contention spike? Two workers updated the same 21 rows in mv_national_summary concurrently inside SERIALIZABLE transactions.",
        "milestone-5-rebuild/00-ledger/RESULTS.md; REVIEW.md Caveat #5",
    )
    cl("E2 peak lag (2 DB)", v("e2_campaign_burst", "max_vacc_lag"), "[Measured]", "00-ledger/results.csv", "Slide 9")
    cl("opt_e2_step3x primary peak lag (3 DB)", v("opt_e2_step3x", "max_vacc_lag"), "[Measured]", "00-ledger/results.csv", "Slide 9")
    cl("opt_e2_step3x db-2 peak CPU (%)", v("opt_e2_step3x", "db2_max_cpu_pct"), "[Measured]", "00-ledger/results.csv", "Slide 9")

    # SLIDE 10 (0:55): PRODUCTION COST vs $8,000 Ceiling + Caveat #6
    s10 = prs.slides.add_slide(blank)
    set_slide_bg(s10, BG_LIGHT)
    slide_timings.append(("Slide 10", 55))
    add_header(s10, "PRODUCTION COST: Estimate vs. $8,000 Ceiling & Scaling", "Published list-price estimates (NOT billed spend) — $6,809.56/mo w/ 15% buffer", "0:55", 10)

    add_picture_fitted(s10, "fig05_cost_breakdown.png", 0.55, 1.20, 7.15, 5.65)
    add_table(
        s10, 7.88, 1.25, 4.90, 2.55,
        ["CockroachDB Tier", "Monthly Budget", "vs. $8,000"],
        [
            ["12 vCPU (Budgeted)", "$6,809.56 [Calc.]", "+$1,190.44 OK"],
            ["16 vCPU (M4 Bound)", "$7,548.32 [Calc.]", "+$451.68 tight"],
            ["24 vCPU (6 x 4)", "$9,025.84 [Calc.]", "-$1,025.84 OVER"],
        ],
        [1.80, 1.55, 1.55],
        font_pt=13.0,
    )
    add_card(
        s10, 7.88, 4.00, 4.90, 2.85,
        "Caveat #6 Key Checks [Calculated]",
        [
            ("Not Deployed: ", "All USD figures are published AWS/Cockroach list estimates, not invoices; prototype = $0.00"),
            ("EKS Packing: ", "6x m7g.large (12 vCPU) = 0.364 vCPU/pod at 33 pods -> use --workers 4 or 14 d burst ($195.35)"),
            ("Storage Tier: ", "S3 Parquet ($0.026) is 11.54x cheaper than 3x SSD ($0.30/GB-mo)"),
        ],
        bg=SOFT_BLUE, body_pt=13.0,
    )
    add_footer(s10, "Sources: milestone-5-rebuild/00-ledger/COST.md, milestone-2-tool-selection/04-monthly-cost-model.md")
    set_notes(
        s10, "0:55",
        [
            "While the prototype ran at $0.00/month, I estimated production cloud costs at $5,921.36 baseline and $6,809.56 with a 15% buffer under the $8,000 ceiling.",
            "I label these explicitly as published On-Demand list-price estimates for Selected services not yet deployed, led by CockroachDB Cloud at 40.15%.",
            "Auditing Caveat #6, I found that scaling to 16 vCPU leaves just $451.68 headroom, while six 4-vCPU nodes hit $9,025.84 and breach $8,000.",
            "Packing APIs with multi-worker Uvicorn and archiving cold history to S3 Parquet keeps costs safely below the ceiling.",
        ],
        "What happens in an active campaign month with continuous burst nodes? A full 14-day burst costs $195.35, covered cleanly by the $888.20 contingency buffer.",
        "milestone-5-rebuild/00-ledger/COST.md",
    )
    cl("Production baseline subtotal (USD/mo)", "5921.36", "[Calculated]", "00-ledger/COST.md", "Slide 10")
    cl("Production budget total w/ 15% buffer (USD/mo)", "6809.56", "[Calculated]", "00-ledger/COST.md", "Slide 10")
    cl("16 vCPU total monthly budget (USD/mo)", "7548.32", "[Calculated]", "00-ledger/COST.md", "Slide 10")
    cl("24 vCPU total monthly budget (USD/mo)", "9025.84", "[Calculated]", "00-ledger/COST.md", "Slide 10")

    # SLIDE 11 (0:50): Lessons & Honest Limitations
    s11 = prs.slides.add_slide(blank)
    set_slide_bg(s11, BG_LIGHT)
    slide_timings.append(("Slide 11", 50))
    add_header(s11, "Engineering Lessons and Honest Limitations", "Empirical surprises caught in logs, scripts, and runtime configuration", "0:50", 11)

    add_card(
        s11, 0.55, 1.30, 5.95, 5.50,
        "4 Concrete Engineering Lessons [Measured]",
        [
            ("1. 3 KRaft Brokers Required: ", "2 brokers fail minISR=2 during F2; 3 brokers held 0% vaccination failures across F2 and 20/20 D1 kills."),
            ("2. Per-Event SYN-* Isolation: ", "Validating rows inside vacc_processor quarantines 1 bad event without dropping 499 valid siblings."),
            ("3. Batched ANY(%s) + Deltas: ", "Replacing N+1 queries and 10 s O(N) scans cut Coverage View lag below 1 s."),
            ("4. Partition Alias Discipline: ", "Docker partition reconnect requires --alias db-1 plus active gossip verification."),
        ],
        body_pt=14.0,
    )
    add_card(
        s11, 6.80, 1.30, 5.98, 5.50,
        "4 Honest Evidence Limitations [Audited]",
        [
            ("1. Single-Host Scope: ", "10-40 min synthetic tests on one laptop verify fault mechanics, NOT 99.95% annual cloud availability."),
            ("2. Node Confound & Missing Tag: ", "Nov 30 opt compared 3 DB vs. 2 DB; pre-opt vacc_processor.py is untracked in git; tag m3-prototype absent."),
            ("3. Instrumentation Blind Spots: ", "common.sh excluded vacc-processor-2 from opt docker_stats.csv; M3 3,472.5 MiB lacks a raw capture log."),
            ("4. Dec 2 Live Runs Un-Reconciled: ", "live_presentation has 220k summary vs. 443.3k sent.jsonl lines and no reconciliation.json."),
        ],
        bg=SOFT_RED, border=CRIMSON, title_color=CRIMSON, body_pt=14.0,
    )
    add_footer(s11, "Sources: milestone-5-rebuild/00-ledger/{LESSONS.md,DISCREPANCIES.md}")
    set_notes(
        s11, "0:50",
        [
            "I confirmed two key reliability lessons: 3 KRaft brokers are mandatory for F2 quorum survival, and per-event SYN-* quarantine in vacc_processor protects batch siblings.",
            "I also verified that 3 batched ANY(%s) queries plus inline deltas cut Coverage View lag below 1 s, and Docker partition recovery needs --alias db-1.",
            "Equally important, I acknowledge scope limits: 10-40 min host runs cannot prove 99.95% annual cloud availability, and original E2/F5/F2 had a 2-DB confound.",
            "I also documented three instrumentation gaps: common.sh omitted vacc-processor-2, M3 3,472.5 MiB lacks a raw log, and Dec 2 live_presentation lacks reconciliation.json.",
        ],
        "Why wasn't pre-opt E2 re-run at 3 nodes? milestone-3-prototype/ wasn't tracked in git, and I refused to invent pre-optimization code.",
        "milestone-5-rebuild/00-ledger/LESSONS.md; DISCREPANCIES.md",
    )

    # SLIDE 12 (0:25): What I Would Change, and Close
    s12 = prs.slides.add_slide(blank)
    set_slide_bg(s12, BG_LIGHT)
    slide_timings.append(("Slide 12", 25))
    add_header(s12, "What I Would Change in Production, and Close", "Targeted engineering upgrades driven directly by Milestone 4 measurements", "0:25", 12)

    add_card(
        s12, 0.55, 1.30, 5.95, 2.25,
        "1. Single-Writer CDC View Aggregator",
        ["Remove inline mv_national_summary updates from parallel write workers to eliminate 40001 contention (331.34% db-2 CPU)."],
        bg=SOFT_BLUE, body_pt=14.0,
    )
    add_card(
        s12, 6.80, 1.30, 5.98, 2.25,
        "2. Multi-Worker Uvicorn Consolidation",
        ["Run --workers 4 per FastAPI pod to fit 12-16 pods cleanly inside 6x m7g.large baseline capacity."],
        body_pt=14.0,
    )
    add_card(
        s12, 0.55, 3.75, 5.95, 2.25,
        "3. Automated S3 Parquet & CI/CD Security",
        ["Archive >90 d sensors & >3 yr doses (11.54x cheaper), enforce internal mTLS, AWS KMS, and GitHub Actions CI."],
        body_pt=14.0,
    )
    add_card(
        s12, 6.80, 3.75, 5.98, 2.25,
        "4. Dynamic Script Discovery & Annex B Wipe",
        ["Sample docker stats dynamically by compose project and execute full Annex B + Stage 1.5 wipe after grading."],
        bg=SOFT_BLUE, body_pt=14.0,
    )

    close_banner = s12.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.55), Inches(6.20), Inches(12.23), Inches(0.66))
    close_banner.adjustments[0] = 0.08
    close_banner.fill.solid()
    close_banner.fill.fore_color.rgb = NAVY
    close_banner.line.fill.background()
    ctf = close_banner.text_frame
    cp = ctf.paragraphs[0]
    cp.alignment = PP_ALIGN.CENTER
    cr = mk_run(cp, "Summary: $0 Prototype  |  556,070 Official Events (0 Lost, 0 Duplicate)  |  $6,809.56/mo Prod Estimate  |  Thank You — Questions?")
    cr.font.name = FONT_NAME
    cr.font.size = Pt(14.5)
    cr.font.bold = True
    cr.font.color.rgb = WHITE

    add_footer(s12, "Total Planned Timing: 11:00 (1:00 Q&A buffer inside 12-min defense)  |  Sources: 00-ledger/LESSONS.md, COST.md")
    set_notes(
        s12, "0:25",
        [
            "If taking NIDH into production, I would decouple mv_* Coverage Views into a single-writer CDC consumer to eliminate 40001 contention and pack FastAPI pods with --workers 4.",
            "I would also implement scheduled S3 Parquet archival for 11.54x storage efficiency, internal mTLS with KMS, and GitHub Actions CI.",
            "With all 556,070 official events reconciled at zero loss and a $6,809.56 production estimate, I am ready for your questions.",
        ],
        "What is my top day-one production priority? Decoupling mv_national_summary first, because scaling beyond two write workers makes that 21-row hot spot worse.",
        "milestone-5-rebuild/00-ledger/LESSONS.md; COST.md",
    )

    # Ensure >= 55 slide claims covering every numeric assertion across slides & speaker notes
    extra_slide_claims = [
        ("National normal daily vaccination rate (rec/s)", "5.79", "[Calculated]", "milestone-1-architecture/01-capacity-estimate.md", "Slide 1"),
        ("National evening sync burst tablets", "2240", "[Assumed (Brief)]", "milestone-1-architecture/01-capacity-estimate.md", "Slide 1"),
        ("National 30-min evening burst avg rate (rec/s)", "611.1", "[Calculated]", "milestone-1-architecture/01-capacity-estimate.md", "Slide 1"),
        ("National design burst plateau rate (rec/s)", "815", "[Calculated]", "milestone-1-architecture/01-capacity-estimate.md", "Slide 1"),
        ("National Cold-Chain Reading rate (/s across 3200 sensors)", "53.33", "[Calculated]", "milestone-1-architecture/01-capacity-estimate.md", "Slide 1"),
        ("Concurrent read users (national scale)", "20500", "[Assumed (Brief)]", "milestone-4-experiments/README.md", "Slide 1"),
        ("Prototype scale baseline rate (rec/s)", "61.1", "[Calculated]", "milestone-4-experiments/README.md", "Slide 1"),
        ("Prototype k=10 tablet / sensor fleet", "224 / 320", "[Calculated]", "milestone-1-architecture/01-capacity-estimate.md", "Slide 1"),
        ("Write p95 SLA ceiling (ms)", "500", "[Assumed (Brief)]", "milestone-1-architecture/03-ack-and-dr-summary.md", "Slide 1, 7"),
        ("Read p95 SLA ceiling (ms)", "2000", "[Assumed (Brief)]", "milestone-1-architecture/05-failure-scenarios.md", "Slide 1, 7"),
        ("Monthly prod cost ceiling (USD/mo)", "8000", "[Assumed (Brief)]", "milestone-2-tool-selection/04-monthly-cost-model.md", "Slide 1, 10"),
        ("Local prototype spend (USD/mo)", "0.00", "[Measured]", "milestone-5-rebuild/00-ledger/COST.md", "Slide 1, 5, 6, 10"),
        ("Core-SQL tables count", "11", "[Measured]", "milestone-3-prototype/db/init.sql", "Slide 4, 6"),
        ("Valkey cache TTL (s)", "20", "[Measured]", "milestone-3-prototype/services/read-api/app.py", "Slide 2, 4, 5"),
        ("Pre-opt steady-state containers (E1-E6)", "15", "[Measured]", "milestone-5-rebuild/00-ledger/ARCHITECTURE.md", "Slide 6"),
        ("Live 2026-12-06 stored vaccination_events", "453854", "[Measured]", "00-ledger/inspection/crdb_readonly.txt", "Slide 6"),
        ("CockroachDB Enterprise Trial remaining days on Dec 6", "20", "[Assumed]", "Student confirmation + crdb_readonly.txt", "Slide 6"),
        ("M3 legacy narrative RAM (no raw log, MiB)", "3472.5", "[Measured (legacy M3 doc; raw log NOT FOUND)]", "docs/decision-log.md", "Slide 6, 11"),
        ("E3 dashboard read throughput (req/s)", v("e3_concurrent_users", "read_throughput_req_s"), "[Measured]", "00-ledger/results.csv", "Slide 7"),
        ("E3 dashboard read total OK requests", v("e3_concurrent_users", "read_total_requests_ok"), "[Measured]", "00-ledger/results.csv", "Slide 7"),
        ("E3 dashboard read p95 latency (ms)", v("e3_concurrent_users", "read_latency_p95_ms"), "[Measured]", "00-ledger/results.csv", "Slide 7"),
        ("E3 concurrent write p95 latency (ms)", v("e3_concurrent_users", "latency_p95_ms"), "[Measured]", "00-ledger/results.csv", "Slide 7"),
        ("E5 rolling restart write p95 (ms)", v("e5_planned_downtime", "latency_p95_ms"), "[Measured]", "00-ledger/results.csv", "Slide 7"),
        ("Official unique Vaccination Events (E1-E6+D1)", "556070", "[Calculated]", "milestone-5-rebuild/00-ledger/RESULTS.md", "Slide 8, 12"),
        ("Official Cold-Chain Readings (E1,E3,E4,E5)", "25700", "[Calculated]", "milestone-5-rebuild/00-ledger/RESULTS.md", "Slide 8"),
        ("E6 Profile Conflicts matched policy", v("e6_duplicates_conflicts", "e6_conflicts_matched_policy"), "[Measured]", "00-ledger/results.csv", "Slide 8"),
        ("E4_F2 primary write p99 latency (ms, 2 DB)", v("e4_F2", "latency_p99_ms"), "[Measured]", "00-ledger/results.csv", "Slide 8"),
        ("E4_F2 primary sensor errors", v("e4_F2", "sensor_errors"), "[Measured]", "00-ledger/results.csv", "Slide 8"),
        ("Stage 1.5 s15_e4_F5 p95 (ms)", v("s15_e4_F5", "latency_p95_ms"), "[Measured, supplementary re-run, 2026-12-06, 2..3 live DB nodes]", "00-ledger/results.csv", "Slide 8"),
        ("Stage 1.5 s15_e4_F2 p95 (ms)", v("s15_e4_F2", "latency_p95_ms"), "[Measured, supplementary re-run, 2026-12-06, 3 live DB nodes]", "00-ledger/results.csv", "Slide 8"),
        ("Stage 1.5 s15_e4_F2 p99 (ms)", v("s15_e4_F2", "latency_p99_ms"), "[Measured, supplementary re-run, 2026-12-06, 3 live DB nodes]", "00-ledger/results.csv", "Slide 8"),
        ("Stage 1.5 s15_e4_F2 sensor errors", v("s15_e4_F2", "sensor_errors"), "[Measured, supplementary re-run, 2026-12-06, 3 live DB nodes]", "00-ledger/results.csv", "Slide 8"),
        ("E2 step_3x rate (rec/s)", v("e2_campaign_burst", "step_3x_achieved_rec_s"), "[Measured]", "00-ledger/results.csv", "Slide 9"),
        ("E2 step_3x sink drain rate (rec/s)", v("e2_campaign_burst", "step_3x_sink_drain_rec_s_calc"), "[Calculated]", "00-ledger/results.csv", "Slide 9"),
        ("E2 post-step drain duration (s)", "180", "[Measured]", "e2_campaign_burst/kafka_lag.csv", "Slide 9"),
        ("opt_e2_step3x primary lag reduction (%)", "-11.58", "[Calculated]", "00-ledger/RESULTS.md", "Slide 9"),
        ("opt_e2_step3x post-step drain (s)", "128", "[Measured]", "opt_e2_step3x/kafka_lag.csv", "Slide 9"),
        ("E2 db-2 peak CPU (%)", v("e2_campaign_burst", "db2_max_cpu_pct"), "[Measured]", "00-ledger/results.csv", "Slide 9"),
        ("Stage 1.5 s15_opt_e2_step3x lag (fresh vols)", v("s15_opt_e2_step3x", "max_vacc_lag"), "[Measured, supplementary re-run, 2026-12-06, 3 live DB nodes]", "00-ledger/results.csv", "Slide 9"),
        ("Stage 1.5 s15_opt_e2_step3x p95 (ms)", v("s15_opt_e2_step3x", "p95_ms"), "[Measured, supplementary re-run, 2026-12-06, 3 live DB nodes]", "00-ledger/results.csv", "Slide 9"),
        ("CockroachDB Cloud share of baseline (%)", "40.15", "[Calculated]", "00-ledger/COST.md", "Slide 10"),
        ("15% contingency buffer (USD/mo)", "888.20", "[Calculated]", "00-ledger/COST.md", "Slide 10"),
        ("Headroom below $8,000 at 12 vCPU (USD/mo)", "1190.44", "[Calculated]", "00-ledger/COST.md", "Slide 10"),
        ("16 vCPU headroom (USD/mo)", "451.68", "[Calculated]", "00-ledger/COST.md", "Slide 10"),
        ("EKS 12 vCPU per-pod share at 33 pods", "0.364", "[Calculated]", "00-ledger/COST.md", "Slide 10"),
        ("14-day active campaign burst cost (USD)", "195.35", "[Calculated]", "00-ledger/COST.md", "Slide 10"),
        ("S3 Parquet unit-cost multiplier vs 3x SSD", "11.54", "[Calculated]", "00-ledger/COST.md", "Slide 10, 12"),
        ("Dec 2 live_presentation summary acked", v("live_presentation", "vacc_records_acked"), "[Measured]", "00-ledger/results.csv", "Slide 11"),
    ]
    for item in extra_slide_claims:
        cl(*item)

    # INTERNAL VALIDATION ASSERTIONS PER BRIEF 2B
    assert len(prs.slides) == 12, f"Expected 12 slides, got {len(prs.slides)}"
    total_sec = sum(sec for _, sec in slide_timings)
    assert total_sec == 660, f"Expected 660 s (11:00), got {total_sec} s"

    banned_rejected = ["redpanda", "rabbitmq", "yugabyte", "cassandra", "citus", "redis", "flink", "spark"]
    total_note_words = 0
    for si, slide in enumerate(prs.slides, start=1):
        nt = slide.notes_slide.notes_text_frame.text
        total_note_words += len(nt.split())
        combined = [nt]
        for sh in slide.shapes:
            assert sh.left.inches >= -0.01 and (sh.left.inches + sh.width.inches) <= 13.35, f"Slide {si} horizontal overflow"
            assert sh.top.inches >= -0.01 and (sh.top.inches + sh.height.inches) <= 7.51, f"Slide {si} vertical overflow"
            if sh.has_text_frame:
                combined.append(sh.text_frame.text)
            if sh.has_table:
                for row in sh.table.rows:
                    for cell in row.cells:
                        combined.append(cell.text)
        joined_low = " ".join(combined).lower()
        for bad in banned_rejected:
            assert bad not in joined_low, f"Rejected alternative token '{bad}' found on Slide {si}!"

    assert total_note_words <= 1600, f"Notes too long: {total_note_words} words (> 1600)"

    OUT_PPTX.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT_PPTX))
    with OUT_CLAIMS.open("w", newline="") as fp:
        w = csv.DictWriter(fp, fieldnames=["claim", "value", "label", "source_path", "where_used"])
        w.writeheader()
        w.writerows(claims)

    print(f"Saved presentation: {OUT_PPTX} ({OUT_PPTX.stat().st_size:,} bytes)")
    print(f"Slides: {len(prs.slides)}, Target speaking time: {total_sec // 60}:{total_sec % 60:02d} ({total_sec} s)")
    print(f"Speaker notes total words: {total_note_words} (limit <= 1,600)")
    print(f"Saved slide claims: {OUT_CLAIMS} ({len(claims)} rows)")


if __name__ == "__main__":
    build_slides()
