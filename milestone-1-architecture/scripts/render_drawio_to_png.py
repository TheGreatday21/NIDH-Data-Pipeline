#!/usr/bin/env python3
"""
Renders native `.drawio` XML diagrams directly to crisp 240-DPI PNG images using Matplotlib,
preserving exact coordinates, shapes (rounded boxes, cylinders, swimlanes), explicit anchor
ports (exitX/exitY/entryX/entryY), orthogonal polylines, colors, dashed lines, and clean
text wrapping so Word/PowerPoint documents mirror the exact Draw.io diagrams edited in VS Code.
"""

import html
import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/nidh_mpl_cache")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Ellipse, FancyArrowPatch, FancyBboxPatch, Rectangle

M1_DIR = Path(__file__).resolve().parent.parent
DIAG_DIR = M1_DIR / "diagrams"

HTML_TAG_RE = re.compile(r"</?(?:b|i|u|span|div|font|p|strong|em)\b[^>]*>", flags=re.IGNORECASE)


def parse_style(style_str: str) -> dict:
    d = {}
    for item in (style_str or "").split(";"):
        if "=" in item:
            k, v = item.split("=", 1)
            d[k.strip()] = v.strip()
        elif item.strip():
            d[item.strip()] = "1"
    return d


def strip_html(val: str) -> list[tuple[str, bool]]:
    """Returns list of (line_text, is_bold) from Draw.io HTML labels without eating `<` math signs."""
    if not val:
        return []
    raw_lines = re.split(r"<br\s*/?>|\n", val, flags=re.IGNORECASE)
    out = []
    for ln in raw_lines:
        is_bold = bool(re.search(r"<(?:b|strong)\b", ln, flags=re.IGNORECASE))
        clean = HTML_TAG_RE.sub("", ln)
        clean = html.unescape(clean).strip()
        if clean:
            out.append((clean, is_bold))
    return out


def anchor_point(box: dict, ex_key: str, ey_key: str, style: dict) -> tuple[float, float] | None:
    if ex_key in style and ey_key in style:
        return (
            box["x"] + float(style[ex_key]) * box["w"],
            box["y"] + float(style[ey_key]) * box["h"],
        )
    return None


def render_one(drawio_path: Path, png_path: Path) -> None:
    tree = ET.parse(drawio_path)
    root = tree.getroot()
    model = root.find(".//mxGraphModel")
    pw = float(model.attrib.get("pageWidth", 1440))
    ph = float(model.attrib.get("pageHeight", 840))

    cells = root.findall(".//mxCell")
    verts = {}
    edges = []

    for c in cells:
        cid = c.attrib.get("id")
        if cid in ("0", "1"):
            continue
        geom = c.find("mxGeometry")
        style = parse_style(c.attrib.get("style", ""))
        val = c.attrib.get("value", "")
        if c.attrib.get("vertex") == "1" and geom is not None:
            x = float(geom.attrib.get("x", 0))
            y = float(geom.attrib.get("y", 0))
            w = float(geom.attrib.get("width", 100))
            h = float(geom.attrib.get("height", 50))
            verts[cid] = {"x": x, "y": y, "w": w, "h": h, "style": style, "val": val}
        elif c.attrib.get("edge") == "1":
            pts = []
            if geom is not None:
                arr = geom.find("Array")
                if arr is not None:
                    for pt in arr.findall("mxPoint"):
                        pts.append((float(pt.attrib["x"]), float(pt.attrib["y"])))
            edges.append({
                "src": c.attrib.get("source"),
                "tgt": c.attrib.get("target"),
                "style": style,
                "val": val,
                "pts": pts,
            })

    fig_w = pw / 110.0
    fig_h = ph / 110.0
    fig, ax = plt.subplots(figsize=(fig_w, fig_h), dpi=240)
    fig.patch.set_facecolor("white")
    ax.set_xlim(0, pw)
    ax.set_ylim(ph, 0)
    ax.axis("off")

    # Draw vertices in XML order (background lanes first, foreground nodes on top)
    for cid, v in verts.items():
        x, y, w, h = v["x"], v["y"], v["w"], v["h"]
        st = v["style"]
        fill = st.get("fillColor", "#ffffff")
        stroke = st.get("strokeColor", "#333333")
        lw = float(st.get("strokeWidth", 1.2))
        ls = "--" if st.get("dashed") == "1" else "-"
        fcol = st.get("fontColor", "#111827")
        fsize = float(st.get("fontSize", 11)) * 0.78
        shape = st.get("shape", "")

        if shape == "cylinder3":
            cap_h = min(18.0, h * 0.22)
            rect = Rectangle((x, y + cap_h / 2), w, h - cap_h, facecolor=fill, edgecolor=stroke, linewidth=lw, linestyle=ls, zorder=2)
            ax.add_patch(rect)
            bot = Ellipse((x + w / 2, y + h - cap_h / 2), w, cap_h, facecolor=fill, edgecolor=stroke, linewidth=lw, zorder=2)
            ax.add_patch(bot)
            inner = Rectangle((x + lw * 0.6, y + cap_h / 2), w - lw * 1.2, h - cap_h, facecolor=fill, edgecolor="none", zorder=2.1)
            ax.add_patch(inner)
            top = Ellipse((x + w / 2, y + cap_h / 2), w, cap_h, facecolor=fill, edgecolor=stroke, linewidth=lw, zorder=2.5)
            ax.add_patch(top)
        elif st.get("rounded") == "1":
            patch = FancyBboxPatch(
                (x, y), w, h, boxstyle="round,pad=0,rounding_size=8",
                facecolor=fill, edgecolor=stroke, linewidth=lw, linestyle=ls, zorder=2,
            )
            ax.add_patch(patch)
        else:
            patch = Rectangle((x, y), w, h, facecolor=fill, edgecolor=stroke, linewidth=lw, linestyle=ls, zorder=2)
            ax.add_patch(patch)

        lines = strip_html(v["val"])
        if not lines:
            continue
        valign = st.get("verticalAlign", "middle")
        halign = st.get("align", "center")

        if halign == "left":
            tx = x + float(st.get("spacingLeft", 10))
        else:
            tx = x + w / 2.0

        line_step = fsize * 1.95
        if valign == "top":
            ty0 = y + float(st.get("spacingTop", 8)) + fsize * 0.9
            for idx, (txt, bold) in enumerate(lines):
                ax.text(tx, ty0 + idx * line_step, txt, ha=halign, va="center",
                        fontsize=fsize, fontweight="bold" if bold else "normal",
                        color=fcol, family="Trebuchet MS", zorder=4)
        else:
            cy = y + h / 2.0 + (4.0 if shape == "cylinder3" else 0.0)
            total_h = (len(lines) - 1) * line_step
            ty0 = cy - total_h / 2.0
            for idx, (txt, bold) in enumerate(lines):
                ax.text(tx, ty0 + idx * line_step, txt, ha=halign, va="center",
                        fontsize=fsize, fontweight="bold" if bold else "normal",
                        color=fcol, family="Trebuchet MS", zorder=4)

    # Draw edges cleanly between anchors/borders
    for e in edges:
        src = verts.get(e["src"])
        tgt = verts.get(e["tgt"])
        if not src or not tgt:
            continue
        st = e["style"]
        col = st.get("strokeColor", "#333333")
        lw = float(st.get("strokeWidth", 1.8))
        ls = "--" if st.get("dashed") == "1" else "-"
        both = st.get("startArrow") == "classic"
        lbl_size = float(st.get("fontSize", 10)) * 0.76

        scx, scy = src["x"] + src["w"] / 2, src["y"] + src["h"] / 2
        tcx, tcy = tgt["x"] + tgt["w"] / 2, tgt["y"] + tgt["h"] / 2

        p1_explicit = anchor_point(src, "exitX", "exitY", st)
        p2_explicit = anchor_point(tgt, "entryX", "entryY", st)

        if e["pts"]:
            start = p1_explicit if p1_explicit else (scx, src["y"] + src["h"])
            end = p2_explicit if p2_explicit else (tcx, tgt["y"])
            all_pts = [start] + e["pts"] + [end]
            xs = [p[0] for p in all_pts]
            ys = [p[1] for p in all_pts]
            ax.plot(xs[:-1], ys[:-1], color=col, linewidth=lw, linestyle=ls, zorder=3)
            arr = FancyArrowPatch(all_pts[-2], all_pts[-1], arrowstyle="-|>", mutation_scale=12, color=col, linewidth=lw, linestyle=ls, zorder=3)
            ax.add_patch(arr)
            if e["val"]:
                lbl = strip_html(e["val"])[0][0]
                # Place label on the midpoint of the longest segment
                best_seg = max(
                    range(len(all_pts) - 1),
                    key=lambda i: abs(all_pts[i + 1][0] - all_pts[i][0]) + abs(all_pts[i + 1][1] - all_pts[i][1]),
                )
                a, b = all_pts[best_seg], all_pts[best_seg + 1]
                mx, my = (a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0
                if abs(b[0] - a[0]) >= abs(b[1] - a[1]):
                    my -= 9
                ax.text(mx, my, lbl, ha="center", va="center", fontsize=lbl_size, color=col, fontweight="bold",
                        family="Trebuchet MS",
                        bbox=dict(boxstyle="round,pad=0.18", facecolor="white", edgecolor="none", alpha=0.92), zorder=5)
            continue

        if p1_explicit and p2_explicit:
            p1, p2 = p1_explicit, p2_explicit
        else:
            dx, dy = tcx - scx, tcy - scy
            if abs(dx) >= abs(dy):
                if dx >= 0:
                    p1 = p1_explicit or (src["x"] + src["w"], scy)
                    p2 = p2_explicit or (tgt["x"], tcy)
                else:
                    p1 = p1_explicit or (src["x"], scy)
                    p2 = p2_explicit or (tgt["x"] + tgt["w"], tcy)
            else:
                if dy >= 0:
                    p1 = p1_explicit or (scx, src["y"] + src["h"])
                    p2 = p2_explicit or (tcx, tgt["y"])
                else:
                    p1 = p1_explicit or (scx, src["y"])
                    p2 = p2_explicit or (tcx, tgt["y"] + tgt["h"])

        arrowstyle = "<|-|>" if both else "-|>"
        arr = FancyArrowPatch(p1, p2, arrowstyle=arrowstyle, mutation_scale=12, color=col, linewidth=lw, linestyle=ls, zorder=3)
        ax.add_patch(arr)
        if e["val"]:
            lbl = strip_html(e["val"])[0][0]
            horiz = abs(p2[0] - p1[0]) >= abs(p2[1] - p1[1])
            mx = (p1[0] + p2[0]) / 2.0
            my = (p1[1] + p2[1]) / 2.0 - (11 if horiz else 0)
            ax.text(mx, my, lbl, ha="center", va="center", fontsize=lbl_size, color=col, fontweight="bold",
                    family="Trebuchet MS",
                    bbox=dict(boxstyle="round,pad=0.16", facecolor="white", edgecolor="none", alpha=0.92), zorder=5)

    plt.subplots_adjust(left=0, right=1, top=1, bottom=0)
    plt.savefig(png_path, dpi=240, bbox_inches="tight", pad_inches=0.06)
    plt.close(fig)
    print(f"Rendered {drawio_path.name} -> {png_path.name}")


def main():
    for path in sorted(DIAG_DIR.glob("*.drawio")):
        ET.parse(path)
        render_one(path, path.with_suffix(".png"))


if __name__ == "__main__":
    main()
