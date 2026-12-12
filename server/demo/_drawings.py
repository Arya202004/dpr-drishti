"""Writer for the fictional drawing set: two plan-and-profile sheets and a bridge GAD (A3 landscape PDF).

@module   server.demo._drawings
@layer    api
@stability stable

Every sheet carries a title block (project, title, drawing no., revision, scale, date, designed / checked /
approved) and chainage-labelled structures. Planted inconsistencies, all listed in ``ground_truth.json``:
a pipe culvert drawn at 17+880 while the schedule says 17+800, a box culvert at 18+900 left off its sheet, a
chainage gap between the two plan-and-profile sheets, and a bridge GAD showing 2 x 25 m where the DPR and
schedule say 2 x 30 m.
"""

from __future__ import annotations

import datetime as dt
import math
import pathlib
from typing import List, Tuple

from fpdf import FPDF

from . import _model as M

W, H = 420.0, 297.0
K = 0.0588  # millimetres of sheet per metre of chainage (1:17000)
X0 = 28.0
SHEETS = [
    ("DRG-PP-01", "R1", 10_000, 16_000),
    ("DRG-PP-02", "R1", 16_400, 22_000),
]
SHORT = {"Pipe culvert": "PIPE CULVERT", "Box culvert": "BOX CULVERT", "Major bridge": "MAJOR BRIDGE",
         "Minor bridge": "MINOR BRIDGE", "Vehicular underpass": "VEHICULAR UNDERPASS",
         "Pedestrian underpass": "PEDESTRIAN UNDERPASS"}


def _text(pdf: FPDF, x: float, y: float, s: str, size: float = 7, bold: bool = False, align: str = "L") -> None:
    """Place one horizontal line of text with its baseline near ``y``."""
    pdf.set_font("Helvetica", "B" if bold else "", size)
    w = pdf.get_string_width(s) + 1
    if align == "C":
        x -= w / 2
    pdf.text(x, y, s)


def _title_block(pdf: FPDF, title: str, no: str, rev: str, scale: str, x: float = 232.0, y: float = 236.0) -> None:
    """Draw the title block (project, title, number, revision, scale, date, sign-offs)."""
    pdf.set_line_width(0.5)
    pdf.rect(x, y, 168, 50)
    pdf.set_line_width(0.2)
    for dy in (10, 20, 30, 40):
        pdf.line(x, y + dy, x + 168, y + dy)
    pdf.line(x + 84, y + 30, x + 84, y + 50)
    pdf.line(x + 116, y + 40, x + 116, y + 50)
    _text(pdf, x + 2, y + 6.5, "PROJECT: FOUR-LANING OF DEMO CORRIDOR, NH-XX (SAMPLE)", 8.5, True)
    _text(pdf, x + 2, y + 16.5, "CLIENT: DEMO HIGHWAY AUTHORITY (FICTIONAL)", 8)
    _text(pdf, x + 2, y + 26.5, "TITLE: " + title, 8.5, True)
    _text(pdf, x + 2, y + 36.5, "DRAWING NO.: " + no, 9, True)
    _text(pdf, x + 86, y + 36.5, "REV.: " + rev, 9, True)
    _text(pdf, x + 2, y + 46.5, "SCALE: " + scale, 8)
    _text(pdf, x + 86, y + 46.5, "DATE: 14-03-2026", 7.5)
    _text(pdf, x + 118, y + 46.5, "DESIGNED AK  CHECKED RS  APPROVED MP", 5)


def _revision_table(pdf: FPDF, rev: str, x: float = 232.0, y: float = 212.0) -> None:
    """Small revision history above the title block (dates written so they are not read as the issue date)."""
    pdf.set_line_width(0.2)
    pdf.rect(x, y, 168, 20)
    pdf.line(x, y + 6.6, x + 168, y + 6.6)
    pdf.line(x, y + 13.3, x + 168, y + 13.3)
    _text(pdf, x + 2, y + 4.6, "RELEASE HISTORY", 6.5, True)
    _text(pdf, x + 2, y + 11.2, "R0  ISSUED FOR COMMENTS  14-Feb-2026", 6.5)
    _text(pdf, x + 2, y + 17.9, rev + "  ISSUED FOR REVIEW  14-Mar-2026", 6.5)


def _frame(pdf: FPDF) -> None:
    """Sheet border."""
    pdf.set_line_width(0.6)
    pdf.rect(8, 8, W - 16, H - 16)
    pdf.set_line_width(0.2)


def _lateral(a: int, b: int) -> List[Tuple[float, float]]:
    """Strip-plan lateral offset (metres) of the centre line from the chord of reach ``a``-``b``."""
    pts = [p for p in M.centre_line() if a <= p[0] <= b]
    phi = math.atan2(pts[-1][2] - pts[0][2], pts[-1][1] - pts[0][1])
    v, out = 0.0, []
    for i, (ch, _x, _y, th) in enumerate(pts):
        if i:
            v += math.sin(th - phi) * M.STEP_M
        out.append((ch, v))
    mean = sum(o[1] for o in out) / len(out)
    return [(c, v - mean) for c, v in out]


def _plan(pdf: FPDF, a: int, b: int, drawn: List[M.Structure]) -> None:
    """Strip plan with exaggerated road width, chainage ticks and labelled structures."""
    y0 = 74.0
    lat = _lateral(a, b)
    ks = K * 0.5  # lateral offsets drawn at half the chainage scale to keep the strip on the sheet
    pdf.set_line_width(0.2)
    for off, dash in ((22.5, True), (9.25, False), (2.25, False)):
        if dash:
            pdf.set_dash_pattern(dash=2.0, gap=1.5)
        for sign in (1, -1):
            pts = [(X0 + (c - a) * K, y0 - v * ks - sign * off * 6 * K) for c, v in lat[::4]]
            pdf.polyline(pts)
        pdf.set_dash_pattern()
    pdf.set_line_width(0.5)
    pdf.polyline([(X0 + (c - a) * K, y0 - v * ks) for c, v in lat[::4]])
    pdf.set_line_width(0.2)
    first = (a + 499) // 500 * 500
    by_ch = dict(lat)
    for c in range(first, b + 1, 500):
        x, y = X0 + (c - a) * K, y0 - by_ch.get(float(c), 0.0) * ks
        pdf.line(x, y - 14, x, y + 14)
        _text(pdf, x, y + 19, M.fmt_ch(c), 6.5, align="C")
    for i, s in enumerate(drawn):
        x, y = X0 + (s.ch - a) * K, y0 - by_ch.get(float(s.ch - s.ch % 5), 0.0) * ks
        size = 4.5 if "bridge" in s.kind else 2.6
        pdf.set_fill_color(255, 255, 255)
        pdf.rect(x - size / 2, y - size / 2, size, size, style="DF")
        up = i % 2 == 0
        ly = y - 24 - (i % 3) * 4.5 if up else y + 25 + (i % 3) * 4.5
        pdf.line(x, y + (-size / 2 if up else size / 2), x, ly + (1 if up else -4))
        label = f"CH {M.fmt_ch(s.ch)} {SHORT[s.kind]} {s.size}"
        pdf.set_font("Helvetica", "", 6.2)
        _text(pdf, min(x - 12, W - 14 - pdf.get_string_width(label)), ly, label, 6.2)
    _text(pdf, X0, 30, "PLAN (STRAIGHTENED ALONG CHAINAGE; LATERAL OFFSETS AT HALF SCALE; ROAD WIDTH EXAGGERATED 6x)", 7, True)


def _profile(pdf: FPDF, a: int, b: int) -> None:
    """Longitudinal profile: existing ground, proposed grade line and a level table every 500 m."""
    top, base = 112.0, 160.0
    lv = [M.ground_level(c) for c in range(a, b + 1, 50)] + [M.road_level(c) for c in range(a, b + 1, 50)]
    lo = math.floor(min(lv))
    kv = 2.0  # mm per metre of level (1:500)
    _text(pdf, X0, 109, "LONGITUDINAL PROFILE", 7, True)
    pdf.set_line_width(0.2)
    pdf.rect(X0, top, (b - a) * K, base - top)
    for c in range((a + 499) // 500 * 500, b + 1, 500):
        x = X0 + (c - a) * K
        pdf.line(x, top, x, base)
    for lvl in range(lo, lo + int((base - top) / kv) + 1, 5):
        y = base - (lvl - lo) * kv
        pdf.line(X0 - 2, y, X0, y)
        _text(pdf, X0 - 14, y + 1.2, f"{lvl}.0", 6)
    gnd = [(X0 + (c - a) * K, base - (M.ground_level(c) - lo) * kv) for c in range(a, b + 1, 25)]
    pdf.polyline(gnd)
    pdf.set_line_width(0.6)
    pdf.polyline([(X0 + (c - a) * K, base - (M.road_level(c) - lo) * kv) for c in range(a, b + 1, 25)])
    pdf.set_line_width(0.2)
    _text(pdf, X0 + 2, top + 4, "EXISTING GROUND (THIN)   PROPOSED FORMATION LEVEL (THICK)", 6.2)
    cols = list(range((a + 499) // 500 * 500, b + 1, 500))
    y = 166.0
    labels = ("CHAINAGE", "GROUND LEVEL (m)", "ROAD LEVEL (m)")
    for r, label in enumerate(labels):
        pdf.line(X0, y + r * 6, X0 + (b - a) * K, y + r * 6)
        _text(pdf, 10, y + r * 6 + 4.2, label, 5.5, True)
        for c in cols:
            x = X0 + (c - a) * K
            val = (M.fmt_ch(c), f"{M.ground_level(c):.2f}", f"{M.road_level(c):.2f}")[r]
            _text(pdf, x, y + r * 6 + 4.2, val, 6, align="C")
    pdf.line(X0, y + 18, X0 + (b - a) * K, y + 18)


def _curve_table(pdf: FPDF, a: int, b: int, x: float = 28.0, y: float = 200.0) -> None:
    """Horizontal curve data for the curves inside the sheet (true values from the model)."""
    cs = [c for c in M.CURVES if a <= c.mid <= b]
    _text(pdf, x, y - 3, "HORIZONTAL CURVE DATA", 7, True)
    heads = ("Curve no.", "Mid-curve chainage", "Radius R (m)", "Deflection angle (deg)", "Length of curve (m)")
    widths = (22, 38, 26, 40, 36)
    xx = x
    pdf.rect(x, y, sum(widths), 6.5 * (len(cs) + 1))
    for h, w in zip(heads, widths):
        _text(pdf, xx + 1, y + 4.5, h, 6, True)
        pdf.line(xx, y, xx, y + 6.5 * (len(cs) + 1))
        xx += w
    for i, c in enumerate(cs, 1):
        yy = y + 6.5 * i
        pdf.line(x, yy, x + sum(widths), yy)
        xx = x
        for v, w in zip((c.no, M.fmt_ch(c.mid), c.radius, f"{c.deflection_deg:.1f}", round(c.length)), widths):
            _text(pdf, xx + 1, yy + 4.5, str(v), 6.5)
            xx += w


def _plan_profile(pdf: FPDF, no: str, rev: str, a: int, b: int) -> None:
    """One plan-and-profile sheet for chainage ``a``-``b``."""
    pdf.add_page()
    _frame(pdf)
    drawn = []
    for s in M.STRUCTURES:
        if not (a <= s.ch <= b):
            continue
        if s.ch == 18_900:  # planted: scheduled box culvert not annotated on this sheet
            continue
        if s.ch == 17_800:  # planted: drawn 80 m away from its scheduled chainage
            s = M.Structure(s.no, s.kind, 17_880, s.size, s.remark)
        drawn.append(s)
    _plan(pdf, a, b, drawn)
    _profile(pdf, a, b)
    _curve_table(pdf, a, b)
    _text(pdf, 28, 262, "NOTES: 1. ALL CHAINAGES IN KM+M. 2. LEVELS IN METRES ABOVE THE PROJECT DATUM.", 6.5)
    _text(pdf, 28, 267, "3. SAMPLE DRAWING FOR SOFTWARE DEMONSTRATION ONLY; NOT FOR CONSTRUCTION.", 6.5)
    _revision_table(pdf, rev)
    _title_block(pdf, f"PLAN AND PROFILE, CH {M.fmt_ch(a)} TO {M.fmt_ch(b)}", no, rev, "1:17000 (H) 1:500 (V)")


def _gad(pdf: FPDF) -> None:
    """General arrangement of the two-span major bridge at 12+350, drawn with 25 m spans (planted)."""
    pdf.add_page()
    _frame(pdf)
    _text(pdf, 28, 30, "ELEVATION", 8, True)
    x0, deck_y, span = 90.0, 90.0, 25.0 * 4.0  # 4 mm per metre
    pdf.set_line_width(0.7)
    pdf.rect(x0 - 10, deck_y, 2 * span + 20, 8)
    pdf.set_line_width(0.4)
    for px in (x0, x0 + span, x0 + 2 * span):
        pdf.rect(px - 4, deck_y + 8, 8, 40)
        pdf.rect(px - 9, deck_y + 48, 18, 6)
    pdf.set_dash_pattern(dash=3, gap=2)
    pdf.line(x0 - 40, 104, x0 + 2 * span + 40, 104)
    pdf.set_dash_pattern()
    pdf.set_line_width(0.2)
    _text(pdf, x0 - 38, 102, "HFL 131.20 m", 7)
    _text(pdf, x0 - 10, 80, "CH 12+350 MAJOR BRIDGE 2 x 25 m", 9, True)
    for px, lab in ((x0, "A1 AT CH 12+325"), (x0 + span, "P1 AT CH 12+350"), (x0 + 2 * span, "A2 AT CH 12+375")):
        _text(pdf, px, 74, lab, 7, align="C")
    pdf.line(x0, 66, x0 + 2 * span, 66)
    _text(pdf, x0 + span, 63, "TOTAL LENGTH 50.0 m", 7, align="C")
    for i in (0, 1):
        _text(pdf, x0 + span * (0.5 + i), 69, "SPAN 25.0 m C/C OF BEARINGS", 6.5, align="C")
    _text(pdf, 28, 135, "TYPICAL DECK SECTION", 8, True)
    pdf.rect(60, 142, 120, 6)
    pdf.rect(60, 148, 120, 9)
    _text(pdf, 120, 168, "CARRIAGEWAY 2 x 7.5 m, MEDIAN 4.5 m, FOOTPATH BOTH SIDES", 7, align="C")
    _text(pdf, 28, 200, "GENERAL NOTES", 8, True)
    for i, t in enumerate(("1. CONCRETE GRADE M35 FOR SUPERSTRUCTURE AND M30 FOR SUBSTRUCTURE.",
                           "2. BEARINGS ELASTOMERIC; EXPANSION JOINTS STRIP SEAL TYPE.",
                           "3. SAMPLE DRAWING FOR SOFTWARE DEMONSTRATION ONLY; NOT FOR CONSTRUCTION.")):
        _text(pdf, 28, 208 + 6 * i, t, 7)
    _revision_table(pdf, "R1")
    _title_block(pdf, "GENERAL ARRANGEMENT DRAWING, MAJOR BRIDGE AT CH 12+350", "DRG-GAD-12350", "R1",
                 "1:250 (ELEVATION)")


def build_drawings(path: pathlib.Path) -> None:
    """Write ``demo_drawings.pdf`` (three A3 sheets).

    Args:
        path: Output PDF path.
    """
    pdf = FPDF(orientation="L", unit="mm", format="A3")
    pdf.set_auto_page_break(False)
    pdf.set_creation_date(dt.datetime(2026, 3, 14, 10, 0, 0, tzinfo=dt.timezone.utc))
    pdf.set_title("Drawing set - Demo Corridor (fictional sample)")
    pdf.set_author("DPR Drishti sample generator")
    for no, rev, a, b in SHEETS:
        _plan_profile(pdf, no, rev, a, b)
    _gad(pdf)
    pdf.output(str(path))
