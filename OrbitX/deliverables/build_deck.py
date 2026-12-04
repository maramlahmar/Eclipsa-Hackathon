"""Build the VIGIFEU DZ demo deck from verified engine outputs.

The deck is intentionally document/engine based: the frontend is being
redesigned, so no current UI screenshots are used. All figures are generated
from the repository's own P01-P06 outputs and the implemented services.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt
from pptx.oxml.ns import qn
from pptx.oxml.xmlchemy import OxmlElement

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "deliverables" / "assets" / "generated"
OUT = ROOT / "deliverables" / "VIGIFEU_DZ_Demo.pptx"
FACTS = json.loads((ASSETS / "facts.json").read_text(encoding="utf-8"))

# Palette
BG = RGBColor(0x0B, 0x12, 0x20)
BG_DEEP = RGBColor(0x07, 0x0D, 0x16)
PANEL = RGBColor(0x11, 0x1E, 0x2D)
PANEL2 = RGBColor(0x16, 0x26, 0x3A)
PANEL3 = RGBColor(0x0F, 0x1A, 0x28)
BORDER = RGBColor(0x25, 0x38, 0x4D)
TEXT = RGBColor(0xED, 0xF4, 0xFB)
MUTED = RGBColor(0x8A, 0x9B, 0xAD)
MUTED2 = RGBColor(0x64, 0x78, 0x8C)
CYAN = RGBColor(0x36, 0xC5, 0xD9)
ORANGE = RGBColor(0xFF, 0x87, 0x33)
RED = RGBColor(0xEF, 0x5B, 0x5A)
GREEN = RGBColor(0x36, 0xC9, 0x8F)
YELLOW = RGBColor(0xF2, 0xB3, 0x42)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

FONT = "Segoe UI"
MONO = "Consolas"

W = 13.333
H = 7.5

# Fact shortcuts
EVENT = FACTS["event_id"]
CTX = FACTS["context"]
PRI = FACTS["priority"]
SCORES = FACTS["scores"]
P02 = FACTS["p02"]
P03 = FACTS["p03"]
P04 = FACTS["p04"]
P04_SCAN = FACTS["p04_with_scan"]
P05 = FACTS["p05"]
P05_LARGE = FACTS["p05_large"]
P04_LARGE = FACTS["p04_large"]
P06 = FACTS["p06"]

TARF = next(e for e in P04["depots_evaluated"] if e["depot_id"] == "DEPOT-TARF")
TIZI = next(e for e in P04["depots_evaluated"] if e["depot_id"] == "DEPOT-TIZI")
TARF_SCAN = next(e for e in P04_SCAN["depots_evaluated"] if e["depot_id"] == "DEPOT-TARF")
TARF_LARGE = next(e for e in P04_LARGE["depots_evaluated"] if e["depot_id"] == "DEPOT-TARF")

WEATHER = P02["weather"]
FORECASTS = P02["forecast"]["forecasts"]
ETI = P02["eti"]


def fmt(value: float, digits: int = 1) -> str:
    return f"{value:,.{digits}f}"


def add_slide(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = BG
    return slide


def add_text(
    slide,
    text: str,
    x: float,
    y: float,
    w: float,
    h: float,
    size: float = 12,
    color: RGBColor = TEXT,
    bold: bool = False,
    font: str = FONT,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    anchor: MSO_ANCHOR = MSO_ANCHOR.TOP,
    italic: bool = False,
    line_spacing: float | None = None,
    space_after: float = 0,
):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    lines = str(text).split("\n")
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = line
        p.alignment = align
        if line_spacing is not None:
            p.line_spacing = line_spacing
        if space_after:
            p.space_after = Pt(space_after)
        for run in p.runs:
            run.font.name = font
            run.font.size = Pt(size)
            run.font.bold = bold
            run.font.italic = italic
            run.font.color.rgb = color
    return box


def add_rich_text(
    slide,
    parts: Iterable[tuple[str, bool, RGBColor]],
    x: float,
    y: float,
    w: float,
    h: float,
    size: float = 10,
    font: str = FONT,
    align: PP_ALIGN = PP_ALIGN.LEFT,
):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    p = tf.paragraphs[0]
    p.alignment = align
    for text, bold, color in parts:
        run = p.add_run()
        run.text = text
        run.font.name = font
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.color.rgb = color
    return box


def add_rect(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    fill: RGBColor,
    line: RGBColor | None = BORDER,
    radius: float = 0.08,
    line_width: float = 0.75,
):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
    shape = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    if line is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line
        shape.line.width = Pt(line_width)
    shape.shadow.inherit = False
    if radius:
        try:
            shape.adjustments[0] = radius
        except Exception:
            pass
    return shape


def add_line(slide, x1, y1, x2, y2, color=BORDER, width=1.0, dash=None):
    line = slide.shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2)
    )
    line.line.color.rgb = color
    line.line.width = Pt(width)
    if dash is not None:
        line.line.dash_style = dash
    return line


def add_picture_fit(slide, path: Path, x: float, y: float, w: float, h: float):
    iw, ih = Image.open(path).size
    scale = min(w / iw, h / ih)
    nw, nh = iw * scale, ih * scale
    nx = x + (w - nw) / 2
    ny = y + (h - nh) / 2
    return slide.shapes.add_picture(str(path), Inches(nx), Inches(ny), Inches(nw), Inches(nh))


def add_tag(slide, x, y, text, color=CYAN, fill=None, width=None):
    fill = fill or PANEL2
    width = width or max(0.8, len(text) * 0.072)
    add_rect(slide, x, y, width, 0.26, fill, color, radius=0.2, line_width=0.6)
    add_text(slide, text.upper(), x + 0.06, y + 0.04, width - 0.12, 0.18, size=7, color=color, bold=True, align=PP_ALIGN.CENTER)


def add_header(slide, eyebrow, title, subtitle, num, title_size=24):
    add_text(slide, eyebrow.upper(), 0.62, 0.36, 10.5, 0.24, size=8.5, color=CYAN, bold=True)
    add_text(slide, title, 0.62, 0.62, 12.0, 0.55, size=title_size, color=TEXT, bold=True)
    add_text(slide, subtitle, 0.62, 1.20, 12.0, 0.38, size=10.5, color=MUTED)
    add_line(slide, 0.62, 1.62, 2.15, 1.62, ORANGE, 2.0)
    add_footer(slide, num)


def add_footer(slide, num):
    add_line(slide, 0.62, 7.08, 12.71, 7.08, BORDER, 0.6)
    add_text(slide, "VIGIFEU DZ · evidence-first wildfire intelligence · prototype, not for operational use", 0.62, 7.16, 9.5, 0.2, size=7, color=MUTED2)
    add_text(slide, f"{num:02d} / 19", 11.85, 7.16, 0.85, 0.2, size=7, color=MUTED2, align=PP_ALIGN.RIGHT)


def add_metric(slide, x, y, w, h, value, label, note="", accent=CYAN, value_size=22):
    add_rect(slide, x, y, w, h, PANEL, BORDER, radius=0.08)
    add_rect(slide, x, y, 0.05, h, accent, None, radius=0)
    add_text(slide, value, x + 0.16, y + 0.10, w - 0.26, 0.42, size=value_size, color=accent, bold=True)
    add_text(slide, label, x + 0.16, y + 0.53, w - 0.26, 0.22, size=8, color=TEXT, bold=True)
    if note:
        add_text(slide, note, x + 0.16, y + 0.76, w - 0.26, h - 0.8, size=7, color=MUTED)


def add_card(slide, x, y, w, h, title, body, accent=CYAN, title_size=9.5, body_size=8.2):
    add_rect(slide, x, y, w, h, PANEL, BORDER, radius=0.08)
    add_rect(slide, x, y, 0.05, h, accent, None, radius=0)
    add_text(slide, title, x + 0.16, y + 0.10, w - 0.28, 0.22, size=title_size, color=TEXT, bold=True)
    add_text(slide, body, x + 0.16, y + 0.36, w - 0.28, h - 0.42, size=body_size, color=MUTED, line_spacing=1.08)


def add_module(slide, x, y, w, h, code, name, desc, color):
    add_rect(slide, x, y, w, h, PANEL, BORDER, radius=0.08)
    add_text(slide, code, x + 0.12, y + 0.08, 0.55, 0.2, size=8, color=color, bold=True)
    add_text(slide, name, x + 0.12, y + 0.28, w - 0.24, 0.22, size=9, color=TEXT, bold=True)
    add_text(slide, desc, x + 0.12, y + 0.53, w - 0.24, h - 0.58, size=6.9, color=MUTED, line_spacing=1.05)


def add_arrow(slide, x, y, color=CYAN, w=0.22, h=0.18):
    shape = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    shape.line.fill.background()
    shape.shadow.inherit = False
    return shape


def set_cell_border(cell, color=BORDER, width=0.5):
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    for tag in ("a:lnL", "a:lnR", "a:lnT", "a:lnB"):
        ln = tcPr.find(qn(tag))
        if ln is None:
            ln = OxmlElement(tag)
            tcPr.append(ln)
        ln.set("w", str(int(width * 12700)))
        ln.set("cap", "flat")
        ln.set("cmpd", "sng")
        ln.set("algn", "ctr")
        for child in list(ln):
            ln.remove(child)
        solidFill = OxmlElement("a:solidFill")
        srgbClr = OxmlElement("a:srgbClr")
        srgbClr.set("val", str(color))
        solidFill.append(srgbClr)
        ln.append(solidFill)


def add_table(
    slide,
    x,
    y,
    w,
    h,
    data,
    col_widths=None,
    font_size=8.0,
    header_size=7.8,
    row_height=0.3,
    header_fill=PANEL2,
    body_fill=PANEL3,
    alt_fill=PANEL,
    header_color=MUTED,
    text_color=TEXT,
    bold_first_col=False,
):
    rows, cols = len(data), len(data[0])
    table_shape = slide.shapes.add_table(rows, cols, Inches(x), Inches(y), Inches(w), Inches(h))
    table = table_shape.table
    table.first_row = True
    table.horz_banding = False
    if col_widths:
        total = sum(col_widths)
        for i, cw in enumerate(col_widths):
            table.columns[i].width = Inches(w * cw / total)
    for r in range(rows):
        table.rows[r].height = Inches(row_height)
        for c in range(cols):
            cell = table.cell(r, c)
            cell.text = str(data[r][c])
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = Inches(0.06)
            cell.margin_right = Inches(0.06)
            cell.margin_top = Inches(0.01)
            cell.margin_bottom = Inches(0.01)
            cell.fill.solid()
            if r == 0:
                cell.fill.fore_color.rgb = header_fill
            else:
                cell.fill.fore_color.rgb = alt_fill if r % 2 == 0 else body_fill
            set_cell_border(cell, BORDER, 0.45)
            p = cell.text_frame.paragraphs[0]
            p.font.name = FONT
            p.font.size = Pt(header_size if r == 0 else font_size)
            p.font.bold = (r == 0) or (bold_first_col and c == 0)
            p.font.color.rgb = header_color if r == 0 else text_color
            p.alignment = PP_ALIGN.LEFT if c == 0 else PP_ALIGN.CENTER
    return table


def add_notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


# ---------------------------------------------------------------------------
# Slides
# ---------------------------------------------------------------------------


def slide_cover(prs):
    s = add_slide(prs)
    s.shapes.add_picture(str(ASSETS / "cover_background.png"), 0, 0, width=Inches(W), height=Inches(H))
    # logo
    s.shapes.add_picture(str(ASSETS / "vigifeu_logo_transparent.png"), Inches(0.72), Inches(0.55), width=Inches(2.35))
    add_tag(s, 10.55, 0.62, "HACKATHON DEMO · 2026", CYAN, PANEL2, width=2.15)
    add_line(s, 0.9, 2.28, 2.4, 2.28, ORANGE, 2.5)
    add_text(s, "From thermal anomaly\nto safe reconnaissance", 0.9, 2.48, 9.4, 1.45, size=38, color=WHITE, bold=True, line_spacing=0.95)
    add_text(s, "VIGIFEU DZ — an evidence-first wildfire intelligence and UAV decision-support prototype", 0.9, 4.05, 9.2, 0.7, size=14, color=MUTED)
    add_text(s, "P01 FireFingerprint  →  P02 FireFuture  →  P03 AlertBrain  →  P04 DroneGuardian  →  P05 SmartSweep  →  P06 Mission Autopilot", 0.9, 5.55, 11.6, 0.3, size=8.5, color=CYAN, bold=True)
    add_text(s, "Built from the project’s verified engine outputs. Scenario replay; no live satellite feed, no real flight authorization.", 0.9, 5.95, 9.8, 0.5, size=8, color=MUTED2)
    add_tag(s, 0.9, 6.55, "PROTOTYPE · NOT A FLIGHT AUTHORIZATION", ORANGE, PANEL2, width=3.6)
    add_notes(s, "Cover. Open with the chain, not the technology: a thermal anomaly is not a fire; the prototype turns it into an investigation, a forecast, an alert, and a safe-or-not UAV decision. State clearly that this is a scenario replay built from verified engine outputs, not a live operational system. The frontend is being redesigned, so the deck is document/engine based.")


def slide_problem(prs):
    s = add_slide(prs)
    add_header(s, "01 · The problem", "The response chain is fragmented", "Detection, investigation, forecast, alert, and UAV tasking are separate decisions.", 2)

    steps = [
        ("01", "DETECT", "A thermal anomaly is a pixel, not a confirmed fire."),
        ("02", "INVESTIGATE", "Four hypotheses compete: wildfire, agriculture, industry, isolated anomaly."),
        ("03", "FORECAST", "Wind, slope, and dryness create a scenario with uncertainty."),
        ("04", "ALERT", "Who is threatened, how soon, and with what evidence?"),
        ("05", "TASK", "Can a UAV safely look, and is the mission authorized?"),
    ]
    y = 1.88
    for i, (num, title, body) in enumerate(steps):
        add_rect(s, 0.62, y, 7.0, 0.78, PANEL, BORDER, radius=0.06)
        add_text(s, num, 0.78, y + 0.18, 0.5, 0.35, size=15, color=ORANGE, bold=True, font=MONO)
        add_text(s, title, 1.35, y + 0.12, 1.35, 0.22, size=8.5, color=CYAN, bold=True)
        add_text(s, body, 2.7, y + 0.12, 4.75, 0.55, size=8.6, color=MUTED)
        if i < len(steps) - 1:
            add_line(s, 1.03, y + 0.78, 1.03, y + 0.98, BORDER, 1.0)
        y += 0.98

    add_card(s, 7.95, 1.88, 4.75, 1.55, "OPERATOR QUESTIONS", "• Is the detection real?\n• Where will it go in 1 / 3 / 6 hours?\n• Which forest, village, or hospital is threatened?\n• Can a UAV reach it and return safely?", CYAN, 9.5, 8.4)
    add_card(s, 7.95, 3.60, 4.75, 1.35, "WHAT THE PROTOTYPE CHANGES", "• Evidence ledger, not a single opaque score.\n• Explicit uncertainty: candidate, scenario, horizon.\n• Safety gates before any tasking recommendation.", ORANGE, 9.5, 8.4)
    add_metric(s, 7.95, 5.12, 1.45, 1.35, "15k", "thermal observations", "organizer archive", CYAN, 20)
    add_metric(s, 9.55, 5.12, 1.45, 1.35, "07", "candidate events", "after P01", ORANGE, 20)
    add_metric(s, 11.15, 5.12, 1.55, 1.35, "04", "hypotheses", "per event", GREEN, 20)
    add_notes(s, "The problem is not a missing model; it is a broken decision chain. A satellite detection is not a confirmed fire. P01 produces candidate events, not incidents. P02 produces scenarios, not exact perimeters. P03 turns change into alerts. P04 answers whether a UAV can safely fly. Each step must carry its uncertainty forward. The 15k/7/4 numbers come from the P01 pipeline: 15,000 canonical observations, 7 temporal events, 4 hypotheses per event.")


def slide_architecture(prs):
    s = add_slide(prs)
    add_header(s, "02 · The solution", "One chain, six modules, explicit interfaces", "The intelligence is implemented; the live wiring is the next step.", 3)

    # data sources
    add_text(s, "DATA SOURCES", 0.62, 1.78, 2.0, 0.2, size=7.5, color=MUTED2, bold=True)
    sources = [
        ("NASA FIRMS", "thermal archive"),
        ("NASA EONET", "curated context"),
        ("OSM / Geofabrik", "forests, landuse"),
        ("Wind / terrain", "organizer grid"),
        ("Geofences / depots", "organizer files"),
    ]
    x = 0.62
    for name, sub in sources:
        add_rect(s, x, 2.02, 2.25, 0.72, PANEL3, BORDER, radius=0.06)
        add_text(s, name, x + 0.12, 2.10, 2.0, 0.2, size=7.6, color=TEXT, bold=True)
        add_text(s, sub, x + 0.12, 2.32, 2.0, 0.2, size=6.8, color=MUTED)
        x += 2.45

    # modules
    modules = [
        ("P01", "FireFingerprint", "DBSCAN + temporal\npersistence + hypotheses", CYAN),
        ("P02", "FireFuture", "wind-driven spread\n+ geofence + ETI", ORANGE),
        ("P03", "AlertBrain", "triggers + evidence\n+ dedupe", YELLOW),
        ("P04", "DroneGuardian", "wind + energy +\nGO/NO_GO certificate", GREEN),
        ("P05", "SmartSweep", "boustrophedon\ncoverage route", CYAN),
        ("P06", "Mission Autopilot", "material change +\nhard safety invariants", RED),
    ]
    x = 0.62
    for i, (code, name, desc, color) in enumerate(modules):
        add_module(s, x, 3.12, 1.92, 1.28, code, name, desc, color)
        if i < len(modules) - 1:
            add_arrow(s, x + 1.94, 3.66, color, 0.18, 0.16)
        x += 2.12

    # bottom layer
    add_rect(s, 0.62, 4.72, 12.1, 0.62, PANEL, BORDER, radius=0.06)
    add_text(s, "FASTAPI", 0.82, 4.86, 1.1, 0.2, size=8.5, color=CYAN, bold=True)
    add_text(s, "P04 / P05 / P06 endpoints are live · P01 / P02 / P03 routes are contract-shaped mocks", 1.85, 4.86, 7.8, 0.2, size=8.2, color=TEXT)
    add_tag(s, 11.15, 4.86, "232 TESTS PASSED", GREEN, PANEL3, width=1.45)

    # status table
    add_text(s, "STATUS AT A GLANCE", 0.62, 5.55, 2.4, 0.2, size=7.5, color=MUTED2, bold=True)
    data = [
        ["Layer", "What exists", "What is missing"],
        ["P01", "Pipeline, outputs, 79 tests", "API route is a mock"],
        ["P02 / P03", "Services, outputs, tests", "API routes are mocks"],
        ["P04 / P05 / P06", "Services + live endpoints", "No live telemetry / dispatch"],
        ["Frontend", "Scenario replay, Leaflet map", "Being redesigned; not wired live"],
    ]
    add_table(s, 0.62, 5.78, 12.1, 1.12, data, [1.5, 4.2, 4.2], font_size=7.3, header_size=7.2, row_height=0.22)
    add_notes(s, "This is the honest architecture slide. The engines are implemented and tested. P04, P05, and P06 have live FastAPI endpoints. P01, P02, and P03 are implemented as services/scripts but their API routes are still contract-shaped mocks. The frontend is a scenario replay and is being redesigned. The deck is therefore based on engine outputs, not UI screenshots. 232 tests pass across the backend, fire, EONET, weather, and Geofabrik suites; the ERA5 suite is blocked by a missing xarray dependency.")


def slide_p01_clustering(prs):
    s = add_slide(prs)
    add_header(s, "03 · P01 FireFingerprint", "15,000 thermal observations become 7 candidate events", "Haversine DBSCAN + temporal persistence; clusters are candidates, not confirmed fires.", 4)

    # pipeline
    add_text(s, "PIPELINE", 0.62, 1.78, 2.0, 0.2, size=7.5, color=MUTED2, bold=True)
    steps = [
        ("NORMALIZE", "validate FIRMS\nfields and duplicates"),
        ("DBSCAN", "eps 5 km\nmin_samples 3\n6 h window"),
        ("PERSIST", "associate nodes\ntemporally"),
        ("HYPOTHESES", "H1 wildfire\nH2 agriculture\nH3 industry\nH4 isolated"),
        ("SCORE", "evidence ledger\n+ priority"),
    ]
    x = 0.62
    for i, (title, body) in enumerate(steps):
        add_rect(s, x, 2.02, 2.25, 1.0, PANEL, BORDER, radius=0.06)
        add_text(s, title, x + 0.12, 2.10, 2.0, 0.2, size=7.5, color=CYAN, bold=True)
        add_text(s, body, x + 0.12, 2.34, 2.0, 0.6, size=7.0, color=MUTED, line_spacing=1.0)
        if i < len(steps) - 1:
            add_arrow(s, x + 2.27, 2.42, CYAN, 0.16, 0.16)
        x += 2.44

    # parameters
    add_text(s, "SELECTED CONFIGURATION", 0.62, 3.28, 3.2, 0.2, size=7.5, color=MUTED2, bold=True)
    params = [
        ["Parameter", "Value", "Why it matters"],
        ["DBSCAN eps", "5 km", "spatial tolerance"],
        ["min_samples", "3", "rejects isolated pixels"],
        ["Temporal window", "6 h", "same overpass cluster"],
        ["Max association gap", "48 h", "links events across days"],
        ["Max centroid distance", "15 km", "same candidate event"],
        ["Max footprint gap", "8 km", "split/merge tolerance"],
        ["Confirmed gap", "12 h", "persistence rule"],
        ["Expansion tolerance", "1 km²", "change detection"],
    ]
    add_table(s, 0.62, 3.52, 5.6, 2.55, params, [1.8, 1.0, 2.4], font_size=7.2, header_size=7.0, row_height=0.25)

    # output metrics
    add_metric(s, 6.55, 3.52, 1.85, 1.05, "15,000", "canonical observations", "eligible input", CYAN, 18)
    add_metric(s, 8.55, 3.52, 1.85, 1.05, "11,997", "assigned observations", "traceable to events", GREEN, 18)
    add_metric(s, 10.55, 3.52, 1.85, 1.05, "3,003", "noise observations", "kept, not discarded", MUTED, 18)
    add_metric(s, 6.55, 4.75, 1.85, 1.05, "07", "temporal events", "candidate incidents", ORANGE, 18)
    add_metric(s, 8.55, 4.75, 1.85, 1.05, "28", "hypothesis assessments", "4 per event", YELLOW, 18)
    add_metric(s, 10.55, 4.75, 1.85, 1.05, "247", "evidence ledger rows", "including missing", CYAN, 18)

    add_card(s, 6.55, 6.0, 5.85, 0.72, "WHY NOT A SUPERVISED MODEL?", "No labelled wildfire ground truth in the organizer data; an explainable, auditable rule set is safer for a first prototype.", ORANGE, 8.5, 7.2)
    add_notes(s, "P01 is not a fire classifier. It is a candidate-event generator with four competing hypotheses. The selected DBSCAN configuration is eps=5 km, min_samples=3, 6-hour window. The sensitivity experiment tested the parameter grid; the final choice is a trade-off between missing sparse events and creating noise clusters. Temporal persistence then links cluster nodes across windows with a 48-hour gap, 15 km centroid distance, 8 km footprint gap, 12-hour confirmed gap, and 1 km² expansion tolerance. The outputs are 7 events, 11,997 assigned observations, 3,003 noise observations, 28 assessments, and 247 ledger rows. The 3,003 noise observations are retained, not discarded.")


def slide_p01_evidence(prs):
    s = add_slide(prs)
    add_header(s, "04 · P01 evidence", "Every hypothesis carries evidence, contradictions, and a stated uncertainty", f"{EVENT} · El Kala · {fmt(float(CTX['observation_count']),0)} observations · {CTX['cluster_node_count']} temporal nodes", 5)

    add_picture_fit(s, ASSETS / "p01_hypotheses.png", 0.55, 1.78, 7.55, 3.45)

    add_card(s, 8.35, 1.78, 4.35, 1.35, "CONTEXT AT THE EVENT", f"• {CTX['nearby_forest_feature_count']} mapped forest features; nearest {fmt(float(CTX['nearest_forest_distance_km']),1)} km\n• {CTX['nearby_mapped_settlement_count']} mapped settlements\n• {CTX['footprint_expansion_windows']} expansion / {CTX['footprint_contraction_windows']} contraction / {CTX['footprint_stable_windows']} stable windows\n• {CTX['missing_frp_count']} missing FRP values; 0 negative", GREEN, 9.0, 7.8)
    add_card(s, 8.35, 3.28, 4.35, 1.05, "SCORE IS NOT PROBABILITY", "The 0–100 scale is heuristic evidence points. It is not calibrated confidence, not fire severity, and not a prediction.", ORANGE, 9.0, 7.8)
    add_card(s, 8.35, 4.48, 4.35, 0.95, "PRIORITY IS NOT SEVERITY", f"Priority {PRI['priority_score_0_100']} · {PRI['priority_category']}\nHuman investigation information priority, not fire severity.", YELLOW, 9.0, 7.8)
    add_card(s, 0.62, 5.55, 12.08, 1.15, "READ THIS EVENT CORRECTLY", "P01 says: investigate. H1 wildfire is supported by evidence (39.5), but H2/H3 remain plausible (25.5) and H4 is contradicted (0.0). The low information priority reflects missing context, not a judgment that the event is harmless. P02 and P03 add threat urgency.", CYAN, 8.8, 7.6)
    add_notes(s, "This is the key P01 slide. Event P01-TEMP-00006 has 2,800 observations across 12 temporal nodes. H1 wildfire is SUPPORTED_BY_EVIDENCE at 39.5; H2 agricultural and H3 industrial are WEAK_EVIDENCE at 25.5; H4 isolated is CONTRADICTED at 0.0. The priority score is 22.61 LOW. That is an information priority for human review, not fire severity. The event has 3 nearby forest features, nearest 0 km, and 3 mapped settlements. The low priority is driven by missing context, footprint dynamics, and conditional FRP, not by a conclusion that the event is benign. This is exactly why P02/P03 matter: they add threat and urgency.")


def slide_p02(prs):
    s = add_slide(prs)
    add_header(s, "05 · P02 FireFuture", "P02 projects a wind-driven scenario and states uncertainty as a horizon", "Illustrative spread model; coefficients are provisional and not calibrated against observed fires.", 6)

    add_picture_fit(s, ASSETS / "p02_forecast_map.png", 0.5, 1.75, 7.35, 4.7)

    add_card(s, 8.1, 1.78, 4.6, 1.35, "SPREAD RATE", "rate = 0.10\n  + 0.015 · wind\n  + 0.005 · slope\n  + 0.25 · dryness\ncap 5.0 km/h", ORANGE, 9.2, 8.0)
    add_card(s, 8.1, 3.28, 4.6, 1.05, "INPUTS MATCHED", f"WIND-49 · {fmt(WEATHER['wind_speed_kmh'])} km/h from {fmt(WEATHER['wind_bearing_deg'],0)}°\nslope {fmt(WEATHER['terrain_slope_deg'])}° · dryness {fmt(WEATHER['fuel_dryness_index'],2)}", CYAN, 9.2, 8.0)
    add_card(s, 8.1, 4.48, 4.6, 1.05, "EFFECTIVE RATE", f"{fmt(FORECASTS[0]['estimated_scenario_rate_kmh'],4)} km/h\ninitial radius 250 m · crosswind ratio 0.35", GREEN, 9.2, 8.0)
    add_card(s, 8.1, 5.68, 4.6, 0.95, "THREAT + ETI", f"GF-03 intersects at 1 / 3 / 6 h\nETI ({ETI['eti_hours_min']}, {ETI['eti_hours_max']}] h — a coarse horizon, not an exact arrival time.", RED, 9.2, 7.6)

    add_text(s, "FOOTPRINT AREA", 0.62, 6.55, 1.4, 0.2, size=7, color=MUTED2, bold=True)
    add_text(s, f"1 h  {fmt(FORECASTS[0]['scenario_area_km2'],2)} km²   ·   3 h  {fmt(FORECASTS[1]['scenario_area_km2'],2)} km²   ·   6 h  {fmt(FORECASTS[2]['scenario_area_km2'],2)} km²", 1.85, 6.52, 5.9, 0.25, size=8.6, color=TEXT, bold=True)
    add_notes(s, "P02 is a scenario generator, not a calibrated fire-spread model. The coefficients are provisional. The formula is base 0.10 km/h plus 0.015 times wind speed, 0.005 times slope, and 0.25 times the fuel dryness index, capped at 5 km/h. For event P01-TEMP-00006, the matched organizer grid record WIND-49 gives 37.4 km/h from 227 degrees, slope 16.4 degrees, and dryness 0.95. The effective rate is 0.9805 km/h. The 1/3/6-hour footprints are 2.29, 12.83, and 44.48 km². GF-03 El Kala Biosphere intersects at all three horizons. ETI is the bounded interval (0,1] hours, because the first intersecting horizon is 1 hour; it is not an exact arrival time.")


def slide_p03(prs):
    s = add_slide(prs)
    add_header(s, "06 · P03 AlertBrain", "P03 converts change into auditable alerts", "Trigger + evidence + prior state + dedupe; prototype thresholds, not calibrated operational thresholds.", 7)

    data = [
        ["Trigger", "Rule / threshold", "Event P01-TEMP-00006"],
        ["NEW", "first candidate state", "NEW · HIGH"],
        ["ESCALATION", "severity increase or FRP +25%", "HIGH (demo prior 40 MW)"],
        ["EXPANSION", "footprint +20%", "HIGH (demo prior 10 km²)"],
        ["THREAT", "new geofence intersection", "HIGH · GF-03"],
        ["URGENT", "ETI ≤ 1 h", "CRITICAL · (0,1] h"],
    ]
    add_table(s, 0.62, 1.82, 6.2, 2.35, data, [1.25, 2.55, 2.4], font_size=7.4, header_size=7.2, row_height=0.36)

    add_card(s, 0.62, 4.38, 6.2, 1.0, "DEDUPLICATION + STATE", "SHA-256 fingerprint excludes alert IDs and timestamps.\nSQLite state stores prior incident state and alert history.", CYAN, 9.2, 7.8)
    add_card(s, 0.62, 5.52, 6.2, 1.05, "WHY THIS MATTERS", "The same condition does not create a new alert storm. Every alert is reproducible from its trigger, evidence, and prior state.", GREEN, 9.2, 7.8)

    # alert cards
    alerts = P03["first_update"]
    y = 1.82
    colors = {"NEW": CYAN, "THREAT": ORANGE, "URGENT": RED}
    for alert in alerts:
        trigger = alert["trigger"]
        color = colors.get(trigger, YELLOW)
        add_rect(s, 7.15, y, 5.55, 1.2, PANEL, BORDER, radius=0.06)
        add_rect(s, 7.15, y, 0.06, 1.2, color, None, radius=0)
        add_text(s, f"{trigger} · {alert['severity']}", 7.32, y + 0.10, 3.0, 0.22, size=9.2, color=color, bold=True)
        add_text(s, alert["explanation"], 7.32, y + 0.35, 5.15, 0.35, size=7.4, color=TEXT)
        add_text(s, "Evidence: " + " ".join(alert["evidence"]), 7.32, y + 0.72, 5.15, 0.4, size=6.9, color=MUTED)
        y += 1.32

    add_card(s, 7.15, 5.85, 5.55, 0.75, "SEVERITY INPUT IS A DEMO PARAMETER", "HIGH is supplied because GF-03 is a HIGH-priority geofence. P01 priority remains LOW (22.61). The URGENT severity is rule-based.", YELLOW, 8.5, 7.0)
    add_notes(s, "P03 has five trigger types: NEW, ESCALATION, EXPANSION, THREAT, and URGENT. The default thresholds are FRP increase 25 percent, footprint expansion 20 percent, and urgent ETI 1 hour. These are prototype thresholds, not calibrated operational thresholds. For event P01-TEMP-00006, the first update produces NEW HIGH, THREAT HIGH for GF-03, and URGENT CRITICAL because the ETI upper bound is 1 hour. With an illustrative prior state of 40 MW, 10 km², and no threatened zones, it also produces ESCALATION HIGH and EXPANSION HIGH. The severity HIGH is a demo input because GF-03 is a HIGH-priority geofence; it is not derived from the P01 priority, which remains 22.61 LOW. Dedupe uses a SHA-256 fingerprint over alert meaning, excluding IDs and timestamps.")


def slide_dispatch(prs):
    s = add_slide(prs)
    add_header(s, "07 · Operational rationale", "Satellite detection is not ground truth; a drone adds eyes, not authority", "Operational reconnaissance need is separate from P04 technical feasibility.", 8)

    add_card(s, 0.62, 1.82, 5.9, 1.95, "WHY DISPATCH A RECONNAISSANCE UAV?", "• Visual confirmation of smoke, flame front, and access.\n• Local wind and spot-fire evidence that a coarse grid cannot resolve.\n• Verify whether the projected footprint actually threatens GF-03.\n• Give the incident commander a ground-truth picture before committing resources.", CYAN, 10, 8.6)
    add_card(s, 0.62, 3.92, 5.9, 1.55, "WHAT P04 ANSWERS", "• Can the aircraft reach the target and return?\n• Is wind within the profile and crosswind assumption?\n• Is energy and the 20% return reserve satisfied?\n• Which supplied depot is feasible?", GREEN, 10, 8.6)

    add_card(s, 6.85, 1.82, 5.85, 1.35, "WHAT P04 DOES NOT ANSWER", "• Should we fly? That is an operational and political decision.\n• Is the depot authorized? Availability is unknown; authorization is not granted.\n• Is the airspace clear? No real airspace integration.", RED, 10, 8.2)
    add_card(s, 6.85, 3.32, 5.85, 1.25, "HUMAN-IN-THE-LOOP", "The output is a recommendation with a certificate, not a launch command. A human must review weather, depot status, route, permissions, and the operational need.", ORANGE, 10, 8.2)
    add_card(s, 6.85, 4.72, 5.85, 1.2, "WHY THIS SLIDE IS SEPARATE FROM P04", "The operational need justifies looking. P04 only says whether the look is technically feasible. Mixing the two would overclaim autonomy and understate authorization risk.", YELLOW, 10, 8.2)

    add_card(s, 0.62, 5.68, 12.1, 0.9, "THE TWO QUESTIONS", "Operational need: should we look? Yes — a pixel is not ground truth.   ·   Technical feasibility: can we look safely? P04 certificate, not authorization.", CYAN, 9.2, 8.0)
    add_tag(s, 0.62, 6.72, "NO AUTONOMOUS REAL-WORLD DISPATCH", RED, PANEL2, width=3.6)
    add_notes(s, "This slide separates two questions that are often conflated. The operational question is: do we need eyes on this event? The answer can be yes because a satellite pixel is not ground truth, local wind and spot fires matter, and the geofence threat needs verification. The P04 question is: can the Atlas-Recon-X1 reach the target and return within wind, energy, and reserve constraints? P04 does not authorize a flight. The depots are marked not authorized for real flight and availability is unknown. A human must review the certificate and the operational need. There is no autonomous real-world dispatch in this prototype.")


def slide_p04(prs):
    s = add_slide(prs)
    add_header(s, "08 · P04 DroneGuardian", "P04 issues a GO / CONDITIONAL / NO_GO certificate", "Wind, distance, energy, and reserve are explicit; the certificate is not a launch order.", 9)

    # constants
    constants = [
        ("55 min", "endurance", CYAN),
        ("65 km/h", "cruise airspeed", CYAN),
        ("450 m", "sensor swath", CYAN),
        ("42 km/h", "max safe wind", ORANGE),
        ("20%", "return reserve", GREEN),
        ("20 / 30", "crosswind assumption", YELLOW),
    ]
    x = 0.62
    for value, label, color in constants:
        add_metric(s, x, 1.80, 1.95, 0.95, value, label, "", color, 16)
        x += 2.07

    data = [
        ["Depot", "Distance", "Out / inspect / return", "Total", "Energy", "Remaining", "Decision"],
        ["DEPOT-TARF", "8.24 km", "4.95 / 12 / 16.41 min", "33.36 min", "60.66%", "39.34%", "GO"],
        ["DEPOT-TIZI", "387.97 km", "248.94 / 12 / 618.75 min", "879.69 min", "1599.43%", "-1499.43%", "NO_GO"],
    ]
    add_table(s, 0.62, 3.02, 12.1, 1.2, data, [1.5, 1.2, 3.1, 1.2, 1.2, 1.3, 1.0], font_size=7.2, header_size=7.0, row_height=0.38)

    add_card(s, 0.62, 4.48, 3.85, 1.55, "WIND TRIANGLE · EL TARF", f"Outbound: tailwind {fmt(TARF['outbound']['wind']['tailwind_kmh'])} km/h, crosswind {fmt(TARF['outbound']['wind']['crosswind_kmh'])} km/h.\nReturn: headwind {fmt(TARF['return_leg']['wind']['headwind_kmh'])} km/h, crosswind {fmt(TARF['return_leg']['wind']['crosswind_kmh'])} km/h.\nGround speed 99.88 km/h out; 30.14 km/h back.", CYAN, 9.0, 7.6)
    add_card(s, 4.65, 4.48, 3.85, 1.55, "WHY TIZI FAILS", f"Distance {fmt(TIZI['distance_km'],1)} km.\nOutbound crosswind {fmt(TIZI['outbound']['wind']['crosswind_kmh'])} km/h > 20 km/h assumption.\nEnergy {fmt(TIZI['total_energy_pct'],1)}% of the 55-min profile; reserve is negative.", RED, 9.0, 7.6)
    add_card(s, 8.68, 4.48, 4.05, 1.55, "CROSSWIND DISCREPANCY", "Backend default: 20 km/h.\nFrontend scenario slider: 30 km/h.\nThe PRD does not specify a certified crosswind limit. This is an assumption that must be resolved before field use.", YELLOW, 9.0, 7.6)

    add_card(s, 0.62, 6.18, 12.1, 0.62, "HUMAN REVIEW REQUIRED", "Model feasibility is not flight authorization. Depot availability is unknown; authorization is not granted for real flight.", ORANGE, 8.8, 7.4)
    add_notes(s, "P04 uses the organizer Atlas-Recon-X1 profile: 55 minutes endurance, 65 km/h cruise, 450 m sensor swath, 42 km/h maximum safe wind, and a 20 percent mandatory return reserve. For the El Kala event, DEPOT-TARF is 8.24 km away. With 37.4 km/h wind from 227 degrees, the outbound leg has a 34.9 km/h tailwind and 13.5 km/h crosswind; the return leg has a 34.9 km/h headwind and 13.5 km/h crosswind. Total time with 12 minutes inspection is 33.36 minutes, 60.66 percent energy, 39.34 percent remaining. That is GO. DEPOT-TIZI is 387.97 km away and fails on crosswind and energy. Note the crosswind assumption discrepancy: backend 20 km/h, frontend slider 30 km/h. The PRD has no certified crosswind limit. Do not claim a real launch; the certificate requires human review.")


def slide_p05(prs):
    s = add_slide(prs)
    add_header(s, "09 · P05 SmartSweep", "P05 plans a boustrophedon sweep with 360 m spacing", "S = W(1 − o) = 450 × (1 − 0.2) = 360 m; coverage is geometry, feasibility is energy.", 10)

    add_picture_fit(s, ASSETS / "p05_route_map.png", 0.5, 1.75, 7.25, 4.65)

    add_metric(s, 8.0, 1.82, 2.1, 1.05, "8.23 km²", "target polygon", "event-centered", CYAN, 18)
    add_metric(s, 10.25, 1.82, 2.1, 1.05, "100%", "polygon coverage", "geometry only", GREEN, 18)
    add_metric(s, 8.0, 3.02, 2.1, 1.05, "22.84 km", "route length", "boustrophedon", ORANGE, 18)
    add_metric(s, 10.25, 3.02, 2.1, 1.05, "21.08 min", "scan duration", "at 65 km/h", YELLOW, 18)

    data = [
        ["Target", "Scan", "P04 total", "Reserve", "Result"],
        ["8.23 km²", "21.08 min", "42.44 min", "22.83%", "GO"],
        ["9.42 km²", "25.20 min", "46.56 min", "15.34%", "NO_GO"],
    ]
    add_table(s, 8.0, 4.28, 4.35, 1.0, data, [1.0, 1.0, 1.0, 0.9, 0.8], font_size=7.2, header_size=7.0, row_height=0.3)

    add_card(s, 8.0, 5.45, 4.35, 1.05, "INTEGRATION CAVEAT", "P05 computes geometry and scan time; it does not enforce endurance. P04 must consume the scan duration. The 9.42 km² case fails the 20% reserve.", RED, 8.6, 7.2)
    add_card(s, 0.62, 6.55, 7.13, 0.42, "SCAN TIME + TRANSIT + RETURN = 42.44 MIN · 22.83% RESERVE · GO", "", GREEN, 8.2, 7.2)
    add_notes(s, "P05 uses a boustrophedon lawnmower path in a local UTM projection. The spacing formula is S equals W times 1 minus overlap. With a 450 m swath and 20 percent side overlap, spacing is 360 m. For the 8.23 km² event-centered polygon, the route is 22.84 km, scan time is 21.08 minutes, and polygon coverage is 100 percent. That is geometry, not mission feasibility. When the 21.08-minute scan is passed into P04, total mission time is 42.44 minutes and remaining reserve is 22.83 percent, so the mission is GO. A 9.42 km² target takes 25.20 minutes of scan, total 46.56 minutes, leaving 15.34 percent reserve, which is NO_GO. P05 does not enforce endurance by itself; this integration is the next step.")


def slide_p06(prs):
    s = add_slide(prs)
    add_header(s, "10 · P06 Mission Autopilot", "P06 monitors material change and applies hard safety invariants", "When safety cannot be confirmed, the mission does not continue.", 11)

    # state machine
    states = ["PLANNED", "IN_FLIGHT", "SCANNING", "RETURNING", "COMPLETED"]
    x = 0.62
    for i, state in enumerate(states):
        color = GREEN if state in {"COMPLETED"} else CYAN if state in {"PLANNED", "IN_FLIGHT", "SCANNING"} else ORANGE
        add_rect(s, x, 1.95, 1.65, 0.55, PANEL, color, radius=0.06)
        add_text(s, state, x + 0.05, 2.10, 1.55, 0.2, size=7.4, color=color, bold=True, align=PP_ALIGN.CENTER)
        if i < len(states) - 1:
            add_arrow(s, x + 1.67, 2.14, color, 0.16, 0.16)
        x += 1.83
    add_rect(s, 0.62, 2.68, 2.0, 0.42, PANEL3, RED, radius=0.06)
    add_text(s, "ABORTED", 0.67, 2.78, 1.9, 0.2, size=7.2, color=RED, bold=True, align=PP_ALIGN.CENTER)
    add_text(s, "decisions: CONTINUE · REPLAN · RETURN_TO_BASE · DO_NOT_LAUNCH", 2.85, 2.78, 8.0, 0.2, size=7.2, color=MUTED)

    # thresholds
    add_card(s, 0.62, 3.35, 3.85, 1.45, "MATERIAL-CHANGE THRESHOLDS", "Wind change ≥ 8 km/h\nBattery critical ≤ 25%\nTarget moved ≥ 0.5 km\nPhase change\n\nAll are configurable; hard safety rules cannot be overridden.", YELLOW, 9.2, 7.8)
    add_card(s, 4.65, 3.35, 3.85, 1.45, "ACTUAL EVENT · MSN-ELKALA-06", "Wind 37.4 → 45.5 km/h (+8.1, critical)\nTarget moved 0.672 km (warning)\nBattery 78 → 66%\nP4 reassessment: CONDITIONAL\nDecision: RETURN_TO_BASE", RED, 9.2, 7.8)
    add_card(s, 8.68, 3.35, 4.05, 1.45, "WHY CONDITIONAL?", "The El Kala target (36.79°N) is outside the organizer wind grid’s northern edge (36.6°N). P04 cannot confirm wind at the target, so the safety rule stops the mission.", ORANGE, 9.2, 7.6)

    add_card(s, 0.62, 5.0, 12.1, 0.9, "THE IMPORTANT PART", "P06 does not average away missing safety evidence. A critical wind change and a target move trigger a P04 reassessment. Because P04 cannot confirm wind at the target, the conservative decision is RETURN_TO_BASE. This is a safety-first outcome, not a model failure.", CYAN, 9.0, 7.8)
    add_tag(s, 0.62, 6.15, "HARD SAFETY INVARIANTS CANNOT BE OVERRIDDEN", RED, PANEL2, width=4.4)
    add_notes(s, "P06 monitors mission phase, battery, wind, and target movement. The thresholds are 8 km/h wind change, 25 percent battery critical, and 0.5 km target movement. In the verified test, wind goes from 37.4 to 45.5 km/h, a critical 8.1 km/h change, and the target moves 0.672 km. P06 requests a P04 reassessment. P04 returns CONDITIONAL because the target latitude 36.79 is outside the organizer wind grid’s northern edge at 36.6, so it cannot confirm wind at the target. The decision is RETURN_TO_BASE. This is the correct conservative behavior: missing safety evidence is not treated as safe. It also exposes the wind-grid coverage gap as a limitation to fix.")


def slide_demo(prs):
    s = add_slide(prs)
    add_header(s, "11 · End-to-end demo", "One incident, six decisions", f"{EVENT} · El Kala · scenario timestamp {FACTS['event_timestamp']}", 12)

    steps = [
        ("01", "P01 · DETECT", "2,800 observations\n12 temporal nodes\nH1 39.5 supported\npriority 22.61 LOW", CYAN),
        ("02", "P02 · FORECAST", "37.4 km/h from 227°\n0.9805 km/h\n2.29 / 12.83 / 44.48 km²\nGF-03 · ETI (0,1]", ORANGE),
        ("03", "P03 · ALERT", "NEW HIGH\nTHREAT HIGH · GF-03\nURGENT CRITICAL\nETI ≤ 1 h", YELLOW),
        ("04", "P04 · FEASIBILITY", "El Tarf GO\n8.24 km\n33.36 min\n39.34% reserve", GREEN),
        ("05", "P05 · COVERAGE", "8.23 km²\n100% coverage\n22.84 km route\n21.08 min scan", CYAN),
        ("06", "P06 · ADAPT", "+8.1 km/h wind\n+0.67 km target\nP4 CONDITIONAL\nRETURN_TO_BASE", RED),
    ]
    x = 0.62
    for i, (num, title, body, color) in enumerate(steps):
        add_rect(s, x, 1.85, 1.92, 1.95, PANEL, BORDER, radius=0.07)
        add_rect(s, x, 1.85, 1.92, 0.05, color, None, radius=0)
        add_text(s, num, x + 0.12, 1.95, 0.45, 0.25, size=14, color=color, bold=True, font=MONO)
        add_text(s, title, x + 0.12, 2.25, 1.68, 0.22, size=7.6, color=TEXT, bold=True)
        add_text(s, body, x + 0.12, 2.55, 1.68, 1.15, size=7.2, color=MUTED, line_spacing=1.05)
        if i < len(steps) - 1:
            add_arrow(s, x + 1.94, 2.7, color, 0.16, 0.16)
        x += 2.12

    add_card(s, 0.62, 4.0, 6.0, 1.5, "PRESENTER ACTIONS", "1. Open incident intelligence; read the evidence, not just the score.\n2. Open fire spread; show 1/3/6 h and the GF-03 intersection.\n3. Open alert center; read trigger + evidence + prior state.\n4. Open UAV mission; show El Tarf GO and Tizi NO_GO.\n5. Open coverage; show 360 m spacing and 100% polygon coverage.\n6. Inject wind + target change; show RETURN_TO_BASE.", CYAN, 9.0, 7.6)
    add_card(s, 6.85, 4.0, 5.85, 1.5, "WHAT THE AUDIENCE SHOULD NOTICE", "• Every number has a unit and a source.\n• Every uncertainty is stated, not hidden.\n• P04 gates P05/P06; safety can stop the chain.\n• The demo is a controlled scenario replay, not a live feed.", ORANGE, 9.0, 7.6)

    add_text(s, "DEMO TIMING", 0.62, 5.7, 1.3, 0.2, size=7, color=MUTED2, bold=True)
    timings = [("0:00", "P01"), ("2:00", "P02"), ("4:00", "P03"), ("6:00", "P04"), ("8:00", "P05"), ("9:30", "P06")]
    tx = 1.75
    for clock, label in timings:
        add_tag(s, tx, 5.66, f"{clock} · {label}", CYAN, PANEL2, width=1.35)
        tx += 1.47
    add_tag(s, 0.62, 6.45, "10 MINUTES · 6 DECISIONS · 1 INCIDENT", GREEN, PANEL2, width=4.0)
    add_notes(s, "This is the demo storyboard. The detailed speaker script has exact timings and fallback actions. The narrative is one incident: P01-TEMP-00006 at El Kala. P01 gives 2,800 observations and a supported wildfire hypothesis but a LOW information priority. P02 matches WIND-49 and projects 2.29, 12.83, and 44.48 km² at 1/3/6 hours, intersecting GF-03 with ETI (0,1]. P03 produces NEW, THREAT, and URGENT. P04 selects El Tarf with a GO certificate: 8.24 km, 33.36 minutes, 39.34 percent reserve. P05 plans 8.23 km² at 360 m spacing, 100 percent polygon coverage, 22.84 km, 21.08 minutes. P06 sees a critical wind change and a target move, requests P04 reassessment, and returns to base because P04 cannot confirm wind at the target. The frontend is being redesigned, so the demo actions are conceptual; use the engine outputs and the appendix fallback if the UI changes.")


def slide_real_vs_sim(prs):
    s = add_slide(prs)
    add_header(s, "12 · Evidence boundary", "We separate what is built, what is wired, and what is assumed", "No fabricated accuracy, no live-data claim, no autonomous dispatch.", 13)

    columns = [
        ("IMPLEMENTED & TESTED", GREEN, "P01 pipeline + outputs\nP02 weather/spread/geofence/ETI\nP03 alerts/dedupe/state\nP04/P05/P06 services\n232 tests passed"),
        ("IMPLEMENTED, NOT WIRED", CYAN, "P01/P02/P03 API routes are contract mocks\nFrontend is scenario replay\nWebSocket exists, not live\nNo live satellite/weather feed"),
        ("SIMULATED / SCENARIO", ORANGE, "Organizer FIRMS, EONET, wind grid, geofences, depots\nP02 coefficients are provisional\nDemo prior state for escalation\nScenario replay timestamps"),
        ("NOT SPECIFIED / CONFIRM", RED, "Certified crosswind limit (20 vs 30)\nCalibrated spread accuracy\nLive-feed latency\nField validation\nAuthority integration\nReal flight authorization"),
    ]
    x = 0.62
    for title, color, body in columns:
        add_rect(s, x, 1.82, 2.95, 2.55, PANEL, BORDER, radius=0.07)
        add_rect(s, x, 1.82, 2.95, 0.05, color, None, radius=0)
        add_text(s, title, x + 0.16, 1.98, 2.65, 0.4, size=8.4, color=color, bold=True)
        add_text(s, body, x + 0.16, 2.42, 2.65, 1.85, size=7.8, color=MUTED, line_spacing=1.12)
        x += 3.06

    add_card(s, 0.62, 4.58, 12.1, 0.85, "THE HONEST CLAIM", "The chain is implemented and testable. The live operational system is not. The deck uses verified engine outputs, not UI screenshots, because the frontend is being redesigned.", CYAN, 9.0, 7.6)
    add_card(s, 0.62, 5.58, 12.1, 0.85, "WHAT WE DO NOT CLAIM", "No calibrated accuracy   ·   No live satellite/weather feed   ·   No autonomous real-world dispatch   ·   No flight authorization", RED, 9.0, 7.8)
    add_notes(s, "This slide is the answer to the obvious jury question: what is actually real? Implemented and tested: the P01 pipeline, P02/P03 services, P04/P05/P06 services, and 232 tests. Implemented but not wired: P01/P02/P03 API routes are mocks; the frontend is scenario replay; the WebSocket is not a live feed. Simulated: the organizer datasets, the P02 coefficients, the demo prior state, and the scenario timestamps. Not specified or requiring confirmation: a certified crosswind limit, calibrated accuracy, live-feed latency, field validation, authority integration, and real flight authorization. The PRD PDF is not in the repository, so PRD-specific values are marked as requiring confirmation.")


def slide_limitations(prs):
    s = add_slide(prs)
    add_header(s, "13 · Limitations", "The prototype is decision support, not an operational fire service", "Every limitation has a mitigation or an explicit stop condition.", 14)

    cards = [
        ("COARSE WIND GRID", "31.0–36.6°N, 50 nodes, 121 timestamps. El Kala is just outside the northern edge.", "Mitigation: conservative CONDITIONAL; extend the grid.", ORANGE),
        ("UNCALIBRATED SPREAD", "P02 coefficients are provisional; no observed-fire calibration.", "Mitigation: scenario label; calibrate with historical fires.", ORANGE),
        ("FALSE POSITIVES", "Thermal anomalies can be agriculture, industry, or noise.", "Mitigation: 4 hypotheses + evidence ledger + human review.", YELLOW),
        ("P05 / P04 INTEGRATION", "P05 computes scan time but does not enforce endurance.", "Mitigation: pass scan time into P04; reserve check.", CYAN),
        ("NO LIVE FEED", "Organizer archive and scenario replay, not a live satellite stream.", "Mitigation: label simulated; do not claim real-time.", RED),
        ("AIRSPACE / AUTHORIZATION", "Depots are not authorized for real flight; availability unknown.", "Mitigation: human approval; no real dispatch.", RED),
    ]
    x, y = 0.62, 1.82
    for i, (title, body, mitigation, color) in enumerate(cards):
        add_rect(s, x, y, 3.95, 1.35, PANEL, BORDER, radius=0.07)
        add_rect(s, x, y, 0.05, 1.35, color, None, radius=0)
        add_text(s, title, x + 0.16, y + 0.11, 3.6, 0.22, size=8.6, color=color, bold=True)
        add_text(s, body, x + 0.16, y + 0.37, 3.6, 0.55, size=7.3, color=MUTED)
        add_text(s, mitigation, x + 0.16, y + 0.98, 3.6, 0.3, size=7.2, color=TEXT, bold=True)
        if i % 3 == 2:
            x = 0.62
            y += 1.5
        else:
            x += 4.08

    add_card(s, 0.62, 4.95, 12.1, 0.8, "THE OPERATIONAL BOUNDARY", "The system recommends; a human decides. The current prototype must not be used for real flight, real dispatch, or public warning without validation, authorization, and field procedures.", RED, 9.0, 7.8)
    add_card(s, 0.62, 5.9, 12.1, 0.8, "VALIDATION PLAN", "Retrospective fire cases   ·   Field campaign   ·   Authority tabletop exercise   ·   Independent review of P02 coefficients and P04 limits", CYAN, 9.0, 7.8)
    add_notes(s, "The biggest technical limitation is the wind grid. It covers 31.0 to 36.6 degrees north, with 50 spatial nodes and 121 timestamps. El Kala is at 36.79, just outside the northern edge. P02 can still match within its 120 km tolerance, but P04’s strict bbox check returns out_of_coverage and P06 becomes CONDITIONAL. The spread model is not calibrated. False positives are handled with four hypotheses and an evidence ledger, not with a single confidence number. P05 and P04 are not fully integrated; the scan time must be passed into the energy model. There is no live feed. The depots are not authorized for real flight. The operational boundary is clear: recommendations, not commands.")


def slide_conclusion(prs):
    s = add_slide(prs)
    add_header(s, "14 · Conclusion", "Evidence → forecast → alert → safe tasking → adaptation", "VIGIFEU DZ proves the chain. A supervised pilot is the next step, not autonomous operations.", 15)

    proofs = [
        ("TRACEABLE", "15,000 observations → 7 candidate events → 247 evidence rows. Every event keeps its observations, noise, and contradictions.", CYAN),
        ("AUDITABLE", "Every alert has a trigger, evidence, prior state, and a stable fingerprint. No alert storm.", YELLOW),
        ("SAFE", "GO / CONDITIONAL / NO_GO, a 20% reserve, and hard safety invariants. Missing safety evidence stops the mission.", GREEN),
    ]
    x = 0.62
    for title, body, color in proofs:
        add_rect(s, x, 1.82, 3.95, 1.2, PANEL, BORDER, radius=0.07)
        add_rect(s, x, 1.82, 0.05, 1.2, color, None, radius=0)
        add_text(s, title, x + 0.16, 1.95, 3.6, 0.22, size=9.0, color=color, bold=True)
        add_text(s, body, x + 0.16, 2.22, 3.6, 0.7, size=7.5, color=MUTED)
        x += 4.08

    add_text(s, "ROADMAP", 0.62, 3.35, 2.0, 0.2, size=7.5, color=MUTED2, bold=True)
    roadmap = [
        ("01", "Wire P01/P02/P03 routes", "Replace contract mocks with engine outputs."),
        ("02", "Extend the wind grid", "Cover El Kala and the full northern edge."),
        ("03", "Calibrate and validate", "Historical fires, field data, sensitivity."),
        ("04", "Integrate P05 scan into P04", "One mission-level energy check."),
        ("05", "Supervised pilot", "Authorities, airspace, procedures, human approval."),
    ]
    x = 0.62
    for num, title, body in roadmap:
        add_rect(s, x, 3.6, 2.25, 1.35, PANEL3, BORDER, radius=0.06)
        add_text(s, num, x + 0.12, 3.7, 0.4, 0.22, size=10, color=ORANGE, bold=True, font=MONO)
        add_text(s, title, x + 0.12, 3.96, 2.0, 0.4, size=7.6, color=TEXT, bold=True)
        add_text(s, body, x + 0.12, 4.4, 2.0, 0.5, size=6.9, color=MUTED)
        x += 2.4

    add_rect(s, 0.62, 5.3, 12.1, 1.0, PANEL, BORDER, radius=0.07)
    add_text(s, "Ready for a supervised pilot, not autonomous operations.", 0.85, 5.55, 9.0, 0.4, size=17, color=WHITE, bold=True)
    s.shapes.add_picture(str(ASSETS / "vigifeu_logo_transparent.png"), Inches(10.55), Inches(5.45), width=Inches(1.85))
    add_notes(s, "Close on the chain, not on a single model. Traceable: 15,000 observations to 7 candidate events and 247 evidence rows. Auditable: every alert has a trigger, evidence, prior state, and fingerprint. Safe: GO/CONDITIONAL/NO_GO, 20 percent reserve, and hard safety invariants. The roadmap is deliberately unglamorous: wire the mock routes, extend the wind grid, calibrate and validate, integrate P05 scan time into P04, and run a supervised pilot with authorities. The final line is the claim we can defend: ready for a supervised pilot, not autonomous operations.")


def slide_appendix_formulas(prs):
    s = add_slide(prs)
    add_header(s, "Appendix A · Formulas", "Formulas and constants used in the deck", "Every value is traceable to the implementation or to the organizer profile.", 16)
    data = [
        ["Module", "Formula / rule", "Constants"],
        ["P02 spread", "rate = 0.10 + 0.015·wind + 0.005·slope + 0.25·dryness", "cap 5.0 km/h; initial radius 250 m; crosswind ratio 0.35"],
        ["P04 energy", "leg time = distance / effective ground speed; energy % = time / 55 min × 100", "55 min; 65 km/h; 42 km/h; 20% reserve"],
        ["P04 wind", "head/tail = W·cos(Δ); cross = |W·sin(Δ)|; ground speed = airspeed ± along-track", "crosswind assumption 20 km/h (backend) / 30 km/h (frontend)"],
        ["P05 spacing", "S = W(1 − o)", "W = 450 m; o = 0.2; S = 360 m"],
        ["P05 time", "duration = route length / cruise speed", "65 km/h"],
        ["P06 change", "wind Δ ≥ 8 km/h; battery ≤ 25%; target Δ ≥ 0.5 km", "hard safety invariants"],
    ]
    add_table(s, 0.62, 1.85, 12.1, 4.7, data, [1.4, 5.3, 5.4], font_size=7.4, header_size=7.2, row_height=0.55)
    add_card(s, 0.62, 6.45, 12.1, 0.45, "NOTE", "The P02 coefficients are illustrative and not calibrated. The crosswind limit is an assumption; the PRD does not specify a certified value.", ORANGE, 8.0, 7.0)
    add_notes(s, "Use this appendix when a jury member asks for the exact formula. P02 is a linear wind/slope/dryness scenario with a 5 km/h cap. P04 energy is a time-proportional model, not a hover/cruise power model, because the organizer profile provides only endurance, airspeed, and reserve. P05 spacing is the standard swath-overlap formula. P06 thresholds are configurable. The crosswind limit is the unresolved assumption.")


def slide_appendix_data(prs):
    s = add_slide(prs)
    add_header(s, "Appendix B · Data", "Data provenance and known gaps", "The prototype uses organizer-provided and curated data; it is not a live feed.", 17)
    data = [
        ["Dataset", "Role", "Known limitation"],
        ["NASA FIRMS archive", "thermal observations", "historical/archive; thermal anomaly ≠ confirmed fire"],
        ["NASA EONET (curated)", "context", "curated/simulated; not live or independent confirmation"],
        ["OSM / Geofabrik sample", "forest, landuse, settlements", "Algiers-bbox sample; incomplete national coverage"],
        ["Wind / terrain grid", "P02 / P04 inputs", "50 nodes, 121 timestamps, 31.0–36.6°N; coarse simulation"],
        ["Geofences / depots", "threat + feasibility", "organizer-provided, unverified; depots not authorized for flight"],
        ["P01 outputs", "candidate events", "7 events from 15,000 observations; heuristic, not calibrated"],
    ]
    add_table(s, 0.62, 1.85, 12.1, 3.95, data, [2.4, 3.2, 6.2], font_size=7.4, header_size=7.2, row_height=0.48)
    add_card(s, 0.62, 5.95, 12.1, 0.75, "SOURCE OF TRUTH", "P01 outputs, P02/P03 services, P04/P05/P06 engines, and the organizer profile. The PRD PDF was not present in the repository; PRD-specific values are marked as requiring confirmation.", CYAN, 8.8, 7.4)
    add_notes(s, "This appendix answers data provenance questions. FIRMS is an archive of thermal detections, not a confirmed wildfire feed. EONET is curated/simulated. The Geofabrik sample is Algiers-bbox only. The wind grid is coarse: 50 spatial nodes, 121 timestamps, 31.0–36.6 north. Geofences and depots are organizer-provided and unverified. The P01 outputs are heuristic. The PRD PDF was not in the repository, so any PRD-specific value not found in code is marked as requiring confirmation.")


def slide_appendix_tests(prs):
    s = add_slide(prs)
    add_header(s, "Appendix C · Verification", "Test evidence and API status", "232 tests passed; the ERA5 suite is blocked by a missing dependency.", 18)
    add_metric(s, 0.62, 1.85, 2.3, 1.1, "232", "tests passed", "backend + intelligence", GREEN, 22)
    add_metric(s, 3.12, 1.85, 2.3, 1.1, "14", "test files", "P02–P06, P01, EONET, weather, Geofabrik", CYAN, 22)
    add_metric(s, 5.62, 1.85, 2.3, 1.1, "79", "P01 fire tests", "clustering + evidence", ORANGE, 22)
    add_metric(s, 8.12, 1.85, 2.3, 1.1, "70", "backend P02–P06 tests", "services + API contracts", YELLOW, 22)
    add_metric(s, 10.62, 1.85, 2.1, 1.1, "1", "blocked suite", "ERA5: missing xarray", RED, 22)

    data = [
        ["Area", "Status", "Evidence"],
        ["P01 pipeline", "implemented + outputs", "DBSCAN, temporal persistence, hypotheses, scoring"],
        ["P02 / P03", "implemented + tests", "weather, spread, geofence, ETI, alerts, dedupe, state"],
        ["P04 / P05 / P06", "implemented + live endpoints", "/api/p4/evaluate, /api/p5/plan, /api/p6/assess"],
        ["P01 / P02 / P03 API", "contract mocks", "do not claim live integration"],
        ["Frontend", "scenario replay", "being redesigned; not used as evidence"],
    ]
    add_table(s, 0.62, 3.25, 12.1, 2.35, data, [2.3, 3.2, 6.5], font_size=7.4, header_size=7.2, row_height=0.38)
    add_card(s, 0.62, 5.85, 12.1, 0.65, "VERIFICATION NOTE", "Tests validate module behavior and contracts, not field accuracy. No accuracy metric is claimed.", ORANGE, 8.8, 7.4)
    add_notes(s, "The verified test result is 232 passed: 70 backend P02–P06 tests, 79 P01 fire tests, 30 EONET tests, 25 weather tests, and 28 Geofabrik tests. The ERA5 suite is blocked because xarray is not installed, so do not claim a full-suite pass. P04/P05/P06 have live endpoints. P01/P02/P03 routes are contract mocks. The frontend is scenario replay. Tests validate behavior and contracts, not field accuracy.")


def slide_appendix_qa(prs):
    s = add_slide(prs)
    add_header(s, "Appendix D · Q&A", "Quick answers for the jury", "The full 30-question document is a separate deliverable.", 19)
    qa = [
        ("Is 39.5 a probability?", "No. It is heuristic evidence points on a 0–100 scale, not calibrated confidence."),
        ("Why DBSCAN?", "It finds arbitrarily shaped spatial clusters without a fixed cluster count; the sensitivity experiment selected eps 5 km / min_samples 3."),
        ("Why is P01 priority LOW?", "Priority is an information-review priority, not fire severity. Missing context and footprint dynamics dominate."),
        ("Why ETI (0,1]?", "The first intersecting forecast horizon is 1 h; the model refuses to invent an exact arrival time."),
        ("Why is P04 GO with 37.4 km/h wind?", "Below the 42 km/h profile limit; crosswind 13.5 km/h; energy and 20% reserve pass."),
        ("Why does P06 return to base?", "Critical wind change + target move; P04 cannot confirm wind at the target, so the hard safety rule stops."),
        ("Is the drone autonomous?", "No. It is decision support; a human must authorize. No real dispatch."),
        ("What is the biggest gap?", "Wind-grid coverage and calibration; then live wiring and authority integration."),
    ]
    y = 1.82
    for i, (q, a) in enumerate(qa):
        add_rect(s, 0.62, y, 12.1, 0.55, PANEL if i % 2 == 0 else PANEL3, BORDER, radius=0.05)
        add_text(s, q, 0.78, y + 0.08, 3.2, 0.4, size=7.8, color=CYAN, bold=True)
        add_text(s, a, 4.1, y + 0.08, 8.4, 0.4, size=7.6, color=TEXT)
        y += 0.6
    add_notes(s, "Use this as a cue card. The full jury Q&A document has 30 questions with evidence and caveats. The key discipline: never turn a heuristic score into a probability, never turn a scenario into a live claim, and never turn a feasibility certificate into a launch authorization.")


def main():
    prs = Presentation()
    prs.slide_width = Inches(W)
    prs.slide_height = Inches(H)
    slide_cover(prs)
    slide_problem(prs)
    slide_architecture(prs)
    slide_p01_clustering(prs)
    slide_p01_evidence(prs)
    slide_p02(prs)
    slide_p03(prs)
    slide_dispatch(prs)
    slide_p04(prs)
    slide_p05(prs)
    slide_p06(prs)
    slide_demo(prs)
    slide_real_vs_sim(prs)
    slide_limitations(prs)
    slide_conclusion(prs)
    slide_appendix_formulas(prs)
    slide_appendix_data(prs)
    slide_appendix_tests(prs)
    slide_appendix_qa(prs)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(OUT)
    print("Saved", OUT)


if __name__ == "__main__":
    main()
