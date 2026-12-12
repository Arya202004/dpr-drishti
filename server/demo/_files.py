"""Writers for the sample's alignment KMZ, technical-schedule workbook and bill of quantities.

@module   server.demo._files
@layer    api
@stability stable

Inputs come from :mod:`server.demo._model`. Each writer returns the planted defects it introduced as
``ground_truth`` records (see ``make_demo.py``) so the list can never drift from the files.
"""

from __future__ import annotations

import datetime as dt
import io
import pathlib
import zipfile
from typing import Any, Dict, List

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from . import _model as M

FIXED_DATE = dt.datetime(2026, 3, 14, 10, 0, 0)
HEAD_FILL = PatternFill("solid", fgColor="DCE6F5")
Truth = Dict[str, Any]


def write_kmz(path: pathlib.Path) -> None:
    """Write the alignment KMZ: chainage stations every 50 m, design lines and structure markers.

    Args:
        path: Output ``.kmz`` file.
    """
    import math

    pts = M.centre_line()
    marks, lines = [], {k: [] for k in ("Centre line", "Median edge L", "Median edge R", "Carriageway edge L",
                                         "Carriageway edge R", "ROW boundary L", "ROW boundary R")}
    offsets = {"Centre line": 0.0, "Median edge L": 2.25, "Median edge R": -2.25, "Carriageway edge L": 9.25,
               "Carriageway edge R": -9.25, "ROW boundary L": 22.5, "ROW boundary R": -22.5}
    for ch, x, y, th in pts:
        z = M.road_level(ch)
        for name, off in offsets.items():
            lon, lat = M.to_lonlat(x - off * math.sin(th), y + off * math.cos(th))
            lines[name].append(f"{lon:.7f},{lat:.7f},{z:.1f}")
        if int(ch) % 50 == 0:
            lon, lat = M.to_lonlat(x, y)
            marks.append(
                f"<Placemark><name>{M.fmt_ch(ch)}</name><Point><coordinates>{lon:.7f},{lat:.7f},{z:.1f}"
                f"</coordinates></Point></Placemark>"
            )
    by_ch = {int(c): (x, y) for c, x, y, _ in pts}
    sts = []
    for s in M.STRUCTURES:
        x, y = by_ch[s.ch - s.ch % 5]
        lon, lat = M.to_lonlat(x, y)
        sts.append(
            f"<Placemark><name>{s.kind} {M.fmt_ch(s.ch)}</name><description>{s.size}, {s.remark}</description>"
            f"<Point><coordinates>{lon:.7f},{lat:.7f},{M.road_level(s.ch):.1f}</coordinates></Point></Placemark>"
        )
    ln = "".join(
        f"<Placemark><name>{n}</name><LineString><tessellate>1</tessellate><coordinates>{' '.join(c)}"
        f"</coordinates></LineString></Placemark>"
        for n, c in lines.items()
    )
    kml = (
        '<?xml version="1.0" encoding="UTF-8"?><kml xmlns="http://www.opengis.net/kml/2.2"><Document>'
        "<name>Demo corridor alignment (fictional sample)</name>"
        f"<Folder><name>Model</name>{''.join(marks)}</Folder>"
        f"<Folder><name>Design lines</name>{ln}</Folder>"
        f"<Folder><name>Structures</name>{''.join(sts)}</Folder></Document></kml>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(zipfile.ZipInfo("doc.kml", date_time=(2026, 3, 14, 10, 0, 0)), kml)
    path.write_bytes(buf.getvalue())


def _style(ws, widths: List[int], header_row: int) -> None:
    """Bold, shade and size the header row of a worksheet."""
    for j, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(j)].width = w
    for c in ws[header_row]:
        c.font, c.fill = Font(bold=True), HEAD_FILL
        c.alignment = Alignment(wrap_text=True, vertical="center")


def write_schedule(path: pathlib.Path) -> List[Truth]:
    """Write the technical-schedule workbook (structures, widening, curves, villages and ROW).

    Args:
        path: Output ``.xlsx`` file.

    Returns:
        Ground-truth records for the defects planted in this file (none: the schedule is the anchor).
    """
    wb = Workbook()
    ws = wb.active
    ws.title = "Schedule B - Structures"
    ws.append(["S.No", "Structure type", "Design chainage (km)", "Span / size", "Remarks"])
    for s in M.STRUCTURES:
        # The DPR prints the minor bridge at 15+600; the schedule (design chainage) says 15+400.
        ch = 15_400 if s.kind == "Minor bridge" else s.ch
        ws.append([s.no, s.kind, M.fmt_ch(ch), s.size, s.remark])
    _style(ws, [7, 24, 20, 16, 16], 1)
    wa = wb.create_sheet("Schedule A - Widening")
    wa.append(["From (km)", "To (km)", "Length (m)", "Type"])
    for a, b, true_len, _printed, kind in M.WIDENING:
        wa.append([M.fmt_ch(a), M.fmt_ch(b), true_len, kind])
    _style(wa, [12, 12, 12, 24], 1)
    wc = wb.create_sheet("Schedule C - Curves")
    wc.append(["Curve no.", "Mid-curve chainage (km)", "Radius R (m)", "Deflection angle (deg)",
               "Length of curve (m)", "Spiral length (m)"])
    for c in M.CURVES:
        wc.append([c.no, M.fmt_ch(c.mid), c.radius, round(c.deflection_deg, 1), round(c.length), c.ls])
    _style(wc, [10, 22, 12, 22, 18, 16], 1)
    wv = wb.create_sheet("Schedule D - Habitations")
    wv.append(["Habitation", "From (km)", "To (km)", "Existing ROW (m)"])
    for n, a, b, row in M.VILLAGES:
        wv.append([n, M.fmt_ch(a), M.fmt_ch(b), row])
    _style(wv, [20, 12, 12, 16], 1)
    wb.properties.created = wb.properties.modified = FIXED_DATE
    wb.properties.creator = "DPR Drishti sample generator"
    wb.save(path)
    return []


def _qty(per_km: float, km: float, mult: float) -> int:
    """Round a per-kilometre quantity to a whole number that looks like a measured quantity."""
    q = per_km * km * mult
    return int(round(q, -1)) if q >= 100 else max(1, int(round(q)))


def _reach_rows(a: int, b: int, mult: float) -> List[List[Any]]:
    """Bill rows ``[item, unit, qty, rate, amount]`` for one reach, quantities scaled by ``mult``."""
    km = (b - a) / 1000.0
    tag = f"(Km {M.fmt_ch(a)} to {M.fmt_ch(b)})"
    rows = []
    for item, (unit, per_km, rate) in M.RATES.items():
        q = _qty(per_km, km, mult) if unit != "km" else round(km, 1)
        rows.append([f"{item} {tag}", unit, q, rate, round(q * rate)])
    return rows


def _structure_rows() -> List[List[Any]]:
    """Bill rows for the structures: ``[item, chainage, size, unit, qty, rate, amount]``."""
    rows = []
    for s in M.STRUCTURES:
        unit, rate = M.STRUCTURE_RATES[s.kind]
        qty = {"Major bridge": 60, "Minor bridge": 12}.get(s.kind, 1)
        ch = M.fmt_ch(15_400 if s.kind == "Minor bridge" else s.ch)
        if s.no == 2:
            ch = "11+010"  # planted: digits transposed, schedule says 11+100
        rows.append([s.kind, ch, s.size, unit, qty, rate, qty * rate])
    return rows


def write_boq(path: pathlib.Path) -> List[Truth]:
    """Write the bill of quantities (one sheet per reach, structures, and the cost summary).

    Planted defects: one line whose amount is not quantity x rate (Reach A), one column total that is not
    the sum of its lines (Reach B), one structure at a mistyped chainage, and a summary total that is not the
    sum of its components.

    Args:
        path: Output ``.xlsx`` file.

    Returns:
        Ground-truth records (``id``/``file``/``sheet``/``chainage_m`` only; ``make_demo`` adds the rest).
    """
    target = 1_808_000_000
    base = sum(r[4] for _, a, b in M.REACHES for r in _reach_rows(a, b, 1.0))
    struct_total = sum(r[6] for r in _structure_rows())
    mult = (target * 0.93 - struct_total) / base
    wb = Workbook()
    wb.remove(wb.active)
    totals, truths = [], []
    for letter, a, b in M.REACHES:
        ws = wb.create_sheet(f"Reach {letter} {M.fmt_ch(a)}-{M.fmt_ch(b)}")
        ws.append([f"Bill of Quantities - Reach {letter} (Km {M.fmt_ch(a)} to Km {M.fmt_ch(b)})"])
        ws.append(["S.No", "Item of work", "Unit", "Quantity", "Rate (Rs)", "Amount (Rs)"])
        rows = _reach_rows(a, b, mult)
        if letter == "A":  # planted: amount typed with an extra Rs 39.6 lakh (digit slip)
            k = next(i for i, r in enumerate(rows) if r[0].startswith("Dense bituminous"))
            rows[k][4] += 3_960_000
            truths.append({"key": "boq_line", "sheet": ws.title, "row_text": rows[k][0]})
        for i, r in enumerate(rows, 1):
            ws.append([i] + r)
        total = sum(r[4] for r in rows)
        stated = total
        if letter == "B":  # planted: stated total exceeds the sum by Rs 1.25 crore
            stated = total + 12_500_000
            truths.append({"key": "boq_total_reach", "sheet": ws.title, "stated": stated, "sum": total})
        ws.append(["", f"Total - Reach {letter} (Km {M.fmt_ch(a)} to {M.fmt_ch(b)})", "", "", "", stated])
        _style(ws, [7, 58, 8, 14, 14, 18], 2)
        ws["A1"].font = Font(bold=True, size=12)
        totals.append((f"Reach {letter} (Km {M.fmt_ch(a)} to {M.fmt_ch(b)})", stated))
    ws = wb.create_sheet("Bridges and Culverts")
    ws.append(["Bill of Quantities - Structures"])
    ws.append(["S.No", "Structure", "Chainage", "Span / size", "Unit", "Quantity", "Rate (Rs)", "Amount (Rs)"])
    srows = _structure_rows()
    for i, r in enumerate(srows, 1):
        ws.append([i] + r)
    stot = sum(r[6] for r in srows)
    ws.append(["", "Total - Structures", "", "", "", "", "", stot])
    _style(ws, [7, 24, 12, 16, 8, 10, 14, 18], 2)
    ws["A1"].font = Font(bold=True, size=12)
    totals.append(("Bridges, culverts and underpasses (Km 10+650 to Km 21+450)", stot))
    prov = target - sum(v for _, v in totals)
    prov = round(prov, -3)
    totals.append(("Utility shifting and provisional sums (Km 10+000 to Km 22+000)", prov))
    ws = wb.create_sheet("Summary", 0)
    ws.append(["Abstract of Cost - Four-laning of Demo Corridor (fictional sample)"])
    ws.append(["S.No", "Component", "Amount (Rs)"])
    for i, (n, v) in enumerate(totals, 1):
        ws.append([i, n, v])
    sum_rows = sum(v for _, v in totals)
    stated = 1_850_000_000  # equals the DPR summary (Rs 185.00 crore) but 4.2 crore above the rows (planted)
    ws.append(["", "Total civil cost (Km 10+000 to Km 22+000)", stated])
    truths.append({"key": "boq_total_summary", "sheet": "Summary", "stated": stated, "sum": sum_rows})
    ws.append(["", "Contingencies at 3 per cent", round(stated * 0.03)])
    ws.append(["", "Total project cost including contingencies", stated + round(stated * 0.03)])
    _style(ws, [7, 66, 20], 2)
    ws["A1"].font = Font(bold=True, size=12)
    wb.properties.created = wb.properties.modified = FIXED_DATE
    wb.properties.creator = "DPR Drishti sample generator"
    wb.save(path)
    return truths
