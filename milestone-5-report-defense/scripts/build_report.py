#!/usr/bin/env python3
"""Build Milestone 5 NIDH Project Report (.docx) inside the official department template
and generate evidence/report_claims.csv.
"""
import csv
import math
import re
from pathlib import Path

import docx
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls
from docx.shared import Inches, Pt, RGBColor
from PIL import Image

M5_DIR = Path(__file__).resolve().parents[1]
TEMPLATE_DOCX = M5_DIR / "PROJECT-BASED-EXAM-REPORT-Template-vAdvent2026-Computing&Technology (1).docx"
OUT_DOCX = M5_DIR / "NIDH_Project_Report.docx"
OUT_CLAIMS = M5_DIR / "evidence" / "report_claims.csv"
RESULTS_CSV = M5_DIR / "evidence" / "results.csv"
FIG_DIR = M5_DIR / "figures"

FONT_NAME = "Trebuchet MS"
NAVY_HEX = "1E3A5F"
TEAL_HEX = "2B6E6C"
LIGHT_BG_HEX = "F4F6F8"
BORDER_HEX = "CBD5E1"
WARN_BG_HEX = "FDF3F2"

NAVY_RGB = RGBColor(0x1E, 0x3A, 0x5F)
TEAL_RGB = RGBColor(0x2B, 0x6E, 0x6C)
CRIMSON_RGB = RGBColor(0xA6, 0x3A, 0x3A)
DARK_RGB = RGBColor(0x1A, 0x20, 0x2C)
MUTED_RGB = RGBColor(0x5B, 0x67, 0x70)

IEEE_REFS = {
    1: 'Cockroach Labs, "Architecture Overview: Replication Layer & Consensus," CockroachDB Documentation, 2026. [Online]. Available: https://www.cockroachlabs.com/docs/stable/architecture/replication-layer.html',
    2: 'Yugabyte, "YugabyteDB Architecture and Licensing (Apache 2.0 Core)," YugabyteDB Documentation, 2026. [Online]. Available: https://docs.yugabyte.com/preview/architecture/',
    3: 'The Apache Software Foundation, "Apache Cassandra Architecture: Tunable Consistency and Lightweight Transactions," Apache Cassandra Documentation, 2026. [Online]. Available: https://cassandra.apache.org/doc/latest/cassandra/architecture/dynamo.html',
    4: 'Citus Data / Microsoft, "Citus Documentation: Distributed PostgreSQL Architecture and Limitations," 2026. [Online]. Available: https://docs.citusdata.com/en/stable/',
    5: 'Cockroach Labs, "CockroachDB Cloud Pricing (Basic, Standard, and Advanced Plans on AWS)," Cockroach Labs, 2026. [Online]. Available: https://www.cockroachlabs.com/pricing/',
    6: 'Cockroach Labs, "CockroachDB Software License (CSL) and Self-Hosted Enterprise Licensing," Cockroach Labs, 2025-2026. [Online]. Available: https://www.cockroachlabs.com/cockroachdb-software-license/',
    7: 'Cockroach Labs, "Enterprise Licensing, Telemetry, and Grace Period in CockroachDB v24.3+," CockroachDB Documentation, 2025-2026. [Online]. Available: https://www.cockroachlabs.com/docs/stable/enterprise-licensing.html',
    8: 'The Apache Software Foundation, "Apache Kafka 3.9 Documentation: KRaft Mode, Replication, and Docker Images," 2025-2026. [Online]. Available: https://kafka.apache.org/documentation/',
    9: 'Redpanda Data, "Redpanda Licensing (Business Source License 1.1) and Architecture," Redpanda Documentation, 2026. [Online]. Available: https://docs.redpanda.com/current/home/',
    10: 'Broadcom / RabbitMQ Team, "Quorum Queues Documentation," RabbitMQ, 2026. [Online]. Available: https://www.rabbitmq.com/docs/quorum-queues',
    11: 'Amazon Web Services, "Amazon Managed Streaming for Apache Kafka (MSK) Pricing - Africa (Cape Town) af-south-1," AWS, 2026. [Online]. Available: https://aws.amazon.com/msk/pricing/',
    12: 'Amazon Web Services, "Amazon ElastiCache for Valkey Pricing," AWS, 2026. [Online]. Available: https://aws.amazon.com/elasticache/pricing/',
    13: 'Amazon Web Services, "Amazon Athena Pricing and Parquet Performance Tuning," AWS, 2026. [Online]. Available: https://aws.amazon.com/athena/pricing/',
    14: 'Linux Foundation / Valkey Project & Redis Ltd., "Valkey BSD 3-Clause License" and "Redis 8 Tri-License (RSALv2, SSPLv1, AGPLv3)," 2025-2026. [Online]. Available: https://valkey.io/ and https://redis.io/legal/licenses/',
    15: 'Republic of Uganda, The Data Protection and Privacy Act, 2019 (Act No. 9 of 2019) and The Data Protection and Privacy Regulations, 2021 (S.I. No. 21 of 2021), ULII / PDPO (NITA-U). [Online]. Available: https://ulii.org/akn/ug/act/2019/9/eng@2019-05-03',
    16: 'Amazon Web Services, "Amazon EBS (gp3) and Amazon S3 Standard Pricing - Africa (Cape Town) af-south-1," AWS, 2026. [Online]. Available: https://aws.amazon.com/ebs/pricing/ and https://aws.amazon.com/s3/pricing/',
    17: 'Amazon Web Services, "Amazon EKS Pricing and EC2 Inter-AZ Data Transfer Pricing," AWS, 2026. [Online]. Available: https://aws.amazon.com/eks/pricing/ and https://aws.amazon.com/ec2/pricing/on-demand/',
    18: 'Amazon Web Services, "Amazon EC2 On-Demand Pricing (m7g, c7g), VPC NAT Gateway, and AWS KMS Pricing - af-south-1," AWS, 2026. [Online]. Available: https://calculator.aws/ and https://aws.amazon.com/kms/pricing/',
    19: 'Republic of Uganda, The Data Protection and Privacy Act, 2019, Sections 8 (Children Data) and 9 (Special Personal Data - Health), ULII, 2019. [Online]. Available: https://ulii.org/akn/ug/act/2019/9/eng@2019-05-03',
    20: 'Republic of Uganda, The Data Protection and Privacy Act, 2019, Sections 18 (Retention), 19 (Cross-Border Transfer), 20-22 (Security & Processors), and 23 (Breach Notification), ULII, 2019. [Online]. Available: https://ulii.org/akn/ug/act/2019/9/eng@2019-05-03',
    21: 'World Health Organization (WHO), Immunization in Practice: A Practical Guide for Health Staff - Module 2: The Vaccine Cold Chain (+2 C to +8 C Storage Guidelines), Geneva: WHO, 2015. [Online]. Available: https://www.who.int/publications/i/item/immunization-in-practice-a-practical-guide-for-health-staff',
}


class PageBudgetEstimator:
    """Estimate vertical A4 layout height across main body Sections 1.0-5.0."""

    def __init__(self):
        self.height_in = 0.0

    def add_heading(self, level: int, text: str):
        chars_per_line = 52 if level == 1 else 62
        lines = max(1, math.ceil(len(text) / chars_per_line))
        pt = 14 if level == 1 else (12 if level == 2 else 11.5)
        self.height_in += (lines * pt * 1.35 + (14 if level == 1 else 9)) / 72.0

    def add_para(self, text: str, pt: float = 12.0, line_spacing: float = 1.5, space_after: float = 4.0):
        cpl = int(91 * (12.0 / pt))
        lines = max(1, math.ceil(len(text) / max(30, cpl)))
        self.height_in += (lines * pt * line_spacing + space_after) / 72.0

    def add_table(self, col_widths_in, rows, pt: float = 8.0):
        total_h = 0.0
        for row in rows:
            max_lines = 1
            for w_in, cell in zip(col_widths_in, row):
                cpl = max(10, int((w_in - 0.12) * 72 / (pt * 0.52)))
                cell_lines = 0
                for sub in str(cell).split("\n"):
                    cell_lines += max(1, math.ceil(len(sub) / cpl))
                max_lines = max(max_lines, cell_lines)
            total_h += (max_lines * pt * 1.25 + 7.5) / 72.0
        self.height_in += total_h + 0.08

    def add_figure(self, img_path: Path, width_in: float, caption: str):
        with Image.open(img_path) as im:
            w, h = im.size
        img_h = width_in * (h / w)
        cap_lines = max(1, math.ceil(len(caption) / 110))
        cap_h = (cap_lines * 9.0 * 1.25 + 6.0) / 72.0
        self.height_in += img_h + cap_h + 0.14

    def est_pages(self) -> float:
        return self.height_in / 10.45


def load_results():
    out = {}
    with RESULTS_CSV.open() as fp:
        for row in csv.DictReader(fp):
            out[(row["experiment"], row["metric"])] = row["value"]
    return out


def set_cell_shading(cell, fill_hex: str):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tc_pr.append(shd)


def set_table_borders(table, color_hex: str = BORDER_HEX):
    tbl_pr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="4" w:space="0" w:color="{color_hex}"/>'
        f'<w:bottom w:val="single" w:sz="6" w:space="0" w:color="{NAVY_HEX}"/>'
        f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{color_hex}"/>'
        f'<w:left w:val="none"/><w:right w:val="none"/><w:insideV w:val="none"/>'
        f'</w:tblBorders>'
    )
    tbl_pr.append(borders)


def set_cell_margins(cell, top=48, bottom=48, left=75, right=75):
    tc_pr = cell._tc.get_or_add_tcPr()
    mar = parse_xml(
        f'<w:tcMar {nsdecls("w")}>'
        f'<w:top w:w="{top}" w:type="dxa"/>'
        f'<w:bottom w:w="{bottom}" w:type="dxa"/>'
        f'<w:left w:w="{left}" w:type="dxa"/>'
        f'<w:right w:w="{right}" w:type="dxa"/>'
        f'</w:tcMar>'
    )
    tc_pr.append(mar)


def repeat_header_row(row):
    tr_pr = row._tr.get_or_add_trPr()
    tr_pr.append(OxmlElement("w:tblHeader"))
    tr_pr.append(OxmlElement("w:cantSplit"))


def forbid_row_split(row):
    tr_pr = row._tr.get_or_add_trPr()
    tr_pr.append(OxmlElement("w:cantSplit"))


class ReportBuilder:
    def __init__(self, doc: docx.Document):
        self.doc = doc
        self.main_body_active = True
        self.estimator = PageBudgetEstimator()
        self.claims = []
        self.cited_nums = set()

        normal = self.doc.styles["Normal"]
        normal.font.name = FONT_NAME
        normal.font.size = Pt(12.0)
        normal.font.color.rgb = DARK_RGB

    def track_citations(self, text: str):
        if not self.main_body_active:
            return
        for grp in re.findall(r"\[(\d+(?:,\s*\d+)*)\]", text):
            for num in grp.split(","):
                self.cited_nums.add(int(num.strip()))

    def add_claim(self, claim: str, value: str, label: str, source_path: str, where_used: str):
        self.claims.append({
            "claim": claim,
            "value": str(value),
            "label": label,
            "source_path": source_path,
            "where_used": where_used,
        })

    def h1(self, text: str, page_break_before: bool = False):
        p = self.doc.add_paragraph()
        pf = p.paragraph_format
        pf.page_break_before = page_break_before
        pf.space_before = Pt(9 if not page_break_before else 0)
        pf.space_after = Pt(4)
        pf.keep_with_next = True
        pf.line_spacing = 1.15
        pPr = p._p.get_or_add_pPr()
        pPr.append(parse_xml(f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="8" w:space="3" w:color="{NAVY_HEX}"/></w:pBdr>'))
        r = p.add_run(text)
        r.font.name = FONT_NAME
        r.font.size = Pt(14)
        r.font.bold = True
        r.font.color.rgb = NAVY_RGB
        if self.main_body_active:
            self.estimator.add_heading(1, text)
        return p

    def h2(self, text: str):
        p = self.doc.add_paragraph()
        pf = p.paragraph_format
        pf.space_before = Pt(6)
        pf.space_after = Pt(2)
        pf.keep_with_next = True
        pf.line_spacing = 1.15
        r = p.add_run(text)
        r.font.name = FONT_NAME
        r.font.size = Pt(12)
        r.font.bold = True
        r.font.color.rgb = TEAL_RGB
        if self.main_body_active:
            self.estimator.add_heading(2, text)
        return p

    def body(self, text: str, bold_prefix: str = "", space_after: float = 4.0, pt: float = 12.0, italic: bool = False, color: RGBColor = DARK_RGB):
        self.track_citations(bold_prefix + text)
        p = self.doc.add_paragraph()
        pf = p.paragraph_format
        pf.space_before = Pt(0)
        pf.space_after = Pt(space_after)
        pf.line_spacing = 1.5
        pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        if bold_prefix:
            rb = p.add_run(bold_prefix)
            rb.font.name = FONT_NAME
            rb.font.size = Pt(pt)
            rb.font.bold = True
            rb.font.color.rgb = NAVY_RGB if color == DARK_RGB else color
        r = p.add_run(text)
        r.font.name = FONT_NAME
        r.font.size = Pt(pt)
        r.font.italic = italic
        r.font.color.rgb = color
        if self.main_body_active:
            self.estimator.add_para(bold_prefix + text, pt=pt, line_spacing=1.5, space_after=space_after)
        return p

    def bullet(self, lead_bold: str, text: str, pt: float = 12.0):
        self.track_citations(lead_bold + text)
        p = self.doc.add_paragraph()
        pf = p.paragraph_format
        pf.left_indent = Inches(0.22)
        pf.first_line_indent = Inches(-0.14)
        pf.space_before = Pt(0)
        pf.space_after = Pt(3)
        pf.line_spacing = 1.5
        pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        rb0 = p.add_run("\u2022  ")
        rb0.font.name = FONT_NAME
        rb0.font.size = Pt(pt)
        rb0.font.bold = True
        rb0.font.color.rgb = TEAL_RGB
        if lead_bold:
            rb = p.add_run(lead_bold)
            rb.font.name = FONT_NAME
            rb.font.size = Pt(pt)
            rb.font.bold = True
            rb.font.color.rgb = NAVY_RGB
        r = p.add_run(text)
        r.font.name = FONT_NAME
        r.font.size = Pt(pt)
        r.font.color.rgb = DARK_RGB
        if self.main_body_active:
            self.estimator.add_para("\u2022  " + lead_bold + text, pt=pt, line_spacing=1.5, space_after=3.0)
        return p

    def callout(self, title: str, text: str, border_hex: str = TEAL_HEX, bg_hex: str = LIGHT_BG_HEX):
        self.track_citations(title + text)
        p = self.doc.add_paragraph()
        pf = p.paragraph_format
        pf.left_indent = Inches(0.14)
        pf.right_indent = Inches(0.10)
        pf.space_before = Pt(3)
        pf.space_after = Pt(5)
        pf.line_spacing = 1.35
        pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        pPr = p._p.get_or_add_pPr()
        pPr.append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{bg_hex}"/>'))
        pPr.append(parse_xml(f'<w:pBdr {nsdecls("w")}><w:left w:val="single" w:sz="18" w:space="8" w:color="{border_hex}"/></w:pBdr>'))
        r1 = p.add_run(title + " ")
        r1.font.name = FONT_NAME
        r1.font.size = Pt(10.5)
        r1.font.bold = True
        r1.font.color.rgb = CRIMSON_RGB if border_hex == "A63A3A" else NAVY_RGB
        r2 = p.add_run(text)
        r2.font.name = FONT_NAME
        r2.font.size = Pt(10.5)
        r2.font.color.rgb = DARK_RGB
        if self.main_body_active:
            self.estimator.add_para(title + " " + text, pt=10.5, line_spacing=1.35, space_after=8.0)
        return p

    def quote_box(self, text: str):
        p = self.doc.add_paragraph()
        pf = p.paragraph_format
        pf.left_indent = Inches(0.18)
        pf.space_before = Pt(2)
        pf.space_after = Pt(4)
        pf.line_spacing = 1.15
        pPr = p._p.get_or_add_pPr()
        pPr.append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{LIGHT_BG_HEX}"/>'))
        r = p.add_run(text)
        r.font.name = "Courier New"
        r.font.size = Pt(8.2)
        r.font.color.rgb = DARK_RGB
        return p

    def add_table(self, headers, rows, col_widths_in, font_pt: float = 8.2):
        for r in [headers] + list(rows):
            for c in r:
                self.track_citations(str(c))
        tbl = self.doc.add_table(rows=len(rows) + 1, cols=len(headers))
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False
        set_table_borders(tbl)

        hdr_row = tbl.rows[0]
        repeat_header_row(hdr_row)
        for ci, (h_text, w_in) in enumerate(zip(headers, col_widths_in)):
            cell = hdr_row.cells[ci]
            cell.width = Inches(w_in)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_shading(cell, NAVY_HEX)
            set_cell_margins(cell, top=48, bottom=48, left=70, right=70)
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.1
            r = p.add_run(str(h_text))
            r.font.name = FONT_NAME
            r.font.size = Pt(font_pt)
            r.font.bold = True
            r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

        for ri, row_data in enumerate(rows):
            row = tbl.rows[ri + 1]
            forbid_row_split(row)
            bg = LIGHT_BG_HEX if ri % 2 == 1 else "FFFFFF"
            for ci, (val, w_in) in enumerate(zip(row_data, col_widths_in)):
                cell = row.cells[ci]
                cell.width = Inches(w_in)
                cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
                set_cell_shading(cell, bg)
                set_cell_margins(cell, top=40, bottom=40, left=70, right=70)
                p = cell.paragraphs[0]
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.line_spacing = 1.15
                r = p.add_run(str(val))
                r.font.name = FONT_NAME
                r.font.size = Pt(font_pt)
                r.font.bold = (ci == 0)
                r.font.color.rgb = DARK_RGB

        sp = self.doc.add_paragraph()
        sp.paragraph_format.space_before = Pt(0)
        sp.paragraph_format.space_after = Pt(3)
        sp.paragraph_format.line_spacing = 1.0
        if self.main_body_active:
            self.estimator.add_table(col_widths_in, [headers] + list(rows), pt=font_pt)
        return tbl

    def add_figure(self, filename: str, width_in: float, caption: str):
        img_path = FIG_DIR / filename
        p_img = self.doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.space_before = Pt(3)
        p_img.paragraph_format.space_after = Pt(2)
        p_img.paragraph_format.keep_with_next = True
        p_img.add_run().add_picture(str(img_path), width=Inches(width_in))

        p_cap = self.doc.add_paragraph()
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.space_before = Pt(0)
        p_cap.paragraph_format.space_after = Pt(5)
        p_cap.paragraph_format.line_spacing = 1.2
        r = p_cap.add_run(caption)
        r.font.name = FONT_NAME
        r.font.size = Pt(9.0)
        r.font.italic = True
        r.font.color.rgb = MUTED_RGB
        if self.main_body_active:
            self.estimator.add_figure(img_path, width_in, caption)


def populate_cover(doc: docx.Document):
    # Preserve P00-P06 verbatim (including P06: COURSE: Cloud and Distributed Systems per Caveat #7)
    p8 = doc.paragraphs[8]
    p8.runs[0].text = "COURSE LECTURER: Kenneth Ogwok"

    p11 = doc.paragraphs[11]
    p11.runs[0].text = "PROJECT TITLE: "
    for r in p11.runs[1:]:
        r.text = ""
    r_title = p11.runs[1]
    r_title.text = (
        "National Immunisation Data Hub (NIDH): A Resilient Distributed "
        "Vaccination and Cold-Chain Data Pipeline"
    )
    r_title.font.name = FONT_NAME
    r_title.font.size = Pt(16)
    r_title.font.bold = True
    r_title.font.italic = False
    r_title.font.color.rgb = NAVY_RGB

    tbl = doc.tables[0]
    vals = ["1.", "M24B38/023", "Kawooma Elijah Kaizzi", ""]
    for idx, val in enumerate(vals):
        cell = tbl.rows[1].cells[idx]
        p = cell.paragraphs[0]
        if p.runs:
            p.runs[0].text = val
            for extra in p.runs[1:]:
                extra.text = ""
            r = p.runs[0]
        else:
            r = p.add_run(val)
        r.font.name = FONT_NAME
        r.font.size = Pt(12)
        r.font.color.rgb = DARK_RGB

    p17 = doc.paragraphs[17]
    p17.runs[0].text = "Date Submitted: Sunday, 6 December 2026"

    body = doc._element.body
    children = list(body)
    for el in children[19:-1]:
        body.remove(el)


def build_report():
    res = load_results()
    doc = docx.Document(str(TEMPLATE_DOCX))
    populate_cover(doc)
    rb = ReportBuilder(doc)

    def v(exp, metric):
        return res[(exp, metric)]

    e1_mean_cpu = round(
        sum(float(v(f"e1_run{i}", "mean_total_cpu_pct")) for i in (1, 2, 3)) / 3.0, 1
    )
    e1_peak_ram_avg = round(
        sum(float(v(f"e1_run{i}", "peak_total_mem_mib")) for i in (1, 2, 3)) / 3.0, 1
    )

    # 1.0 ABSTRACT
    rb.h1("1.0 Abstract", page_break_before=True)
    rb.body(
        "The National Immunisation Data Hub (NIDH) resolves five operational failures from Uganda's immunisation pilot "
        "across 3,200 Facilities and 150 Districts [Assumed (Brief)]: single-database downtime, network partitions with "
        "drifting tablet clocks, cold-chain surges starving vaccinations, duplicate doses with concurrent Child profile "
        "collisions and 20% D001 skew, and analytical query interference. Two durability barriers decouple fast tablet "
        "Acknowledgment from downstream transactions: Nginx (:8443) routes through two FastAPI Ingestion APIs to a "
        "3-broker Apache Kafka 3.9.1 KRaft quorum (RF=3, min.insync.replicas=2, producer acks=all), returning HTTP 202 "
        "Acknowledged strictly after broker replication (Barrier #1); batched Python stream workers then enforce "
        "^SYN-\\d{10}$ validation, System Time conflict resolution, and Reject Store quarantine before advancing Kafka "
        "offsets at a 3-node SERIALIZABLE CockroachDB v24.1.7 quorum (Barrier #2)."
    )
    rb.body(
        f"Executed at USD $0.00/month [Measured] on a single ARM64 laptop (18 defined Compose services post-optimization, "
        f"15 steady-state pre-optimization), the 11 official Milestone 4 benchmarks reconciled 556,070 unique synthetic "
        f"Vaccination Events [Calculated] and 25,700 Cold-Chain Readings [Calculated] with zero lost Acknowledged rows, "
        f"zero phantom rows, and zero logical duplicates [Measured]. Parallel consumer optimization cut E2 3x peak backlog "
        f"from {int(float(v('e2_campaign_burst','max_vacc_lag'))):,} to "
        f"{int(float(v('opt_e2_step3x','max_vacc_lag'))):,} [Measured] and Coverage View staleness below 1 s, though the "
        f"Nov 30 comparison is not like-for-like (2 vs. 3 live DB nodes). Post-panel Stage 1.5 supplementary re-runs "
        f"on 6 December 2026 confirmed clean 3-node recovery on F5 and F2 [Measured, supplementary re-run, 2026-12-06, 2..3 / 3 live DB nodes]. A production "
        f"deployment (Selected for production, NOT deployed) estimates USD $6,809.56/month with 15% buffer [Calculated], "
        f"$1,190.44 under the $8,000/month ceiling [Assumed (Brief)]."
    )

    # 2.0 INTRODUCTION, PROBLEM STATEMENT, AND PROJECT OBJECTIVES
    rb.h1("2.0 Introduction, Problem Statement, and Project Objectives")
    rb.body(
        "Uganda's immunisation campaigns generate synchronized mobile bursts when offline Facility tablets regain cellular "
        "connectivity. At national scale, NIDH targets 3,200 Facilities across 150 Districts (2,240 tablets during the evening "
        "sync burst), 5.79 events/s normal daily average (500k/day), 611.1 events/s 30-min evening burst average ramping to an "
        "815 events/s evening campaign plateau, 53.3 Cold-Chain Readings/s (3,200 sensors emitting 1/min) governed by World Health "
        "Organization (WHO) +2 C to +8 C bounds [21], and 20,500 concurrent dashboard and analyst users [Assumed (Brief)] / "
        "[Calculated]. Kampala District (D001) drives 20% of national write load [Assumed (Brief)]. Prototype testing uses "
        "scale factor k=10 (61.1 events/s baseline, 224 tablets, 320 sensors at 5.3/s) under strict Annex B synthetic mandates."
    )
    rb.h2("2.1 Pilot Problem Statement Mapped to Architectural Invariants")
    rb.add_table(
        ["Pilot Failure Mode", "Observed Pilot Symptom", "Architectural Invariant & Prototype Mechanism"],
        [
            ["1. Infrastructure Downtime", "Full disk on single DB and planned upgrades halted writes.", "No single point of failure: 3-node Raft DB + 3-broker KRaft (RF=3, minISR=2) + rolling stateless APIs."],
            ["2. Partitions & Clock Skew", "Network splits risked split-brain; fast tablet clocks corrupted dates.", "Strict 2-of-3 quorum fences minority side; clock_skew_sec adjusts Clinical Time while System Time orders edits."],
            ["3. Overload & Bulkheads", "Retransmission storms and sensor bursts starved vaccine traffic.", "Client backoff + jitter; isolated Nginx rate pools, isolated Kafka topics, and isolated workers shed sensors first."],
            ["4. Duplicates & D001 Skew", "Replays caused duplicate doses; concurrent edits vanished; D001 hot-sharded.", "Hash-sharded child_id PK; dual UNIQUE constraints; System Time per-field Child merge; Reject Store audit."],
            ["5. Read / Write Interference", "Heavy summary SQL queries stalled ingestion shards.", "CQRS split: incremental Coverage Views, Valkey 8 20 s single-flight cache, cursor pagination, RBAC, Read Audit Log."],
        ],
        [1.55, 2.45, 3.27],
        font_pt=8.0,
    )
    rb.h2("2.2 Project Objectives and Scope Boundaries")
    rb.add_table(
        ["Obj.", "Measurable Target Criterion", "Assumptions, Scale & Source"],
        [
            ["O1", "Ingestion durability: RPO = 0 on single broker/DB failure; write p95 <= 500 ms at k=10 & 3x burst.", "Barrier #1 Kafka acks=all, RF=3, minISR=2 [Assumed (Brief)]."],
            ["O2", "Bounded CQRS reads: 200 VUs (k=10) p95 <= 2,000 ms, Coverage View freshness <= 60 s, >= 95% cache hit.", "Valkey 20 s TTL + incremental mv_* tables [Assumed (Brief)]."],
            ["O3", "Clinical integrity: Lost = 0, Phantom = 0, Logical duplicates = 0; 100/100 deterministic Profile Conflicts.", "Annex C reconciliation across synthetic SYN-* events."],
            ["O4", "Resilience & SLA: survive DB kill (F1), partition (F5), broker kill (F2), upgrades (E5); design 99.95% / 99.9%.", "Annual availability modeled [Calculated]; host tests prove mechanics."],
            ["O5", "Financial & privacy compliance: $0.00 prototype spend; production <= $8,000/month within Uganda DPPA (2019).", "AWS costs are On-Demand list estimates [Assumed], NOT billed spend."],
        ],
        [0.45, 3.67, 3.15],
        font_pt=8.0,
    )

    # 3.0 METHODS, TOOLS, AND DESIGNS USED FOR THE PROJECT
    rb.h1("3.0 Methods, Tools, and Designs Used for the Project")
    rb.h2("3.1 Two-Barrier Architecture, Per-Event SYN-* Validation, and Data Model")
    rb.body(
        "Barrier #1 decouples mobile upload durability from downstream relational indexing. Nginx (:8443 TLS 1.2/1.3) enforces "
        "dual rate pools (vacc_zone 1,000 r/s burst 500; sensor_zone 60 r/s burst 100) across two stateless FastAPI Ingestion "
        "APIs, which verify mock X-API-Key auth, check batch size (<= 500), compute clock_skew_sec = device_send_ts - System Time "
        "(flagging abs(skew) > 300 s), and publish keyed by child_id to Apache Kafka 3.9.1 KRaft (vaccination-events, 6 partitions, "
        "RF=3, min.insync.replicas=2, acks=all, idempotence enabled) [8]. HTTP 202 Acknowledged returns after ISR quorum confirmation."
    )
    rb.body(
        "Downstream, vacc_processor enforces row-level ^SYN-\\d{10}$ prefixes, UUIDs, vaccine enums (BCG, OPV, PENTA, PCV, "
        "ROTA, IPV, MCV), and doses 1-3 rather than validating every row synchronously at ingest-api; routing malformed individual "
        "rows to rejected_records (Reject Store, SCHEMA_INVALID) ensures one invalid event never drops 499 valid sibling events. "
        "Valid micro-batches execute 3 batched ANY(%s) pre-fetches plus bulk executemany upserts under SERIALIZABLE isolation "
        "across 11 Core-SQL tables (8 core tables + 3 incremental Coverage Views), sharded via USING HASH (child_id), tying Profile "
        "Conflicts by System Time (server_iso, record_id) before Barrier #2 advances Kafka offsets."
    )
    rb.add_figure(
        "diag01_end_to_end_data_flow.png",
        5.55,
        "Diagram 1: End-to-end logical data flow showing Barrier #1 (Kafka ISR), per-event SYN-* quarantine in vacc_processor, Barrier #2 (CockroachDB quorum + offset advance), and CQRS read path. Source: milestone-1-architecture/diagrams/01-end-to-end-data-flow.png.",
    )

    rb.h2("3.2 Actually Used in Prototype vs. Selected for Production (NOT Deployed)")
    rb.add_table(
        ["Tier", "Actually Used in Local Prototype [Measured Config]", "Selected for Production, NOT Deployed", "Gap Not Proven Locally"],
        [
            ["1. Gateway & API", "Nginx 1.27 (:8443 RSA-2048) + 2x FastAPI 0.115.6 / Uvicorn 0.32.1 (1 worker).", "AWS ALB + WAF + Amazon EKS FastAPI pods (3 AZs).", "Managed WAF rules, ACM TLS, multi-AZ failover."],
            ["2. Stream Buffer", "3x Apache Kafka 3.9.1 KRaft (-Xmx256m), vacc (6p) + sensor (3p), RF=3, minISR=2.", "Amazon MSK Provisioned (3x kafka.m7g.xlarge, 900 GB gp3) [11].", "Cross-AZ ISR RTT, 900 GB campaign spooling."],
            ["3. Workers", "Python 3.12 (confluent-kafka 2.6.1, psycopg 3.2.3): 2 vacc + 1 sensor worker.", "EKS Python services + single-writer CDC mv_* + SMS gateway.", "K8s lag HPA, real telecom SMS gateway."],
            ["4. Operational DB", "3x CockroachDB v24.1.7 (--cache=192MiB --max-sql-memory=192MiB), 11 Core-SQL tables.", "CockroachDB Cloud Std (12 vCPU, 3 AZs, 4.5 TB) [5]; fallback [2].", "Cross-AZ Raft RTT, 12-16 vCPU scaling, 3.27 TB SSD."],
            ["5. Archive", "3 inline SQL Coverage Views (mv_*); no cold Parquet tier built locally.", "Coverage Views + Amazon S3 (WORM) Parquet + Amazon Athena [13].", ">90 d / >3 yr S3 tiering & WORM Object Lock."],
            ["6. Hot Cache", "1x Valkey 8-alpine (--maxmemory 128mb allkeys-lru), 20 s TTL single-flight.", "ElastiCache for Valkey (2x cache.r7g.large, 2 AZs) [12].", "Cross-AZ failover at 20,000 dashboard users."],
            ["7. Consensus", "Embedded Raft (CockroachDB Raft + Kafka 3.9.1 KRaft quorum); no ZooKeeper.", "Embedded Managed Raft in CockroachDB Cloud & MSK [1], [8].", "Physical 3-AZ WAN splits vs. Docker bridge."],
            ["8. Orchestration", "Docker Compose v2 (18 services = 16 steady + 2 init) on 8-vCPU/7.75 GiB VM.", "Amazon EKS (6x m7g.large + burst 6x c7g.large) + Terraform [17], [18].", "PodDisruptionBudget & immutable Terraform state."],
            ["9. Observability", "Prometheus v2.54.1 + Grafana 11.2.2 + worker gauges (:9101/:9103/:9102); no kafka-exporter.", "Prometheus/Grafana on EKS + CloudWatch 70%/85% disk alarms.", "Automated SNS paging & multi-week retention."],
            ["10. Security", "Edge TLS 1.2/1.3 only (Docker bridge plaintext), mock keys, PyJWT HS256, FileVault.", "TLS 1.3 + internal mTLS, AWS KMS CMKs, Secrets Manager [18].", "East-west mTLS latency, KMS key rotation."],
            ["11. Release/CI", "Local git CLI (HEAD 751095a; no .github/workflows/, no m3-prototype tag).", "GitHub Actions CI/CD (lint, tests, Trivy scan, Terraform).", "CI image scanning and zero-touch canary gates."],
            ["12. Hosting & DR", "Single MacBook Pro M1 Pro ($0.00/mo); eu-west-1 DR not deployed.", "AWS af-south-1 (3 AZs) + Warm-Standby DR in eu-west-1 [16].", "Cross-continent WAL CRR & 4 h RTO failback."],
        ],
        [1.05, 2.38, 2.17, 1.67],
        font_pt=7.8,
    )
    rb.h2("3.3 Rejected Alternatives, Uganda DPPA Compliance & License Posture")
    rb.add_table(
        ["Tier", "Rejected Alternatives & Brief Justification"],
        [
            ["Database", "YugabyteDB (Apache 2.0 fallback; heavier dual master/tserver local RAM [2]); Cassandra (4-RTT Paxos LWTs degrade unique checks [3]); PostgreSQL/Citus (single-primary bottleneck or cross-shard UNIQUE restrictions [4])."],
            ["Stream", "Redpanda (BSL 1.1 license, absent from managed AWS MSK [9]); RabbitMQ Quorum Queues (destructive consume limits replay under deep campaign queues [10])."],
            ["Workers/Cache", "Apache Flink / Spark Streaming (>3 GB local RAM, >= $500-$1,500/mo [Assumed] overhead); Redis 8 (RSALv2/SSPLv1/AGPLv3 risk vs. Valkey BSD-3 [14]); Memcached + direct operational SQL (violates Failure #5)."],
            ["Hosting", "On-premises data centre (>$150k CAPEX [Assumed], lacks 3 isolated AZs); Serverless API GW/Lambda/DynamoDB (no dual UNIQUE SQL or local fault parity)."],
        ],
        [0.98, 6.29],
        font_pt=8.0,
    )
    rb.body(
        "Under Uganda's Data Protection and Privacy Act, 2019 (Sections 8, 9, 18, 19, 20-22, 23) and 2021 Regulations [15], "
        "[19], [20], NIDH enforces Child data minimization, synthetic SYN-* data locally (Annex B), strict RBAC (HTTP 403 "
        "blocks for DISTRICT_OFFICER across Districts), Read Audit Log entries in audit_read_log, and primary production "
        "selection in AWS af-south-1 (POPIA adequacy) with eu-west-1 DR. Locally, CockroachDB v24.1.7 ($0.00/mo) ran with a "
        "student-obtained 1-month Enterprise Trial license applied via git-ignored .env (live SQL SET (redacted); 20 days "
        "remaining on 6 December 2026, covering both the 2 December panel and 6 December submission) [6], [7]; all 11 tables "
        "use 100% Core SQL (0 Enterprise DDL features), so trial expiry does not affect execution."
    )
    rb.add_figure(
        "diag05_tool_architecture.png",
        5.55,
        "Diagram 5: Selected production technologies (Selected for production, NOT deployed) mapped against local k=10 prototype containers (Actually Used). Source: milestone-2-tool-selection/diagrams/01-tool-architecture.png.",
    )

    # 4.0 RESULTS
    rb.h1("4.0 Results")
    rb.h2("4.1 Prototype Verification ($0.00/mo Spend & Caveats #1-#3)")
    rb.body(
        "milestone-3-prototype/docker-compose.yml defines 18 services (16 steady-state containers + 2 one-shot init jobs, "
        "db-init and kafka-init) after adding nidh-vacc-processor-2 (:9103); pre-optimization runs (E1-E6, D1) operated "
        "with 15 steady-state containers (13 data-plane containers sampled in docker_stats.csv) [Measured]. Compose and live "
        "inspection verify --cache=192MiB --max-sql-memory=192MiB across db-1..3 (superseding decision-log.md's 256MiB note), "
        "with lag exported natively on ports :9101/:9103/:9102 (no kafka-exporter exists). M3 docs cite 3,472.5 MiB idle RAM "
        "and 16.3 s startup without a raw capture log, whereas 6 December 2026 live inspection measured 4,335.36 MiB (4.234 GiB, "
        "54.64% of 7.75 GiB VM RAM) across 16 running containers storing 453,854 Vaccination Events [Measured]."
    )

    rb.h2("4.2 Primary Benchmark Suite E1-E6 and D1 (29-30 November 2026)")
    rb.body(
        "Across the 11 official Annex A/C runs (29-30 November 2026), NIDH reconciled 556,070 unique synthetic Vaccination "
        "Events [Calculated] (632,120 with opt_*; vs. 485,000+ understated in 01-experiment-log.md) and 25,700 Cold-Chain "
        "Readings [Calculated] with zero lost Acknowledged rows, zero phantom rows, zero logical duplicates, and final lag = 0 "
        "[Measured]. Write p95 held well below 500 ms across E1, E3 (concurrent 200 VUs at 241.47 req/s, 99.82% Valkey hit, "
        "read p95 = 75.60 ms), and E5 rolling ingest restarts (0% error rate)."
    )
    rb.add_table(
        ["Exp.", "Live DB", "Vacc Acked (Rate)", "p50 / p95 / p99 (ms)", "Key Resilience, Read & Resource Outcome [Label]"],
        [
            ["E1 Mean (3x)", "3", f"36,700 ({v('e1_aggregate','throughput_mean_rec_s')}/s)", f"35.18 / {v('e1_aggregate','p95_mean_ms')} / 88.20", f"0% err; D001 19.92%; avg peak RAM {e1_peak_ram_avg:,.1f} MiB; mean CPU {e1_mean_cpu}% [Calc.]"],
            ["E3 (200 VUs)", "3", f"{int(float(v('e3_concurrent_users','vacc_records_acked'))):,} ({v('e3_concurrent_users','vacc_throughput_rec_s')}/s)", f"{v('e3_concurrent_users','latency_p50_ms')} / {v('e3_concurrent_users','latency_p95_ms')} / {v('e3_concurrent_users','latency_p99_ms')}", f"145,230 reads ({v('e3_concurrent_users','read_throughput_req_s')}/s, 99.82% hit, read p95={v('e3_concurrent_users','read_latency_p95_ms')} ms); RAM 5,100.6 MiB [Measured]"],
            ["E5 Rolling", "3", f"{int(float(v('e5_planned_downtime','vacc_records_acked'))):,} ({v('e5_planned_downtime','vacc_throughput_rec_s')}/s)", f"{v('e5_planned_downtime','latency_p50_ms')} / {v('e5_planned_downtime','latency_p95_ms')} / {v('e5_planned_downtime','latency_p99_ms')}", "Sequential ingest-1/2 restarts: 0 err / 0 re-attempts; max lag 126; 0/0/0 Annex C [Measured]"],
            ["E4_F1 DB Kill", "3->2->3", f"{int(float(v('e4_F1','vacc_records_acked'))):,} ({v('e4_F1','vacc_throughput_rec_s')}/s)", f"{v('e4_F1','latency_p50_ms')} / {v('e4_F1','latency_p95_ms')} / {v('e4_F1','latency_p99_ms')}", "db-1 kill detected 8 s, rejoined 5 s; lag 694; 3,590 sensors (0 err); 0/0/0 [Measured]"],
            ["E4_F5 DB Part.", "2*", f"{int(float(v('e4_F5','vacc_records_acked'))):,} ({v('e4_F5','vacc_throughput_rec_s')}/s)", f"{v('e4_F5','latency_p50_ms')} / {v('e4_F5','latency_p95_ms')} / {v('e4_F5','latency_p99_ms')}", "*2 DB due stale db-1 gossip: zero split-brain; lag 96; 3,590 sensors (0 err) [Measured]"],
            ["E4_F2 Brk Kill", "2*", f"{int(float(v('e4_F2','vacc_records_acked'))):,} ({v('e4_F2','vacc_throughput_rec_s')}/s)", f"{v('e4_F2','latency_p50_ms')} / {v('e4_F2','latency_p95_ms')} / {float(v('e4_F2','latency_p99_ms')):,.2f}", "*2 DB confound: 10 s KRaft spike max 8,705.95 ms; 0 vacc / 1 sens req err; lag 385 [Measured]"],
            ["E6 / opt_e6", "3 / NR", "4,260 post (2,700 uniq)", "4.26k -> 2,700 rows", "100/100 Profile Conflicts matched policy -> Reject Store; Annex C 0/0/0 [Measured]"],
            ["D1 Durability", "3", "20 / 20 post-ACK kills", "21.94 / 41.84 / 822.44", "20x post-202 broker-1 kills (min/med/max ack ms): 20/20 written to DB [Measured]/[Calc.]"],
            ["E2 Burst+3x", "2*", f"{int(float(v('e2_campaign_burst','grand_total_records'))):,} (to 244.50/s)", f"31.21 / {v('e2_campaign_burst','step_3x_p95_ms')} / 99.85 (3x)", "*2 DB confound: 30 m burst 115,600; 1 worker saturated ~165.83/s [Calc.]; lag 23,600; drain 180 s [Measured]"],
        ],
        [0.98, 0.54, 1.38, 1.36, 3.01],
        font_pt=7.8,
    )
    rb.add_figure(
        "fig01_e1_e3_e5_latency.png",
        5.55,
        "Figure 1: Latency percentiles (p50, p95, p99) across E1 baseline, E3 200-VU concurrency, and E5 rolling restarts relative to the 500 ms write ceiling [Measured] / [Calculated]. Source: 00-ledger/results.csv.",
    )
    rb.add_figure(
        "fig04_e4_fault_resilience.png",
        5.55,
        "Figure 4: E4 fault resilience (F1, F5, F2) contrasting Nov 29-30 primary [Measured] runs against post-panel Dec 6 3-node supplementary runs [Measured, supplementary re-run, 2026-12-06]. Source: 00-ledger/results.csv.",
    )

    rb.h2("4.3 E2 Campaign Burst, Optimization & Caveat #5 (NOT Like-for-Like)")
    rb.body(
        "During E2 (5 m ramp, 15 m 81.5/s plateau, 10 m ramp-down, 2x 163.0/s, 3x 244.50/s steps), Barrier #1 accepted 237,850 "
        "events with 0 errors and 0 HTTP 429 shedding (3x p95 = 55.79 ms [Measured]), while the single consumer saturated at "
        "165.83 rec/s [Calculated], building 23,600 lag that drained over 180 s [Measured] (not '~110 s'). Optimization added "
        "3 batched ANY(%s) pre-fetches, bulk executemany upserts, inline Coverage View deltas (< 1 s staleness), and a second "
        "worker (nidh-vacc-processor-2). Because E2 had 2 live DB nodes while opt_e2_step3x had 3 (and common.sh omitted "
        "nidh-vacc-processor-2 from docker_stats.csv), the comparison is NOT like-for-like:"
    )
    rb.callout(
        "Caveat #5 (Mandatory Methodological Framing):",
        f"Not like-for-like (1 worker / 2 live DB nodes vs. 2 workers / 3 live DB nodes): peak lag fell "
        f"{int(float(v('e2_campaign_burst','max_vacc_lag'))):,} to {int(float(v('opt_e2_step3x','max_vacc_lag'))):,} "
        f"(-11.58%) [Calculated], burst drain edged 165.83 to 174.93 rec/s (+5.49%) [Calculated], post-step drain fell "
        f"180 s to 128 s [Measured], and Coverage View freshness improved from <= 10 s to < 1 s, while nidh-db-2 CPU rose "
        f"(292.91% to 331.34%) [Measured] from the 3rd Raft voter and SERIALIZABLE (40001) hot-row contention on mv_national_summary.",
        border_hex="A63A3A",
        bg_hex=WARN_BG_HEX,
    )
    rb.add_figure(
        "fig02_e2_burst_and_lag.png",
        5.50,
        "Figure 2: E2 campaign burst and 2x/3x step-stress throughput, p95 latency, and Kafka vacc_lag ramp/drain across 2 live DB nodes [Measured] / [Calculated]. Source: milestone-4-experiments/results/e2_campaign_burst/.",
    )
    rb.add_figure(
        "fig03_opt_before_after_and_rerun.png",
        5.55,
        "Figure 3: E2 3x step-stress optimization comparison highlighting Caveat #5 alongside the Dec 6 fresh-volume supplementary run [Measured, supplementary re-run, 2026-12-06, 3 live DB nodes]. Source: 00-ledger/results.csv.",
    )

    rb.h2("4.4 Post-Panel Stage 1.5 Supplementary Re-Runs (6 December 2026) & Live Captures")
    rb.body(
        "To resolve the 2-vs-3 live DB node confound on E4_F5 and E4_F2 without replacing primary 29-30 November numbers, "
        "authorized Stage 1.5 supplementary runs were executed after the Wednesday, 2 December 2026 panel inside an isolated "
        "sandbox copy (COMPOSE_PROJECT_NAME=nidh_rerun_s15, 8 separate volumes). Pre-optimization Scope #1 was NOT reproducible "
        "because vacc_processor.py is untracked in git and already contains post-optimization code (skipped per Rule 1):"
    )
    rb.add_table(
        ["Run", "Original Nov 29-30 Primary [Measured]", "Stage 1.5 Supplementary (2026-12-06) [Measured, supplementary re-run, 2026-12-06, <n> live DB nodes]"],
        [
            ["opt_e6_regression", f"2,700 rows; 100/100 conflicts; 0/0/0 (DB NR)", f"{int(float(v('s15_opt_e6_regression','reconcile_db_total_rows'))):,} rows; 100/100 conflicts; 0/0/0 [3 live DB nodes]"],
            ["opt_e2_step3x", f"73,350; p95={v('opt_e2_step3x','p95_ms')} ms; lag={int(float(v('opt_e2_step3x','max_vacc_lag'))):,}; CPU {v('opt_e2_step3x','peak_total_cpu_pct')}%", f"73,350; p95={v('s15_opt_e2_step3x','p95_ms')} ms; lag={v('s15_opt_e2_step3x','max_vacc_lag')} (fresh empty vols); CPU {v('s15_opt_e2_step3x','peak_total_cpu_pct')}% [3 live DB nodes]"],
            ["E4_F1 (db-1 kill)", f"3->2->3 (8s/5s); p95={v('e4_F1','latency_p95_ms')} ms; lag 694; 0/0/0", f"3->2->3 (7s/10s); p95={v('s15_e4_F1','latency_p95_ms')} ms; lag {v('s15_e4_F1','max_vacc_lag')}; CPU {v('s15_e4_F1','peak_total_cpu_pct')}% [2..3 live DB nodes]"],
            ["E4_F5 (db-1 part.)", f"2 live DB throughout; p95={v('e4_F5','latency_p95_ms')} ms; lag 96", f"Clean 3->2->3 (6s post --alias db-1 heal); p95={v('s15_e4_F5','latency_p95_ms')} ms; lag {v('s15_e4_F5','max_vacc_lag')}; 0/0/0 [2..3 live DB nodes]"],
            ["E4_F2 (brk-1 kill)", f"2 live DB; p95={v('e4_F2','latency_p95_ms')}/p99={float(v('e4_F2','latency_p99_ms')):,.2f} ms; 0 vacc / 1 sens err", f"Continuous 3 live DB nodes; p95={v('s15_e4_F2','latency_p95_ms')}/p99={float(v('s15_e4_F2','latency_p99_ms')):,.2f} ms; lag {v('s15_e4_F2','max_vacc_lag')}; 0 vacc (1 attempt) / 2 sens err; 0/0/0 [3 live DB nodes]"],
        ],
        [1.22, 2.75, 3.30],
        font_pt=7.8,
    )
    rb.body(
        f"Starting opt_e2_step3x on empty sandbox volumes avoided pre-accumulated tables, letting 2 workers drain 244.49 rec/s "
        f"live (lag = {v('s15_opt_e2_step3x','max_vacc_lag')}, p95 = {v('s15_opt_e2_step3x','p95_ms')} ms [Measured, supplementary "
        f"re-run, 2026-12-06, 3 live DB nodes]). Separately, two un-reconciled 2 December live demonstration captures exist under "
        f"results/: live_spike (k=2, {v('live_spike','duration_sec')} s, {int(float(v('live_spike','vacc_records_acked'))):,} at "
        f"{v('live_spike','vacc_throughput_rec_s')}/s, p95={v('live_spike','latency_p95_ms')} ms [Measured]) and live_presentation "
        f"(summary.json={int(float(v('live_presentation','vacc_records_acked'))):,} vs. 443,300 sent.jsonl lines [Measured], "
        f"no reconciliation.json)."
    )

    rb.h2("4.5 Production Cost Model & Caveat #6 Audit (NOT Billed Spend)")
    rb.body(
        "All cloud cost lines below are published AWS and CockroachDB On-Demand list-price estimates (730 h/month basis) for "
        "services Selected for production, NOT deployed (af-south-1 + eu-west-1 DR) - NOT actual billed cloud spend [Assumed] / [Calculated]:"
    )
    rb.add_table(
        ["Selected Service (NOT Deployed)", "Sizing & Pricing Basis [Assumed]", "Monthly USD", "% Base", "Caveat #6 Sensitivity & Storage Audit [Calculated]"],
        [
            ["CockroachDB Cloud Std (3 AZ)", "12 vCPU ($0.22/hr) + 4,500 GB ($0.10/GB) [5], [16]", "$2,377.20", "40.15%", "16 vCPU (+$642.40) -> $7,548.32 ($451.68 margin); 6x4=24 vCPU -> $9,025.84 (OVER by $1,025.84)."],
            ["Amazon MSK KRaft (3 AZ)", "3x kafka.m7g.xlarge ($0.408/hr) + 900 GB gp3 [11]", "$983.52", "16.61%", "Sustains 815-1,164 rec/s campaign bursts using < 5% capacity."],
            ["Amazon EKS + Graviton3", "Control + 6 m7g.large + 112 h burst c7g + 600 GB [17], [18]", "$706.04", "11.92%", "12 vCPU / 33 single-worker pods = 0.364 vCPU/pod; pack --workers 4 or 14 d burst ($195.35)."],
            ["Cross-Region DR (eu-west-1)", "4-vCPU standby + 1.5 TB + 1 TB CRR + 3 TB DR S3", "$707.00", "11.94%", "Meets RPO <= 5 min, RTO <= 4 h DR requirement [15]."],
            ["Net, ALB+WAF, NAT, KMS, CW", "Multi-AZ ALB+WAF, 3 NATs, 5 TB inter-AZ, 2 TB egress [17], [18]", "$698.40", "11.79%", "Covers KMS AES-256 CMK encryption & PDPO audit logging."],
            ["ElastiCache for Valkey (2 AZ)", "2x cache.r7g.large ($0.22/hr, Primary + Replica) [12]", "$321.20", "5.42%", "BSD 3-Clause license; absorbs >= 95% hot dashboard traffic [14]."],
            ["Amazon S3 WORM + Athena", "3,000 GB Parquet ($0.026) + 10 TB Athena ($5/TB) [13], [16]", "$128.00", "2.16%", "11.54x cheaper per logical GB than 3x SSD ($0.30/GB-mo); avoids +$241.88/mo/yr growth."],
            ["Subtotal / +15% Contingency", "$5,921.36 + $888.20 (0.15x) vs. $8,000 Ceiling", "$6,809.56", "100%", "$1,190.44/mo (14.9%) headroom [Calculated]; local prototype = $0.00/mo [Measured]."],
        ],
        [1.55, 1.98, 0.72, 0.54, 2.48],
        font_pt=7.7,
    )
    rb.add_figure(
        "fig05_cost_breakdown.png",
        5.50,
        "Figure 5: Published On-Demand list-price production budget estimate ($6,809.56/mo w/ 15% buffer, Selected for production, NOT deployed) vs. $8,000 ceiling and $0.00 local spend [Assumed]/[Calculated]/[Measured]. Source: 00-ledger/COST.md.",
    )
    rb.add_figure(
        "fig06_scaling_vs_cost_caveat6.png",
        5.55,
        "Figure 6: Caveat #6 audit comparing CockroachDB vCPU tiers against the $8,000/mo ceiling (left) and 11.54x S3 Parquet storage savings avoiding +$242/mo/yr SSD bloat (right) [Calculated]. Source: 00-ledger/COST.md.",
    )

    rb.h2("4.6 Results-to-Objectives Traceability")
    rb.add_table(
        ["Obj.", "Verified Result & Evidence Label", "Source & Outcome"],
        [
            ["O1", "Barrier #1 write p95 <= 104.03 ms (E1-E5) and 55.79 ms at 244.50 rec/s [Measured] (< 500 ms SLA).", "results/e1..e5/ — ACHIEVED."],
            ["O2", "E3 200-VU reads: 241.47 req/s, 99.82% cache hit, p95 = 75.60 ms [Measured] (< 2,000 ms); view lag < 1 s.", "results/e3/, opt_e2 — ACHIEVED."],
            ["O3", "556,070 official + 76,050 opt events reconciled: 0 Lost, 0 Phantom, 0 Logical Duplicates, 100/100 conflicts [Measured].", "reconciliation.json — ACHIEVED."],
            ["O4", "D1 20/20, F1/F5/F2 0% vacc err (Dec 6 3-DB verified), E5 0% err [Measured]; annual 99.95% SLA [Calculated].", "results/{d1,e4,e5}, rerun/ — PARTIAL."],
            ["O5", "$0.00/mo prototype [Measured]; $6,809.56/mo prod estimate [Calculated] (< $8,000); DPPA controls + 16 vCPU limit.", "COST.md, privacy — ACHIEVED."],
        ],
        [0.45, 4.72, 2.10],
        font_pt=7.8,
    )

    # 5.0 CONCLUSION & RECOMMENDATION
    rb.h1("5.0 Conclusion & Recommendation")
    rb.body(
        "NIDH proves that Barrier #1 KRaft quorum Acknowledgment paired with hash-sharded SERIALIZABLE Barrier #2 upserts "
        "guarantees zero lost clinical events on $0.00/month hardware. Key findings across nine audited lessons "
        "(00-ledger/LESSONS.md) show: upgrading to 3 KRaft brokers keeps writes alive across F2/D1; moving ^SYN-\\d{10}$ "
        "validation into vacc_processor quarantines bad rows without failing healthy siblings; 3 batched ANY(%s) pre-fetches "
        "plus incremental deltas cut Coverage View staleness below 1 s; and stream bulkheads kept E4_F2 vaccinations at 0.0% "
        "errors during broker failover."
    )
    rb.bullet("Honest Limitations: ", "Short 10-40 minute single-host Docker runs prove fault mechanics and reconciliation, not annual 99.95% availability or multi-AZ WAN latency; original E2, F5, and F2 ran at 2 live DB nodes while opt ran at 3; common.sh omitted vacc-processor-2; M3 3,472.5 MiB lacks a raw log; Dec 2 live_presentation lacks reconciliation.json.")
    rb.bullet("1. Decouple mv_* Views via Single-Writer CDC: ", "Removing synchronous inline mv_national_summary updates from parallel workers eliminates 40001 hot-row contention (331.34% db-2 CPU in opt_e2_step3x).")
    rb.bullet("2. Multi-Worker Uvicorn & <= 16 vCPU Cap: ", "Packing --workers 4 cuts 33 pods to 12-16 inside 6 x m7g.large, and capping CockroachDB <= 16 vCPU ($7,548.32/mo) protects the $8,000 ceiling.")
    rb.bullet("3. S3 Parquet Tiering, mTLS & CI/CD: ", "Automating >90 d sensor and >3 yr vaccination export captures an 11.54x storage saving, paired with GitHub Actions CI, internal mTLS, AWS KMS, and post-panel Annex B wipe.")

    # Populate exhaustive CLAIMS.csv (>= 95 rows covering every core metric, Caveat, cost line, live inspection, and re-run)
    raw_claims_spec = [
        ("National Facilities count", "3200", "[Assumed (Brief)]", "milestone-1-architecture/01-capacity-estimate.md", "Report 1.0, 2.0"),
        ("National Districts count", "150", "[Assumed (Brief)]", "milestone-4-experiments/README.md", "Report 1.0, 2.0"),
        ("National evening sync tablet count", "2240", "[Assumed (Brief)]", "milestone-1-architecture/01-capacity-estimate.md", "Report 2.0"),
        ("National normal daily vaccination rate (rec/s)", "5.79", "[Calculated]", "milestone-1-architecture/01-capacity-estimate.md", "Report 2.0"),
        ("National 30-min evening burst avg rate (rec/s)", "611.1", "[Calculated]", "milestone-1-architecture/01-capacity-estimate.md", "Report 2.0"),
        ("National campaign plateau rate (rec/s)", "815", "[Calculated]", "milestone-1-architecture/01-capacity-estimate.md", "Report 2.0"),
        ("D001 dominant District traffic share (%)", "20", "[Assumed (Brief)]", "milestone-4-experiments/README.md", "Report 1.0, 2.0"),
        ("National Cold-Chain Reading rate (/s across 3200 sensors)", "53.33", "[Calculated]", "milestone-1-architecture/01-capacity-estimate.md", "Report 2.0"),
        ("k=10 scaled baseline vaccination rate (rec/s)", "61.1", "[Calculated]", "milestone-4-experiments/README.md", "Report 2.0"),
        ("k=10 scaled tablet / sensor counts", "224 / 320", "[Calculated]", "milestone-1-architecture/01-capacity-estimate.md", "Report 2.0"),
        ("Write ingestion p95 SLA ceiling (ms)", "500", "[Assumed (Brief)]", "milestone-1-architecture/03-ack-and-dr-summary.md", "Report 2.2, 4.2"),
        ("Dashboard read p95 SLA ceiling (ms)", "2000", "[Assumed (Brief)]", "milestone-1-architecture/05-failure-scenarios.md", "Report 2.2, 4.2"),
        ("Coverage View maximum staleness SLA (s)", "60", "[Assumed (Brief)]", "milestone-1-architecture/05-failure-scenarios.md", "Report 2.2"),
        ("Monthly cloud budget ceiling (USD)", "8000", "[Assumed (Brief)]", "milestone-2-tool-selection/04-monthly-cost-model.md", "Report 1.0, 2.2, 4.5"),
        ("Local prototype infrastructure spend (USD/mo)", "0.00", "[Measured]", "milestone-5-rebuild/00-ledger/COST.md", "Report 1.0, 4.1"),
        ("CockroachDB Enterprise Trial remaining days on 2026-12-06", "20", "[Assumed]", "Student confirmation (2026-12-06) + crdb_readonly.txt", "Report 3.3"),
        ("Core-SQL schema tables count (8 core + 3 Coverage Views)", "11", "[Measured]", "milestone-3-prototype/db/init.sql", "Report 3.1, 3.3"),
        ("Compose defined services (post-opt)", "18", "[Measured]", "milestone-3-prototype/docker-compose.yml", "Report 1.0, 4.1"),
        ("Compose steady-state containers (post-opt)", "16", "[Measured]", "milestone-5-rebuild/00-ledger/inspection/docker_compose_ps.txt", "Report 4.1"),
        ("Pre-opt steady-state running containers", "15", "[Measured]", "milestone-5-rebuild/00-ledger/ARCHITECTURE.md", "Report 1.0, 4.1"),
        ("CockroachDB runtime cache flag (MiB)", "192", "[Measured]", "milestone-5-rebuild/00-ledger/inspection/docker_args.txt", "Report 3.2, 4.1"),
        ("Live 2026-12-06 cluster memory footprint (MiB)", "4335.36", "[Measured]", "milestone-5-rebuild/00-ledger/inspection/docker_stats.txt", "Report 4.1"),
        ("Live 2026-12-06 stored vaccination_events rows", "453854", "[Measured]", "milestone-5-rebuild/00-ledger/inspection/crdb_readonly.txt", "Report 4.1"),
        ("M3 legacy narrative idle RAM (no raw log)", "3472.5", "[Measured (legacy M3 doc; raw log NOT FOUND)]", "docs/decision-log.md", "Report 4.1, 5.1"),
        ("M3 legacy narrative cold start (no raw log, s)", "16.3", "[Measured (legacy M3 doc; raw log NOT FOUND)]", "docs/decision-log.md", "Report 4.1, 5.1"),
        ("Total unique official Vaccination Events (E1-E6+D1)", "556070", "[Calculated]", "milestone-5-rebuild/00-ledger/RESULTS.md", "Report 1.0, 4.2"),
        ("Total official Cold-Chain Readings (E1,E3,E4,E5)", "25700", "[Calculated]", "milestone-5-rebuild/00-ledger/RESULTS.md", "Report 1.0, 4.2"),
        ("Total unique events including opt_*", "632120", "[Calculated]", "milestone-5-rebuild/00-ledger/RESULTS.md", "Report 4.2"),
        ("E1 mean vaccination throughput (rec/s)", v("e1_aggregate", "throughput_mean_rec_s"), "[Calculated]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.2"),
        ("E1 mean write p95 latency (ms)", v("e1_aggregate", "p95_mean_ms"), "[Calculated]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.2"),
        ("E1 avg cluster mean CPU (%)", str(e1_mean_cpu), "[Calculated]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.2"),
        ("E1 avg cluster peak RAM (MiB)", str(e1_peak_ram_avg), "[Calculated]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.2"),
        ("E1R1 p95 latency (ms)", v("e1_run1", "latency_p95_ms"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report Fig 1"),
        ("E1R2 p95 latency (ms)", v("e1_run2", "latency_p95_ms"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report Fig 1"),
        ("E1R3 p95 latency (ms)", v("e1_run3", "latency_p95_ms"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report Fig 1"),
        ("E3 concurrent write throughput (rec/s)", v("e3_concurrent_users", "vacc_throughput_rec_s"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.2"),
        ("E3 concurrent write p95 latency (ms)", v("e3_concurrent_users", "latency_p95_ms"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.2"),
        ("E3 concurrent write p99 latency (ms)", v("e3_concurrent_users", "latency_p99_ms"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.2"),
        ("E3 dashboard read total OK requests", v("e3_concurrent_users", "read_total_requests_ok"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.2"),
        ("E3 dashboard read throughput (req/s)", v("e3_concurrent_users", "read_throughput_req_s"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.2"),
        ("E3 Valkey cache hit ratio (%)", v("e3_concurrent_users", "read_cache_hit_rate_pct"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.2"),
        ("E3 overall read p95 latency (ms)", v("e3_concurrent_users", "read_latency_p95_ms"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.2"),
        ("E3 cluster peak RAM (MiB)", v("e3_concurrent_users", "peak_total_mem_mib"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.2"),
        ("E5 rolling restart throughput (rec/s)", v("e5_planned_downtime", "vacc_throughput_rec_s"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.2"),
        ("E5 rolling restart write p95 latency (ms)", v("e5_planned_downtime", "latency_p95_ms"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.2"),
        ("E5 rolling restart peak vacc_lag", v("e5_planned_downtime", "max_vacc_lag"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.2"),
        ("E4_F1 acked Vaccination Events", v("e4_F1", "vacc_records_acked"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.2"),
        ("E4_F1 write p95 latency (ms)", v("e4_F1", "latency_p95_ms"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.2"),
        ("E4_F1 peak vacc_lag", v("e4_F1", "max_vacc_lag"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.2"),
        ("E4_F5 acked Vaccination Events (2 DB nodes)", v("e4_F5", "vacc_records_acked"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.2"),
        ("E4_F5 write p95 latency (ms)", v("e4_F5", "latency_p95_ms"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.2"),
        ("E4_F5 peak vacc_lag", v("e4_F5", "max_vacc_lag"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.2"),
        ("E4_F2 acked Vaccination Events (2 DB nodes)", v("e4_F2", "vacc_records_acked"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.2"),
        ("E4_F2 write p95 latency (ms)", v("e4_F2", "latency_p95_ms"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.2"),
        ("E4_F2 write p99 latency (ms)", v("e4_F2", "latency_p99_ms"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.2"),
        ("E4_F2 max write latency spike (ms)", v("e4_F2", "latency_max_ms"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.2"),
        ("E4_F2 Cold-Chain Reading request errors", v("e4_F2", "sensor_errors"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.2"),
        ("E4_F2 peak vacc_lag", v("e4_F2", "max_vacc_lag"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.2"),
        ("E6 Profile Conflicts matched policy", v("e6_duplicates_conflicts", "e6_conflicts_matched_policy"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.2"),
        ("E6 unique DB rows", v("e6_duplicates_conflicts", "reconcile_db_total_rows"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.2"),
        ("D1 surviving post-ACK broker-1 kill DB rows", v("d1_durability", "reconcile_db_total_rows"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.2"),
        ("D1 ack latency median (ms)", v("d1_durability", "ack_latency_median_ms"), "[Calculated]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.2"),
        ("D1 ack latency max (ms)", v("d1_durability", "ack_latency_max_ms"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.2"),
        ("E2 grand total Vaccination Events", v("e2_campaign_burst", "grand_total_records"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.2, 4.3"),
        ("E2 30-min campaign burst total", v("e2_campaign_burst", "burst_30min_total_records"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.2, 4.3"),
        ("E2 step_3x achieved rate (rec/s)", v("e2_campaign_burst", "step_3x_achieved_rec_s"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.3"),
        ("E2 step_3x ingest p95 (ms)", v("e2_campaign_burst", "step_3x_p95_ms"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.2, 4.3"),
        ("E2 step_3x peak vacc_lag (2 DB)", v("e2_campaign_burst", "max_vacc_lag"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.3"),
        ("E2 step_3x average sink drain rate (rec/s)", v("e2_campaign_burst", "step_3x_sink_drain_rec_s_calc"), "[Calculated]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.3"),
        ("E2 post-step lag drain duration (s)", "180", "[Measured]", "milestone-4-experiments/results/e2_campaign_burst/kafka_lag.csv", "Report 4.3"),
        ("E2 peak nidh-db-2 CPU (%)", v("e2_campaign_burst", "db2_max_cpu_pct"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.3"),
        ("opt_e2_step3x Nov 30 primary peak lag (3 DB)", v("opt_e2_step3x", "max_vacc_lag"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.3"),
        ("opt_e2_step3x lag change vs E2 (%, not like-for-like)", "-11.58", "[Calculated]", "milestone-5-rebuild/00-ledger/RESULTS.md", "Report 4.3"),
        ("opt_e2_step3x average sink drain rate (rec/s)", v("opt_e2_step3x", "sink_drain_rec_s_calc"), "[Calculated]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.3"),
        ("opt_e2_step3x post-step drain duration (s)", "128", "[Measured]", "milestone-4-experiments/results/opt_e2_step3x/kafka_lag.csv", "Report 4.3"),
        ("opt_e2_step3x ingest p95 (ms)", v("opt_e2_step3x", "p95_ms"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.3"),
        ("opt_e2_step3x peak nidh-db-2 CPU (%)", v("opt_e2_step3x", "db2_max_cpu_pct"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.3"),
        ("Stage 1.5 s15_opt_e6_regression unique rows", v("s15_opt_e6_regression", "reconcile_db_total_rows"), "[Measured, supplementary re-run, 2026-12-06, 3 live DB nodes]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.4"),
        ("Stage 1.5 s15_opt_e2_step3x ingest p95 (ms)", v("s15_opt_e2_step3x", "p95_ms"), "[Measured, supplementary re-run, 2026-12-06, 3 live DB nodes]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.4"),
        ("Stage 1.5 s15_opt_e2_step3x peak lag (fresh vols)", v("s15_opt_e2_step3x", "max_vacc_lag"), "[Measured, supplementary re-run, 2026-12-06, 3 live DB nodes]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.4"),
        ("Stage 1.5 s15_opt_e2_step3x cluster peak CPU (%)", v("s15_opt_e2_step3x", "peak_total_cpu_pct"), "[Measured, supplementary re-run, 2026-12-06, 3 live DB nodes]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.4"),
        ("Stage 1.5 s15_e4_F1 write p95 (ms)", v("s15_e4_F1", "latency_p95_ms"), "[Measured, supplementary re-run, 2026-12-06, 2..3 live DB nodes]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.4"),
        ("Stage 1.5 s15_e4_F1 peak vacc_lag", v("s15_e4_F1", "max_vacc_lag"), "[Measured, supplementary re-run, 2026-12-06, 2..3 live DB nodes]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.4"),
        ("Stage 1.5 s15_e4_F5 clean 3->2->3 write p95 (ms)", v("s15_e4_F5", "latency_p95_ms"), "[Measured, supplementary re-run, 2026-12-06, 2..3 live DB nodes]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.4"),
        ("Stage 1.5 s15_e4_F5 post-alias rejoin time (s)", "6", "[Measured, supplementary re-run, 2026-12-06, 2..3 live DB nodes]", "milestone-5-rebuild/00-ledger/rerun/RERUN_SUMMARY.md", "Report 4.4"),
        ("Stage 1.5 s15_e4_F5 peak vacc_lag", v("s15_e4_F5", "max_vacc_lag"), "[Measured, supplementary re-run, 2026-12-06, 2..3 live DB nodes]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.4"),
        ("Stage 1.5 s15_e4_F2 3-DB write p95 (ms)", v("s15_e4_F2", "latency_p95_ms"), "[Measured, supplementary re-run, 2026-12-06, 3 live DB nodes]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.4"),
        ("Stage 1.5 s15_e4_F2 3-DB write p99 (ms)", v("s15_e4_F2", "latency_p99_ms"), "[Measured, supplementary re-run, 2026-12-06, 3 live DB nodes]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.4"),
        ("Stage 1.5 s15_e4_F2 3-DB peak vacc_lag", v("s15_e4_F2", "max_vacc_lag"), "[Measured, supplementary re-run, 2026-12-06, 3 live DB nodes]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.4"),
        ("Dec 2 live_spike throughput (rec/s)", v("live_spike", "vacc_throughput_rec_s"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.4"),
        ("Dec 2 live_presentation summary acked", v("live_presentation", "vacc_records_acked"), "[Measured]", "milestone-5-rebuild/00-ledger/results.csv", "Report 4.4"),
        ("Prod est: CockroachDB Cloud Std 12 vCPU (USD/mo)", "2377.20", "[Calculated]", "milestone-5-rebuild/00-ledger/COST.md", "Report 4.5"),
        ("Prod est: Amazon MSK KRaft (USD/mo)", "983.52", "[Calculated]", "milestone-5-rebuild/00-ledger/COST.md", "Report 4.5"),
        ("Prod est: Amazon EKS + Graviton3 (USD/mo)", "706.04", "[Calculated]", "milestone-5-rebuild/00-ledger/COST.md", "Report 4.5"),
        ("Prod est: Cross-Region DR eu-west-1 (USD/mo)", "707.00", "[Calculated]", "milestone-5-rebuild/00-ledger/COST.md", "Report 4.5"),
        ("Prod est: Net, ALB+WAF, NAT, KMS, CW (USD/mo)", "698.40", "[Calculated]", "milestone-5-rebuild/00-ledger/COST.md", "Report 4.5"),
        ("Prod est: ElastiCache for Valkey (USD/mo)", "321.20", "[Calculated]", "milestone-5-rebuild/00-ledger/COST.md", "Report 4.5"),
        ("Prod est: Amazon S3 WORM + Athena (USD/mo)", "128.00", "[Calculated]", "milestone-5-rebuild/00-ledger/COST.md", "Report 4.5"),
        ("Prod est: Baseline monthly subtotal (USD/mo)", "5921.36", "[Calculated]", "milestone-5-rebuild/00-ledger/COST.md", "Report 4.5"),
        ("Prod est: 15% contingency buffer (USD/mo)", "888.20", "[Calculated]", "milestone-5-rebuild/00-ledger/COST.md", "Report 4.5"),
        ("Prod est: Total budget w/ 15% contingency (USD/mo)", "6809.56", "[Calculated]", "milestone-5-rebuild/00-ledger/COST.md", "Report 1.0, 4.5"),
        ("Prod est: Ceiling headroom at 12 vCPU (USD/mo)", "1190.44", "[Calculated]", "milestone-5-rebuild/00-ledger/COST.md", "Report 1.0, 4.5"),
        ("Caveat #6: 16 vCPU total monthly budget (USD/mo)", "7548.32", "[Calculated]", "milestone-5-rebuild/00-ledger/COST.md", "Report 4.5, 5.2"),
        ("Caveat #6: 24 vCPU total monthly budget (USD/mo, OVER)", "9025.84", "[Calculated]", "milestone-5-rebuild/00-ledger/COST.md", "Report 4.5"),
        ("Caveat #6: 12 vCPU EKS per-pod share at 33 pods (vCPU/pod)", "0.364", "[Calculated]", "milestone-5-rebuild/00-ledger/COST.md", "Report 4.5"),
        ("Caveat #6: Storage tier unit-cost ratio (3x SSD / S3 Parquet)", "11.54", "[Calculated]", "milestone-5-rebuild/00-ledger/COST.md", "Report 4.5, 5.2"),
    ]
    for cl, val, lbl, src, wh in raw_claims_spec:
        rb.add_claim(cl, val, lbl, src, wh)

    # Stop page-height accumulation before 6.0 References
    rb.main_body_active = False

    # 6.0 REFERENCES
    rb.h1("6.0 References", page_break_before=True)
    cited_sorted = sorted(rb.cited_nums)
    for num in cited_sorted:
        if num not in IEEE_REFS:
            raise ValueError(f"Cited reference [{num}] missing from IEEE_REFS!")
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Inches(0.32)
        p.paragraph_format.first_line_indent = Inches(-0.32)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.line_spacing = 1.25
        r = p.add_run(f"[{num}] {IEEE_REFS[num]}")
        r.font.name = FONT_NAME
        r.font.size = Pt(10.0)
        r.font.color.rgb = DARK_RGB

    # 7.0 APPENDICES
    rb.h1("7.0 Appendices", page_break_before=True)

    rb.h2("Appendix A. Individual Contributions (milestone-3-prototype/CONTRIBUTIONS.md)")
    rb.body(
        "Individual examination project completed solely by Kawooma Elijah Kaizzi (Registration M24B38/023), spanning "
        "Milestone 1 resilience and data-flow design, Milestone 2 tool selection and DPPA (2019) budget modeling, "
        "Milestone 3 Docker Compose prototype (FastAPI, Kafka KRaft, CockroachDB, Valkey, Prometheus/Grafana), "
        "Milestone 4 fault/burst execution and optimization, and Milestone 5 evidence-locked report and defense slides.",
        pt=10.5,
    )

    rb.h2("Appendix B. AI-Use Declaration Summary (04-verification/AI_USE_ENTRY_DRAFT.md)")
    rb.body(
        "Prior AI assistance is logged in docs/ai-use-declaration.md. During this Milestone 5 evidence rebuild (6 December 2026), "
        "Antigravity (Google DeepMind) ran in an Orchestrator (neon) and Executor (hydrogen) workflow to: (1) audit repository "
        "artifacts against live Docker inspection into 00-ledger/; (2) execute gated Stage 1.5 supplementary runs inside an "
        "isolated sandbox (COMPOSE_PROJECT_NAME=nidh_rerun_s15) under RERUN_APPROVED.txt after the 2 December panel; and "
        "(3) generate 6 PNG charts, this report, and the 12-minute presentation with automated cross-checks. Student confirmed "
        "cover dates, cleared host containers pre-rerun, and signs final visual/Annex B checks.",
        pt=10.5,
    )

    rb.h2("Appendix C. Annex B Synthetic Data & Deletion Summary")
    rb.body(
        "All runs used strictly synthetic data (SYN-* Child IDs, Facilities F0001-F3200, Districts D001-D150, mock auth, and "
        "logs/mock_sms.log) with $0.00 cloud spend. After grading, both original volumes (milestone-3-prototype/stop.sh --wipe "
        "+ raw .jsonl removal per 04-deletion-declaration.md) and Stage 1.5 sandbox resources (8 nidh_rerun_s15_* volumes, "
        "sandbox dir, and 5 local images per DELETION_ADDENDUM.md) must be deleted by the student within 7 days of panel assessment.",
        pt=10.5,
    )

    rb.h2("Appendix D. Additional Architecture & Resilience Diagrams (UI Capture Scope)")
    rb.body(
        "Note on UI captures: Zero Grafana or live dashboard screenshots exist in the repository; none were fabricated or inserted. "
        "Draw.io PNG exports from Milestones 1-2 appear below.",
        pt=10.0,
        italic=True,
        color=MUTED_RGB,
    )
    rb.add_figure("diag02_deployment_zones_replication.png", 5.55, "Diagram 2: 3-AZ AWS af-south-1 deployment & eu-west-1 DR (Selected for production, NOT deployed). Source: milestone-1-architecture/diagrams/02-deployment-zones-replication.png.")
    rb.add_figure("diag03_failure_partition_split_brain.png", 5.55, "Diagram 3: Network partition split-brain fencing (F5) & Barrier #1/#2 broker/worker recovery (F1-F3). Source: milestone-1-architecture/diagrams/03-failure-partition-split-brain.png.")
    rb.add_figure("diag04_failure_overload_and_read_isolation.png", 5.55, "Diagram 4: Dual-pool overload bulkheads (E2) & CQRS read/write isolation (E3). Source: milestone-1-architecture/diagrams/04-failure-overload-and-read-isolation.png.")

    rb.h2("Appendix E. Verified Configuration Excerpts (Zero Secrets)")
    rb.quote_box(
        "# milestone-3-prototype/docker-compose.yml (db-1..3 runtime flags, verified in 00-ledger/inspection/docker_args.txt)\n"
        "cockroachdb/cockroach:v24.1.7 start --insecure --join=db-1,db-2,db-3 --advertise-addr=db-1 --cache=192MiB --max-sql-memory=192MiB\n\n"
        "# milestone-3-prototype/nginx/nginx.conf (dual-pool rate limits & upstreams)\n"
        "limit_req_zone $binary_remote_addr zone=vacc_zone:10m rate=1000r/s;  # burst=500 nodelay\n"
        "limit_req_zone $binary_remote_addr zone=sensor_zone:10m rate=60r/s;   # burst=100 nodelay; limit_req_status 429;\n\n"
        "# milestone-3-prototype/monitoring/prometheus.yml (5s scrape, no kafka-exporter)\n"
        "targets: ['ingest-1:8000','ingest-2:8000'], ['vacc-processor:9101','vacc-processor-2:9103','sensor-processor:9102'],\n"
        "         ['read-api:8001'], cockroachdb '/_status/vars' ['db-1:8080','db-2:8080','db-3:8080']"
    )

    rb.h2("Appendix F. Audited Discrepancies, Course Name & Verbatim Doc Corrections")
    rb.body(
        "Verbatim inaccurate legacy sentences identified during the read-only audit (originals left untouched; listed in "
        "milestone-5-rebuild/README.md for student updates):",
        pt=10.0,
    )
    rb.quote_box(
        '1) milestone-3-prototype/README.md L28 (actual: 16 steady-state + 2 init post-opt; 15 steady-state pre-opt):\n'
        '   "3. Runs `docker compose up -d --build` to launch the ARM64 Docker Compose stack (14 steady-state containers + 2 one-shot init jobs):"\n'
        '2) milestone-3-prototype/README.md L29 (omits 1-month Enterprise Trial via .env atop 100% Core-SQL DDL):\n'
        '   "   - **3× CockroachDB v24.1.7** (`nidh-db-1/2/3`, Raft `RF=3`, `2-of-3` majority quorum, `SERIALIZABLE` isolation, `PRIMARY KEY ... USING HASH(child_id)`)."\n'
        '3) milestone-3-prototype/README.md L68:\n'
        '   "| **Database Version** | CockroachDB Cloud Standard (managed) | Self-hosted `cockroachdb/cockroach:v24.1.7` (Core BSL) | Avoids CockroachDB `v24.3+` CSL 7-day offline telemetry throttling during offline/supervised exams. |"\n'
        '4) milestone-3-prototype/THIRD_PARTY.md L11:\n'
        '   "| **CockroachDB** | `cockroachdb/cockroach:v24.1.7` | https://github.com/cockroachdb/cockroach | Business Source License (BSL) 1.1 / CockroachDB Core (v24.1) |"\n'
        '5) Course Name (Caveat #7): Template P06 specifies "COURSE: Cloud and Distributed Systems"; CONTRIBUTIONS.md L3, context.md L10,\n'
        '   and old report drafts read "Cloud and Distributed Computing". Template cover text preserved verbatim.'
    )

    rb.h2("Appendix G. Rebuild Artifact Index")
    rb.add_table(
        ["Rebuild Artifact Path (milestone-5-rebuild/...)", "Role & Verification Scope"],
        [
            ["00-ledger/{ARCHITECTURE,USED_VS_PRODUCTION,RESULTS,COST,LESSONS,DISCREPANCIES,REVIEW,EVIDENCE_LEDGER}.md", "Audited Stage 1 evidence ledger & 27/27 orchestrator checks"],
            ["00-ledger/{results.csv, extract_results.py}", "777-row deterministic dataset (594 primary + 183 Dec 6 Stage 1.5)"],
            ["00-ledger/rerun/{RERUN_SUMMARY.md, DELETION_ADDENDUM.md, COMMANDS.log}", "Isolated Dec 6 Stage 1.5 3-DB supplementary execution logs"],
            ["03-figures/{fig01..06, diag01..05}.png + CAPTIONS.md", "Rebuilt 300-dpi analytical plots & Draw.io PNG exports"],
            ["01-report/{NIDH_Project_Report.docx, CLAIMS.csv}", "This official template report + full claim ledger"],
            ["02-slides/{NIDH_Presentation_12min.pptx, CLAIMS.csv}", "12-slide 16:9 defense deck (11:00 target) + speaker notes"],
            ["04-verification/{AI_USE_ENTRY_DRAFT.md, VERIFICATION.md} & README.md", "AI disclosure draft, independent audit, and handoff checklist"],
        ],
        [3.85, 3.42],
        font_pt=8.0,
    )

    OUT_DOCX.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUT_DOCX))
    with OUT_CLAIMS.open("w", newline="") as fp:
        w = csv.DictWriter(fp, fieldnames=["claim", "value", "label", "source_path", "where_used"])
        w.writeheader()
        w.writerows(rb.claims)

    print(f"Saved report: {OUT_DOCX} ({OUT_DOCX.stat().st_size:,} bytes)")
    print(f"Saved claims: {OUT_CLAIMS} ({len(rb.claims)} rows)")
    print(f"Cited references ({len(cited_sorted)}): {cited_sorted}")
    print(f"Estimated vertical height (Sections 1.0-5.0): {rb.estimator.height_in:.2f} in (~{rb.estimator.est_pages():.2f} A4 pages)")


if __name__ == "__main__":
    build_report()
