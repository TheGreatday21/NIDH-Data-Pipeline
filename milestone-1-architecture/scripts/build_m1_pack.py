#!/usr/bin/env python3
"""
Builds the submission-ready Milestone 1 Design Pack Word document:
  milestone-1-architecture/NIDH-Milestone-1-Design-Pack.docx

Formatting:
- Trebuchet MS 12 pt, 1.5 line spacing, justified body prose (matching course report standard)
- Written Supporting Justification (<= 4 pages prose, excluding Figures 1-4, Failure Table, Appendices)
- All 4 simplified Draw.io PNG diagrams embedded at full readable width directly where referenced
- Landscape section for the 6-column Five-Pilot-Failure Resilience Table (Appendix A)
- Dedicated Appendices B (Data Model), C (Capacity Estimate), D (Ack/Availability/DR), E (AI-Use)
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

M1_DIR = Path(__file__).resolve().parent.parent
DIAG_DIR = M1_DIR / "diagrams"
OUT_DOCX = M1_DIR / "NIDH-Milestone-1-Design-Pack.docx"

NAVY = RGBColor(0x1B, 0x36, 0x5D)
SLATE = RGBColor(0x33, 0x41, 0x55)
MUTED = RGBColor(0x52, 0x60, 0x6D)
DARK = RGBColor(0x11, 0x18, 0x27)
HEX_NAVY = "1B365D"
HEX_LIGHT = "F0F4F8"
HEX_ALT = "F8FAFC"
HEX_BORDER = "CBD5E1"
HEX_CALLOUT = "EDF2F7"


def set_cell_shading(cell, fill_hex: str):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcPr.append(shd)


def set_cell_margins(cell, top=60, bottom=60, left=100, right=100):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def set_table_borders(table, color=HEX_BORDER):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="6" w:space="0" w:color="{color}"/>'
        f'<w:bottom w:val="single" w:sz="8" w:space="0" w:color="{HEX_NAVY}"/>'
        f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
        f'<w:left w:val="none"/><w:right w:val="none"/><w:insideV w:val="single" w:sz="4" w:space="0" w:color="E2E8F0"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)


def add_inline_formatted(p, text: str, base_size=12, base_color=DARK, default_bold=False):
    """Parses **bold**, `code`, and *italic* inline spans cleanly."""
    # Replace simple LaTeX tokens with crisp readable Unicode
    text = text.replace(r"$\Delta_{\text{skew}} = \text{device\_send\_ts} - \text{ingested\_at\_server}$", "Δ_skew = device_send_ts − ingested_at_server")
    text = text.replace(r"$|\Delta_{\text{skew}}| \le 300\text{ s}$", "|Δ_skew| ≤ 300 s")
    text = text.replace(r"$|\Delta_{\text{skew}}| > 300\text{ s}$", "|Δ_skew| > 300 s")
    text = text.replace(r"$T+1$", "T+1")
    text = text.replace(r"$k \in \{20, 10, 5, 2, 1\}$", "k ∈ {20, 10, 5, 2, 1}")
    text = text.replace(r"$\ge 2$", "≥ 2")
    text = text.replace(r"$A_{\text{node}} = 0.995$", "A_node = 0.995")
    text = text.replace(r"$A_{\text{LB}} = 0.9999$", "A_LB = 0.9999")
    text = text.replace(r"<br>", "\n")
    text = text.replace(r"\&", "&").replace(r"\~", "~")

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
            inner = tok[2:-2]
            # Handle inline code inside bold
            inner_clean = inner.replace("`", "")
            r = p.add_run(inner_clean)
            r.font.name = "Trebuchet MS"
            r.font.size = Pt(base_size)
            r.font.bold = True
            r.font.color.rgb = base_color
        elif tok.startswith("`"):
            r = p.add_run(tok[1:-1])
            r.font.name = "Trebuchet MS"
            r.font.size = Pt(max(base_size - 0.5, 8.5))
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


def add_heading(doc, text: str, level: int = 1):
    p = doc.add_paragraph()
    p.paragraph_format.keep_with_next = True
    if level == 1:
        p.paragraph_format.space_before = Pt(14)
        p.paragraph_format.space_after = Pt(4)
        pPr = p._p.get_or_add_pPr()
        pBdr = parse_xml(f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="8" w:space="3" w:color="{HEX_NAVY}"/></w:pBdr>')
        pPr.append(pBdr)
        r = p.add_run(text)
        r.font.name = "Trebuchet MS"
        r.font.size = Pt(14)
        r.font.bold = True
        r.font.color.rgb = NAVY
    elif level == 2:
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.space_after = Pt(3)
        r = p.add_run(text)
        r.font.name = "Trebuchet MS"
        r.font.size = Pt(12.5)
        r.font.bold = True
        r.font.color.rgb = NAVY
    else:
        p.paragraph_format.space_before = Pt(7)
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(text)
        r.font.name = "Trebuchet MS"
        r.font.size = Pt(11.5)
        r.font.bold = True
        r.font.color.rgb = SLATE
    return p


def add_body(doc, text: str, size=12, spacing=1.5, space_after=5, justify=True):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY if justify else WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.line_spacing = spacing
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    add_inline_formatted(p, text, base_size=size, base_color=DARK)
    return p


def add_bullet(doc, text: str, size=12, spacing=1.5, numbered_prefix: str | None = None):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.left_indent = Inches(0.28)
    p.paragraph_format.first_line_indent = Inches(-0.18)
    p.paragraph_format.line_spacing = spacing
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(4)
    prefix = f"{numbered_prefix} " if numbered_prefix else "•  "
    r0 = p.add_run(prefix)
    r0.font.name = "Trebuchet MS"
    r0.font.size = Pt(size)
    r0.font.bold = True
    r0.font.color.rgb = NAVY
    add_inline_formatted(p, text, base_size=size, base_color=DARK)
    return p


def add_callout(doc, title: str, lines: list[str], size=10.5):
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = tbl.cell(0, 0)
    set_cell_shading(cell, HEX_CALLOUT)
    set_cell_margins(cell, top=90, bottom=90, left=140, right=140)
    tcPr = cell._tc.get_or_add_tcPr()
    tcBorders = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'<w:left w:val="single" w:sz="18" w:space="0" w:color="{HEX_NAVY}"/>'
        f'<w:top w:val="none"/><w:right w:val="none"/><w:bottom w:val="none"/>'
        f'</w:tcBorders>'
    )
    tcPr.append(tcBorders)
    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.25
    rt = p.add_run(title)
    rt.font.name = "Trebuchet MS"
    rt.font.size = Pt(size)
    rt.font.bold = True
    rt.font.color.rgb = NAVY
    for ln in lines:
        p2 = cell.add_paragraph()
        p2.paragraph_format.space_before = Pt(0)
        p2.paragraph_format.space_after = Pt(2)
        p2.paragraph_format.line_spacing = 1.25
        add_inline_formatted(p2, ln, base_size=size, base_color=DARK)
    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(4)


def add_figure(doc, png_name: str, caption: str, width_in: float = 6.55):
    img_path = DIAG_DIR / png_name
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(6)
    p_img.paragraph_format.space_after = Pt(3)
    p_img.paragraph_format.keep_with_next = True
    run = p_img.add_run()
    run.add_picture(str(img_path), width=Inches(width_in))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(0)
    p_cap.paragraph_format.space_after = Pt(8)
    p_cap.paragraph_format.line_spacing = 1.15
    add_inline_formatted(p_cap, caption, base_size=9.5, base_color=MUTED)


def add_styled_table(doc, headers: list[str], rows: list[list[str]], col_widths: list[float] | None = None, font_size: float = 9.0, pad_v: int = 50):
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_table_borders(tbl)

    # Header row (repeat on page break)
    hdr_row = tbl.rows[0]
    trPr = hdr_row._tr.get_or_add_trPr()
    trPr.append(parse_xml(f'<w:tblHeader {nsdecls("w")}/>'))
    trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
    for j, h in enumerate(headers):
        cell = hdr_row.cells[j]
        if col_widths:
            cell.width = Inches(col_widths[j])
        set_cell_shading(cell, HEX_NAVY)
        set_cell_margins(cell, top=pad_v, bottom=pad_v, left=65, right=65)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.08
        r = p.add_run(h)
        r.font.name = "Trebuchet MS"
        r.font.size = Pt(font_size)
        r.font.bold = True
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    for i, row_data in enumerate(rows):
        row = tbl.rows[i + 1]
        rPr = row._tr.get_or_add_trPr()
        rPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
        bg = HEX_ALT if i % 2 == 1 else "FFFFFF"
        for j, val in enumerate(row_data):
            cell = row.cells[j]
            if col_widths:
                cell.width = Inches(col_widths[j])
            set_cell_shading(cell, bg)
            set_cell_margins(cell, top=pad_v - 10 if pad_v > 25 else pad_v, bottom=pad_v - 10 if pad_v > 25 else pad_v, left=65, right=65)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.08
            add_inline_formatted(p, val, base_size=font_size, base_color=DARK)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(2)
    return tbl


def parse_md_table(lines: list[str], start_idx: int):
    """Parses a GitHub-flavored markdown table starting at start_idx. Returns (headers, rows, next_idx)."""
    def split_row(ln: str):
        parts = [c.strip().replace(r"\|", "|") for c in re.split(r"(?<!\\)\|", ln.strip().strip("|"))]
        return parts

    headers = split_row(lines[start_idx])
    rows = []
    idx = start_idx + 2  # skip separator row
    while idx < len(lines) and lines[idx].strip().startswith("|"):
        rows.append(split_row(lines[idx]))
        idx += 1
    return headers, rows, idx


def configure_header_footer(section):
    section.different_first_page_header_footer = False
    hdr = section.header
    hp = hdr.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hr = hp.add_run("National Immunisation Data Hub (NIDH)  |  Milestone 1 Architecture & Resilience Design")
    hr.font.name = "Trebuchet MS"
    hr.font.size = Pt(8.5)
    hr.font.color.rgb = MUTED

    ftr = section.footer
    fp = ftr.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.LEFT
    fr = fp.add_run("Kawooma Elijah Kaizzi (M24B38/023)  •  Strictly Vendor-Neutral Architecture  •  Synthetic Data Mandate (Annex B)")
    fr.font.name = "Trebuchet MS"
    fr.font.size = Pt(8.5)
    fr.font.color.rgb = MUTED


def render_md_section(doc, md_path: Path, body_size=10.5, body_spacing=1.25, table_font=8.5, table_widths_map=None, skip_h1=True, compact=False):
    lines = md_path.read_text().splitlines()
    i = 0
    table_idx = 0
    pad_v = 26 if compact else 50
    while i < len(lines):
        ln = lines[i].strip()
        if not ln or ln == "---":
            i += 1
            continue
        if ln.startswith("# "):
            if not skip_h1:
                add_heading(doc, ln[2:].strip(), level=1)
            i += 1
            continue
        if ln.startswith("## "):
            p = add_heading(doc, ln[3:].strip(), level=2)
            if compact:
                p.paragraph_format.space_before = Pt(5)
                p.paragraph_format.space_after = Pt(2)
                p.runs[0].font.size = Pt(10.5)
            i += 1
            continue
        if ln.startswith("### "):
            p = add_heading(doc, ln[4:].strip(), level=3)
            if compact:
                p.paragraph_format.space_before = Pt(4)
                p.paragraph_format.space_after = Pt(1)
                p.runs[0].font.size = Pt(9.5)
            i += 1
            continue
        if ln.startswith("> "):
            if compact:
                add_body(doc, ln[2:].strip(), size=8.0, spacing=1.08, space_after=3)
            else:
                add_callout(doc, "Scope Note", [ln[2:].strip()], size=9.5)
            i += 1
            continue
        if ln.startswith("```"):
            code_lines = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1
            tbl = doc.add_table(rows=1, cols=1)
            tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
            cell = tbl.cell(0, 0)
            set_cell_shading(cell, "F8FAFC")
            set_cell_margins(cell, top=70, bottom=70, left=100, right=100)
            p = cell.paragraphs[0]
            p.paragraph_format.line_spacing = 1.08
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run("\n".join(code_lines))
            r.font.name = "Courier New"
            r.font.size = Pt(8.0)
            r.font.color.rgb = DARK
            continue
        if ln.startswith("$$"):
            # Render clean readable formula box
            expr = ln.strip("$").strip()
            expr = (
                expr.replace(r"\text{Effective peak seconds}", "Effective peak seconds")
                .replace(r"\tfrac{1}{2}", "0.5 × ")
                .replace(r"\text{ s}", " s")
                .replace(r"\text{ rec/s}", " rec/s")
                .replace(r"\text{ min/yr}", " min/yr")
                .replace(r"\implies", "⇒")
                .replace(r"\approx", "≈")
                .replace(r"\times", "×")
                .replace(r"\quad", "   ")
                .replace(r"\binom{3}{2}", "C(3,2)")
                .replace(r"\left[", "[").replace(r"\right]", "]")
                .replace(r"\mathbf{99.98\%}", "99.98%")
                .replace(r"\%", "%")
                .replace(r"\frac{1,100,000}{1,350 s}", "1,100,000 / 1,350 s")
                .replace(r"R_{\text{peak}}", "R_peak")
                .replace(r"A_{\text{API}}", "A_API")
                .replace(r"A_{\text{quorum-3}}", "A_quorum-3")
                .replace(r"A_{\text{ingest}}", "A_ingest")
                .replace(r"A_{\text{read}}", "A_read")
            )
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after = Pt(4)
            r = p.add_run(expr)
            r.font.name = "Trebuchet MS"
            r.font.size = Pt(10)
            r.font.bold = True
            r.font.color.rgb = NAVY
            i += 1
            continue
        if ln.startswith("|"):
            headers, rows, i = parse_md_table(lines, i)
            widths = table_widths_map.get(table_idx) if table_widths_map else None
            add_styled_table(doc, headers, rows, col_widths=widths, font_size=table_font, pad_v=pad_v)
            table_idx += 1
            continue
        if re.match(r"^\d+\.\s+", ln):
            m = re.match(r"^(\d+\.)\s+(.*)$", ln)
            p = add_bullet(doc, m.group(2), size=body_size, spacing=body_spacing, numbered_prefix=m.group(1))
            if compact:
                p.paragraph_format.space_after = Pt(2)
            i += 1
            continue
        if ln.startswith("- "):
            p = add_bullet(doc, ln[2:].strip(), size=body_size, spacing=body_spacing)
            if compact:
                p.paragraph_format.space_after = Pt(2)
            i += 1
            continue
        # Plain paragraph
        add_body(doc, ln, size=body_size, spacing=body_spacing, space_after=2 if compact else 4)
        i += 1


def build_docx():
    doc = Document()

    # Configure A4 portrait base section
    sec = doc.sections[0]
    sec.page_width = Inches(8.27)
    sec.page_height = Inches(11.69)
    sec.top_margin = Inches(0.8)
    sec.bottom_margin = Inches(0.8)
    sec.left_margin = Inches(0.85)
    sec.right_margin = Inches(0.85)
    configure_header_footer(sec)

    # Set default Normal style cleanly
    normal = doc.styles["Normal"]
    normal.font.name = "Trebuchet MS"
    normal.font.size = Pt(12)
    normal.font.color.rgb = DARK

    # --- COVER BANNER ---
    banner = doc.add_table(rows=1, cols=1)
    banner.alignment = WD_TABLE_ALIGNMENT.CENTER
    bc = banner.cell(0, 0)
    bc.width = Inches(6.57)
    set_cell_shading(bc, HEX_NAVY)
    set_cell_margins(bc, top=160, bottom=160, left=180, right=180)
    bp1 = bc.paragraphs[0]
    bp1.alignment = WD_ALIGN_PARAGRAPH.LEFT
    bp1.paragraph_format.space_after = Pt(4)
    br1 = bp1.add_run("NATIONAL IMMUNISATION DATA HUB (NIDH)")
    br1.font.name = "Trebuchet MS"
    br1.font.size = Pt(16)
    br1.font.bold = True
    br1.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    bp2 = bc.add_paragraph()
    bp2.paragraph_format.space_after = Pt(2)
    br2 = bp2.add_run("Milestone 1: Architecture, Resilience Design & Supporting Justification (20 Marks)")
    br2.font.name = "Trebuchet MS"
    br2.font.size = Pt(12)
    br2.font.color.rgb = RGBColor(0xDA, 0xE8, 0xFC)

    bp3 = bc.add_paragraph()
    bp3.paragraph_format.space_after = Pt(0)
    br3 = bp3.add_run("Student: Kawooma Elijah Kaizzi  |  Student ID: M24B38/023  |  Cloud & Distributed Computing Final Exam")
    br3.font.name = "Trebuchet MS"
    br3.font.size = Pt(9.5)
    br3.font.color.rgb = RGBColor(0xE2, 0xE8, 0xF0)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(4)

    # Rubric & Page-Limit Compliance Overview Table
    add_styled_table(
        doc,
        headers=["Deliverable Component", "Rubric Marks", "Location in This Pack", "Page-Limit Status"],
        rows=[
            ["**Supporting Written Justification**", "Supporting evidence", "Sections 1–6 (Main Body)", "**~1,250 words (~3.5 pages ≤ 4-page cap)**"],
            ["**End-to-End Data-Flow Diagram**", "7 marks", "Figure 1 (Section 1) + `.drawio`", "Excluded from 4-page cap"],
            ["**Deployment Diagram (Zones & Replication)**", "6 marks", "Figure 2 (Section 2) + `.drawio`", "Excluded from 4-page cap"],
            ["**Five-Failure Table & 2 Annotated Drawings**", "3 marks", "Figures 3–4 (Sec. 5–6) + Appendix A", "Excluded from 4-page cap"],
            ["**Logical Data Model (Annex B Aligned)**", "2 marks", "Appendix B", "Max 1 page (excluded from cap)"],
            ["**Capacity Estimate (Working Shown)**", "1 mark", "Appendix C", "Max 1 page (excluded from cap)"],
            ["**Acknowledgement Point, Availability & DR**", "1 mark", "Appendix D", "Excluded from 4-page cap"],
            ["**AI-Use Declaration (Milestone 1)**", "Mandatory", "Appendix E", "Excluded from 4-page cap"],
        ],
        col_widths=[2.25, 1.05, 1.75, 1.52],
        font_size=8.8,
    )

    add_callout(
        doc,
        "Vendor-Neutrality & Honest Evidence Notice",
        [
            "This Milestone 1 pack is **strictly vendor-neutral** (specific tools are selected and benchmarked in Milestones 2–4). Every figure is explicitly labeled **[Assumed (Brief)]**, **[Assumed]**, or **[Calculated]**; empirical **[Measured]** numbers begin in Milestone 4. Native editable Draw.io diagrams live in `milestone-1-architecture/diagrams/*.drawio`.",
        ],
        size=9.5,
    )

    # MAIN BODY: WRITTEN SUPPORTING JUSTIFICATION (<= 4 PAGES PROSE) + FIGURES 1-4
    add_heading(doc, "Supporting Architectural Justification (≤ 4 Pages Excluding Diagrams & Appendices)", level=1)

    just_lines = (M1_DIR / "06-supporting-justification.md").read_text().splitlines()
    for ln in just_lines:
        s = ln.strip()
        if not s or s == "---" or s.startswith("# ") or s.startswith("> "):
            continue
        if s.startswith("## "):
            add_heading(doc, s[3:].strip(), level=2)
            continue
        if s.startswith("!["):
            m = re.search(r"\(diagrams/([^)]+)\)", s)
            if m:
                png_name = m.group(1)
                # Peek caption handled by next line
                doc._pending_png = png_name
            continue
        if s.startswith("*Figure "):
            png_name = getattr(doc, "_pending_png", None)
            cap = s.strip("*")
            # Strip markdown link syntax cleanly for Word caption
            cap = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cap)
            if png_name:
                add_figure(doc, png_name, cap, width_in=6.55)
                doc._pending_png = None
            continue
        if re.match(r"^\d+\.\s+", s):
            m = re.match(r"^(\d+\.)\s+(.*)$", s)
            add_bullet(doc, m.group(2), size=12, spacing=1.5, numbered_prefix=m.group(1))
            continue
        if s.startswith("- "):
            add_bullet(doc, s[2:].strip(), size=12, spacing=1.5)
            continue
        # Clean markdown links in prose
        clean = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
        add_body(doc, clean, size=12, spacing=1.5, space_after=5, justify=True)

    # APPENDIX A (LANDSCAPE): FIVE PILOT FAILURES & SUPPLEMENTARY MATRIX
    sec_land = doc.add_section(WD_SECTION.NEW_PAGE)
    sec_land.orientation = WD_ORIENT.LANDSCAPE
    sec_land.page_width = Inches(11.69)
    sec_land.page_height = Inches(8.27)
    sec_land.top_margin = Inches(0.65)
    sec_land.bottom_margin = Inches(0.65)
    sec_land.left_margin = Inches(0.65)
    sec_land.right_margin = Inches(0.65)
    configure_header_footer(sec_land)

    add_heading(doc, "Appendix A — Five Pilot Failures & Supplementary Resilience Matrix (Excluded from 4-Page Cap)", level=1)
    # Render Sections 1 and 2 of 05-failure-scenarios.md (Figures 3 & 4 replace Section 3)
    f5_lines = (M1_DIR / "05-failure-scenarios.md").read_text().splitlines()
    f5_trimmed = []
    for ln in f5_lines:
        if ln.strip().startswith("## 3. Walkthrough"):
            break
        f5_trimmed.append(ln)
    tmp_f5 = M1_DIR / "scripts" / "_tmp_f5.md"
    tmp_f5.write_text("\n".join(f5_trimmed))
    render_md_section(
        doc,
        tmp_f5,
        body_size=10,
        body_spacing=1.18,
        table_font=8.3,
        table_widths_map={
            0: [1.35, 2.05, 1.65, 1.95, 1.65, 1.74],  # Total 10.39 in (Landscape width)
            1: [1.80, 5.45, 3.14],
        },
    )
    tmp_f5.unlink(missing_ok=True)

    # Portrait appendices B, C (<= 1 page each), D, E
    sec_port = doc.add_section(WD_SECTION.NEW_PAGE)
    sec_port.orientation = WD_ORIENT.PORTRAIT
    sec_port.page_width = Inches(8.27)
    sec_port.page_height = Inches(11.69)
    sec_port.top_margin = Inches(0.55)
    sec_port.bottom_margin = Inches(0.55)
    sec_port.left_margin = Inches(0.6)
    sec_port.right_margin = Inches(0.6)
    configure_header_footer(sec_port)

    # APPENDIX B — DATA MODEL (Strictly <= 1 Page; 2 Marks)
    hb = add_heading(doc, "Appendix B — Logical Data Model (Max 1 Page; 2 Marks; Excluded from 4-Page Cap)", level=1)
    hb.paragraph_format.space_before = Pt(2)
    hb.runs[0].font.size = Pt(12)
    render_md_section(
        doc,
        M1_DIR / "02-data-model.md",
        body_size=9.0,
        body_spacing=1.12,
        table_font=8.0,
        table_widths_map={
            0: [1.35, 1.65, 3.07, 1.00],  # Total 7.07 in
        },
        compact=True,
    )

    # APPENDIX C — CAPACITY ESTIMATE (Strictly <= 1 Page; 1 Mark)
    doc.add_page_break()
    hc = add_heading(doc, "Appendix C — Capacity Estimate with Working Shown (Max 1 Page; 1 Mark; Excluded from 4-Page Cap)", level=1)
    hc.paragraph_format.space_before = Pt(2)
    hc.runs[0].font.size = Pt(12)
    render_md_section(
        doc,
        M1_DIR / "01-capacity-estimate.md",
        body_size=9.0,
        body_spacing=1.12,
        table_font=8.0,
        table_widths_map={
            0: [1.22, 1.65, 1.55, 1.40, 1.25],  # Total 7.07 in
            1: [1.35, 1.72, 1.40, 2.60],        # Total 7.07 in
            2: [1.10, 1.05, 0.95, 1.25, 0.72, 2.00],  # Total 7.07 in
        },
        compact=True,
    )

    # APPENDIX D — ACKNOWLEDGEMENT POINT, AVAILABILITY MATH & DR SUMMARY
    doc.add_page_break()
    add_heading(doc, "Appendix D — Acknowledgement Point, Availability Math & DR Summary (1 Mark; Excluded from 4-Page Cap)", level=1)
    render_md_section(
        doc,
        M1_DIR / "03-ack-and-dr-summary.md",
        body_size=9.5,
        body_spacing=1.18,
        table_font=8.2,
        table_widths_map={
            0: [1.30, 2.85, 2.92],
            1: [1.25, 0.85, 0.92, 2.75, 1.30],
        },
    )

    # APPENDIX E — AI-USE DECLARATION (MILESTONE 1)
    add_heading(doc, "Appendix E — Milestone 1 AI-Use Declaration", level=1)
    add_styled_table(
        doc,
        headers=["Field", "Declaration Detail"],
        rows=[
            ["**Milestone**", "Milestone 1 — Architecture and Resilience Design (Vendor-Neutral)"],
            ["**AI Tool Used**", "Antigravity (Google DeepMind coding & architecture assistant)"],
            [
                "**Purpose of Use**",
                "Structuring repository layout; drafting capacity calculations, logical data model, acknowledgement/DR summary, simplified vendor-neutral Draw.io diagrams, failure-scenario matrix, and supporting justification aligned to the NIDH brief (Annexes A, B, and C).",
            ],
            [
                "**Student Review & Modifications**",
                "*[To be completed by Kawooma Elijah Kaizzi (M24B38/023) after completing our full Milestone 1 review — document which calculations you independently re-checked, design choices you questioned or modified, and how you inspected/refined the `.drawio` diagrams in VS Code.]*",
            ],
        ],
        col_widths=[1.85, 4.82],
        font_size=9.5,
    )

    doc.save(OUT_DOCX)
    print(f"Saved {OUT_DOCX} ({OUT_DOCX.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    build_docx()
