#!/usr/bin/env python3
"""
Builds the exact <= 6-page Milestone 2 Technology Selection Report Word deliverable:
  milestone-2-tool-selection/NIDH-Milestone-2-Technology-Selection-Report.docx

Exact Exam Brief Structure (20 Marks Total):
  - Page 1 (Landscape): Compact Title Banner + Section 1: 12-Category Stack Summary Table (3 marks)
  - Page 2 (Landscape): Section 2 (Part 1): Critical Decisions 1 (Operational DB) & 2 (Event Stream) (part of 7 marks)
  - Page 3 (Landscape): Section 2 (Part 2): Critical Decisions 3 (Processing), 4 (Cache/Analytics), 5 (Hosting) (part of 7 marks)
  - Page 4 (Landscape): Section 3: Milestone 1-to-Tool Traceability Matrix (3 marks)
  - Page 5 (Portrait):  Section 4: Monthly Production Cost Model vs. USD $8,000 Ceiling (4 marks)
  - Page 6 (Portrait):  Section 5: Data-Protection & Privacy Note — Uganda DPPA 2019 (3 marks)
  -----------------------------------------------------------------------------------------------
  TOTAL GRADED REPORT = STRICTLY 6 PAGES (<= 6-page cap!)
  Supporting Attachments (explicitly excluded / supporting evidence without independent marks):
  - Exhibit A (Landscape, 1 page): Updated Architecture Diagram Naming Chosen Tools (10.3" wide PNG)
  - Exhibit B (Portrait, 1 page):  21 Primary IEEE References & Milestone 2 AI-Use Declaration
"""

import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor

M2_DIR = Path(__file__).resolve().parent.parent
DIAG_DIR = M2_DIR / "diagrams"
OUT_DOCX = M2_DIR / "NIDH-Milestone-2-Technology-Selection-Report.docx"

NAVY = RGBColor(0x1B, 0x36, 0x5D)
SLATE = RGBColor(0x33, 0x41, 0x55)
MUTED = RGBColor(0x52, 0x60, 0x6D)
DARK = RGBColor(0x11, 0x18, 0x27)
HEX_NAVY = "1B365D"
HEX_ALT = "F8FAFC"
HEX_BORDER = "CBD5E1"
HEX_CALLOUT = "EDF2F7"


def set_cell_shading(cell, fill_hex: str):
    cell._tc.get_or_add_tcPr().append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>'))


def set_cell_margins(cell, top=28, bottom=28, left=60, right=60):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def set_table_borders(table, color=HEX_BORDER):
    table._tbl.tblPr.append(
        parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            f'<w:top w:val="single" w:sz="6" w:space="0" w:color="{color}"/>'
            f'<w:bottom w:val="single" w:sz="8" w:space="0" w:color="{HEX_NAVY}"/>'
            f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
            f'<w:left w:val="none"/><w:right w:val="none"/>'
            f'<w:insideV w:val="single" w:sz="4" w:space="0" w:color="E2E8F0"/>'
            f'</w:tblBorders>'
        )
    )


def add_inline(p, text: str, base_size=8.5, base_color=DARK, default_bold=False):
    text = text.replace("<br>", "\n").replace(r"\&", "&").replace(r"\~", "~")
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    token_re = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)")
    pos = 0
    for m in token_re.finditer(text):
        if m.start() > pos:
            r = p.add_run(text[pos:m.start()])
            r.font.name = "Trebuchet MS"
            r.font.size = Pt(base_size)
            r.font.bold = default_bold
            r.font.color.rgb = base_color
        tok = m.group(0)
        if tok.startswith("**"):
            r = p.add_run(tok[2:-2].replace("`", ""))
            r.font.name = "Trebuchet MS"
            r.font.size = Pt(base_size)
            r.font.bold = True
            r.font.color.rgb = base_color
        elif tok.startswith("`"):
            r = p.add_run(tok[1:-1])
            r.font.name = "Trebuchet MS"
            r.font.size = Pt(max(base_size - 0.3, 6.8))
            r.font.bold = default_bold
            r.font.color.rgb = NAVY
        elif tok.startswith("*"):
            r = p.add_run(tok[1:-1])
            r.font.name = "Trebuchet MS"
            r.font.size = Pt(base_size)
            r.font.italic = True
            r.font.color.rgb = base_color
        pos = m.end()
    if pos < len(text):
        r = p.add_run(text[pos:])
        r.font.name = "Trebuchet MS"
        r.font.size = Pt(base_size)
        r.font.bold = default_bold
        r.font.color.rgb = base_color


def add_sec_heading(doc, text: str, space_before=2, size=11.5):
    p = doc.add_paragraph()
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(2.5)
    p._p.get_or_add_pPr().append(
        parse_xml(f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="8" w:space="2" w:color="{HEX_NAVY}"/></w:pBdr>')
    )
    r = p.add_run(text)
    r.font.name = "Trebuchet MS"
    r.font.size = Pt(size)
    r.font.bold = True
    r.font.color.rgb = NAVY
    return p


def add_sub_heading(doc, text: str, space_before=4, size=9.8):
    p = doc.add_paragraph()
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(1.5)
    r = p.add_run(text)
    r.font.name = "Trebuchet MS"
    r.font.size = Pt(size)
    r.font.bold = True
    r.font.color.rgb = NAVY
    return p


def add_body(doc, text: str, size=8.4, spacing=1.10, space_after=2.5, justify=True):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY if justify else WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.line_spacing = spacing
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    add_inline(p, text, base_size=size, base_color=DARK)
    return p


def add_bullet(doc, text: str, size=8.3, spacing=1.08, numbered_prefix: str | None = None):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.left_indent = Inches(0.22)
    p.paragraph_format.first_line_indent = Inches(-0.15)
    p.paragraph_format.line_spacing = spacing
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(2.0)
    r0 = p.add_run(f"{numbered_prefix} " if numbered_prefix else "• ")
    r0.font.name = "Trebuchet MS"
    r0.font.size = Pt(size)
    r0.font.bold = True
    r0.font.color.rgb = NAVY
    add_inline(p, text, base_size=size, base_color=DARK)
    return p


def add_styled_table(doc, headers, rows, col_widths, font_size=7.4, pad_v=24):
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_table_borders(tbl)

    hdr = tbl.rows[0]
    trPr = hdr._tr.get_or_add_trPr()
    trPr.append(parse_xml(f'<w:tblHeader {nsdecls("w")}/>'))
    trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
    for j, h in enumerate(headers):
        cell = hdr.cells[j]
        cell.width = Inches(col_widths[j])
        set_cell_shading(cell, HEX_NAVY)
        set_cell_margins(cell, top=pad_v + 6, bottom=pad_v + 6, left=55, right=55)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.06
        r = p.add_run(re.sub(r"\*+", "", h))
        r.font.name = "Trebuchet MS"
        r.font.size = Pt(font_size)
        r.font.bold = True
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    for i, row_data in enumerate(rows):
        row = tbl.rows[i + 1]
        row._tr.get_or_add_trPr().append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
        bg = HEX_ALT if i % 2 == 1 else "FFFFFF"
        for j, val in enumerate(row_data):
            cell = row.cells[j]
            cell.width = Inches(col_widths[j])
            set_cell_shading(cell, bg)
            set_cell_margins(cell, top=pad_v, bottom=pad_v, left=55, right=55)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.06
            add_inline(p, val, base_size=font_size, base_color=DARK)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(2.0)
    return tbl


def parse_md_table(lines, start_idx):
    def split_row(ln):
        return [c.strip().replace(r"\|", "|") for c in re.split(r"(?<!\\)\|", ln.strip().strip("|"))]

    headers = split_row(lines[start_idx])
    rows = []
    idx = start_idx + 2
    while idx < len(lines) and lines[idx].strip().startswith("|"):
        rows.append(split_row(lines[idx]))
        idx += 1
    return headers, rows, idx


def configure_hf(section):
    section.different_first_page_header_footer = False
    hp = section.header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hr = hp.add_run("National Immunisation Data Hub (NIDH)  |  Milestone 2: Technology Selection Report (≤ 6 Pages, 20 Marks)")
    hr.font.name = "Trebuchet MS"
    hr.font.size = Pt(8.0)
    hr.font.color.rgb = MUTED

    fp = section.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.LEFT
    fr = fp.add_run("Kawooma Elijah Kaizzi (M24B38/023)  •  AWS af-south-1 ($6,810/mo w/ 15% < $8k) & Local M1 Pro ($0/mo)  •  Uganda DPPA 2019")
    fr.font.name = "Trebuchet MS"
    fr.font.size = Pt(8.0)
    fr.font.color.rgb = MUTED


def render_md_lines(doc, lines, body_size=8.3, table_font=7.4, pad_v=24, table_widths_map=None, start_tidx=0):
    i = 0
    t_idx = start_tidx
    while i < len(lines):
        ln = lines[i].strip()
        if not ln or ln == "---" or ln.startswith("# "):
            i += 1
            continue
        if ln.startswith("## "):
            add_sub_heading(doc, ln[3:].strip(), space_before=3.5, size=9.6)
            i += 1
            continue
        if ln.startswith("> "):
            q_parts = []
            while i < len(lines) and lines[i].strip().startswith("> "):
                q_parts.append(lines[i].strip()[2:].strip())
                i += 1
            add_body(doc, "  ".join(q_parts), size=body_size - 0.3, spacing=1.06, space_after=2.5)
            continue
        if ln.startswith("|"):
            headers, rows, i = parse_md_table(lines, i)
            widths = table_widths_map[t_idx]
            add_styled_table(doc, headers, rows, col_widths=widths, font_size=table_font, pad_v=pad_v)
            t_idx += 1
            continue
        if re.match(r"^\d+\.\s+", ln):
            m = re.match(r"^(\d+\.)\s+(.*)$", ln)
            add_bullet(doc, m.group(2), size=body_size, spacing=1.08, numbered_prefix=m.group(1))
            i += 1
            continue
        if ln.startswith("- "):
            add_bullet(doc, ln[2:].strip(), size=body_size, spacing=1.08)
            i += 1
            continue
        add_body(doc, ln, size=body_size, spacing=1.08, space_after=2.5)
        i += 1
    return t_idx


def set_landscape(sec):
    sec.orientation = WD_ORIENT.LANDSCAPE
    sec.page_width = Inches(11.69)
    sec.page_height = Inches(8.27)
    sec.top_margin = Inches(0.48)
    sec.bottom_margin = Inches(0.48)
    sec.left_margin = Inches(0.50)
    sec.right_margin = Inches(0.50)
    configure_hf(sec)


def set_portrait(sec):
    sec.orientation = WD_ORIENT.PORTRAIT
    sec.page_width = Inches(8.27)
    sec.page_height = Inches(11.69)
    sec.top_margin = Inches(0.52)
    sec.bottom_margin = Inches(0.52)
    sec.left_margin = Inches(0.55)
    sec.right_margin = Inches(0.55)
    configure_hf(sec)


def build_docx():
    doc = Document()
    normal = doc.styles["Normal"]
    normal.font.name = "Trebuchet MS"
    normal.font.size = Pt(9.0)
    normal.font.color.rgb = DARK

    # PAGES 1–4 (LANDSCAPE): Stack Table + 5 Critical Comparisons + Traceability
    sec1 = doc.sections[0]
    set_landscape(sec1)

    # Compact Title Banner on Page 1
    banner = doc.add_table(rows=1, cols=1)
    banner.alignment = WD_TABLE_ALIGNMENT.CENTER
    bc = banner.cell(0, 0)
    bc.width = Inches(10.69)
    set_cell_shading(bc, HEX_NAVY)
    set_cell_margins(bc, top=70, bottom=70, left=120, right=120)
    bp1 = bc.paragraphs[0]
    bp1.paragraph_format.space_after = Pt(1.5)
    br1 = bp1.add_run("NATIONAL IMMUNISATION DATA HUB (NIDH) — MILESTONE 2: TECHNOLOGY SELECTION REPORT (6 PAGES, 20 MARKS)")
    br1.font.name = "Trebuchet MS"
    br1.font.size = Pt(11.5)
    br1.font.bold = True
    br1.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    bp2 = bc.add_paragraph()
    bp2.paragraph_format.space_after = Pt(0)
    br2 = bp2.add_run(
        "Student: Kawooma Elijah Kaizzi (M24B38/023)  |  Sec 1: Stack Table (3m, p.1) • Sec 2: 5 Critical Comparisons (7m, pp.2–3) • "
        "Sec 3: Traceability (3m, p.4) • Sec 4: Cost Model (4m, p.5) • Sec 5: DPPA 2019 Privacy (3m, p.6)  |  Exhibits A–B: Tool Diagram & IEEE Refs"
    )
    br2.font.name = "Trebuchet MS"
    br2.font.size = Pt(7.8)
    br2.font.color.rgb = RGBColor(0xDA, 0xE8, 0xFC)

    # --- PAGE 1: Section 1 — Stack Summary Table (3 Marks) ---
    add_sec_heading(doc, "1. Technology Stack Summary Table — Production vs. Local Prototype (3 Marks)", space_before=4, size=11.5)
    render_md_lines(
        doc,
        (M2_DIR / "01-stack-table.md").read_text(encoding="utf-8").splitlines(),
        body_size=8.8,
        table_font=8.0,
        pad_v=28,
        table_widths_map={0: [0.32, 1.22, 2.38, 2.38, 1.11, 3.28]},  # 10.69 in
    )

    # --- PAGES 2–3: Section 2 — Five Critical Decision Comparisons (7 Marks) ---
    comp_lines = (M2_DIR / "02-critical-tool-comparisons.md").read_text(encoding="utf-8").splitlines()
    split_idx = next(idx for idx, l in enumerate(comp_lines) if l.strip().startswith("## Decision 3"))

    doc.add_page_break()
    add_sec_heading(doc, "2. Critical Technology Decision Comparisons — Part 1: Operational Datastore & Event Stream (7 Marks Total)", space_before=0, size=11.5)
    comp_widths = {
        0: [1.05, 2.50, 2.40, 2.37, 2.37],
        1: [1.15, 3.30, 3.12, 3.12],
        2: [1.15, 3.30, 3.12, 3.12],
        3: [1.15, 3.30, 3.12, 3.12],
        4: [1.15, 3.30, 3.12, 3.12],
    }
    t_next = render_md_lines(doc, comp_lines[:split_idx], body_size=9.0, table_font=8.2, pad_v=30, table_widths_map=comp_widths, start_tidx=0)

    doc.add_page_break()
    add_sec_heading(doc, "2. Critical Technology Decision Comparisons — Part 2: Processing, Cache/Analytics & Hosting", space_before=0, size=11.5)
    render_md_lines(doc, comp_lines[split_idx:], body_size=9.0, table_font=8.2, pad_v=28, table_widths_map=comp_widths, start_tidx=t_next)

    # --- PAGE 4: Section 3 — Traceability Matrix (3 Marks) ---
    doc.add_page_break()
    add_sec_heading(doc, "3. Milestone 1 Risks & Decisions to Selected Tools — Traceability Matrix (3 Marks)", space_before=0, size=11.5)
    render_md_lines(
        doc,
        (M2_DIR / "03-traceability-matrix.md").read_text(encoding="utf-8").splitlines(),
        body_size=8.8,
        table_font=8.0,
        pad_v=26,
        table_widths_map={0: [1.75, 1.12, 1.82, 3.10, 2.90]},  # 10.69 in
    )

    # PAGES 5–6 (PORTRAIT): Monthly Cost Model (4m) & DPPA 2019 Privacy Note (3m)
    sec2 = doc.add_section(WD_SECTION.NEW_PAGE)
    set_portrait(sec2)

    # --- PAGE 5: Section 4 — Monthly Production Cost Model (4 Marks) ---
    add_sec_heading(doc, "4. Monthly Production Cost Model vs. USD $8,000 Ceiling (4 Marks)", space_before=0, size=12.0)
    render_md_lines(
        doc,
        (M2_DIR / "04-monthly-cost-model.md").read_text(encoding="utf-8").splitlines(),
        body_size=8.8,
        table_font=8.0,
        pad_v=28,
        table_widths_map={0: [1.55, 1.55, 1.40, 0.77, 1.90]},  # 7.17 in
    )

    # --- PAGE 6: Section 5 — Data-Protection & Privacy Note (3 Marks) ---
    doc.add_page_break()
    add_sec_heading(doc, "5. Data-Protection and Privacy Note — Uganda DPPA 2019 & Annex B (3 Marks)", space_before=0, size=12.0)
    render_md_lines(
        doc,
        (M2_DIR / "05-data-protection-privacy-note.md").read_text(encoding="utf-8").splitlines(),
        body_size=8.6,
        table_font=7.9,
        pad_v=26,
        table_widths_map={
            0: [1.35, 2.40, 3.42],  # 7.17 in
            1: [1.20, 2.98, 2.99],  # 7.17 in
        },
    )

    # EXHIBIT A (LANDSCAPE): Updated Architecture Diagram Naming Chosen Tools
    sec3 = doc.add_section(WD_SECTION.NEW_PAGE)
    set_landscape(sec3)
    add_sec_heading(doc, "Supporting Exhibit A — Updated Architecture Diagram Naming Chosen Tools (Excluded from 6-Page Cap)", space_before=0, size=11.5)
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(4)
    p_img.paragraph_format.space_after = Pt(4)
    p_img.add_run().add_picture(str(DIAG_DIR / "01-tool-architecture.png"), width=Inches(10.35))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_after = Pt(0)
    add_inline(
        p_cap,
        "*Exhibit A: Concrete NIDH production (AWS af-south-1 + eu-west-1 DR) and local ARM64 prototype tool architecture mirroring Milestone 1's 3-swimlane layout. Native editable Draw.io XML with vector icons: `milestone-2-tool-selection/diagrams/01-tool-architecture.drawio`.*",
        base_size=8.5,
        base_color=MUTED,
    )

    # EXHIBIT B (PORTRAIT): 21 Primary IEEE References & AI-Use Declaration
    sec4 = doc.add_section(WD_SECTION.NEW_PAGE)
    set_portrait(sec4)
    add_sec_heading(doc, "Supporting Exhibit B — Primary IEEE References & Milestone 2 AI-Use Declaration", space_before=0, size=11.5)

    for ln in (M2_DIR / "06-references-ieee.md").read_text(encoding="utf-8").splitlines():
        s = ln.strip()
        if not s or s.startswith("# "):
            continue
        if re.match(r"^\d+\.\s+\[\d+\]", s):
            cleaned = re.sub(r"^\d+\.\s+", "", s)
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.left_indent = Inches(0.28)
            p.paragraph_format.first_line_indent = Inches(-0.28)
            p.paragraph_format.line_spacing = 1.08
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(1.8)
            add_inline(p, cleaned, base_size=7.8, base_color=DARK)
        else:
            add_body(doc, s, size=8.2, spacing=1.08, space_after=3)

    add_sub_heading(doc, "Milestone 2 AI-Use Declaration", space_before=6, size=10.0)
    add_styled_table(
        doc,
        headers=["Field", "Declaration Detail"],
        rows=[
            ["**Milestone**", "Milestone 2 — Tool Selection, Cost Model, Privacy & Updated Tool Architecture (20 Marks)"],
            ["**AI Tool Used**", "Antigravity (Google DeepMind coding & architecture assistant)"],
            [
                "**Purpose of Use**",
                "Verifying software licenses (CockroachDB CSL vs. v24.1 Core, Apache Kafka 3.9 Apache 2.0, Valkey BSD-3 vs. Redis 8 tri-license), AWS af-south-1 pricing references, Uganda DPPA (2019) statutory sections, and WHO 2–8 °C cold-chain thresholds; drafting the 6-page Technology Selection Report (Stack Table, 5 Critical Comparisons, Traceability Matrix, Monthly Cost Model, Privacy Note), 21 IEEE references, and icon-enriched Draw.io tool architecture diagram.",
            ],
            [
                "**Student Review & Modifications**",
                "*[To be completed by Kawooma Elijah Kaizzi (M24B38/023) before Moodle submission — note which cloud rates, licenses, and code-vs-doc catches (SYN-* validation location, 3-broker KRaft quorum, removal of nonexistent kafka-exporter, exact container heap/cache settings) you independently verified.]*",
            ],
        ],
        col_widths=[1.75, 5.42],
        font_size=8.0,
        pad_v=28,
    )

    doc.save(OUT_DOCX)
    print(f"Saved {OUT_DOCX} ({OUT_DOCX.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    build_docx()
