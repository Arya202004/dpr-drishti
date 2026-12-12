"""Writer for the fictional Detailed Project Report PDF.

@module   server.demo._dpr
@layer    api
@stability stable

A 17-page report with ruled tables (structures, widening, curves, cost abstract), built with the same numbers
as the other sample files (:mod:`server.demo._model`). Where the report disagrees with itself or with the
other documents, the disagreement is intentional and is listed in ``ground_truth.json``.
"""

from __future__ import annotations

import datetime as dt
import pathlib
from typing import Sequence

from fpdf import FPDF
from fpdf.enums import TableCellFillMode

from . import _model as M

FOOT = "Demo DPR - synthetic example, not a real project - page {n}"
TITLE = "Four-laning of Demo Corridor, NH-XX (synthetic example)"

# Cost abstract (Rs): item, unit, quantity, rate. The sub-base amount below is the planted slip.
COST_ROWS = [
    ("Earthwork in embankment, Km 10+000 to 14+200", "cum", 120000, 250, 30000000),
    ("Granular sub-base, Km 14+200 to 18+600", "cum", 45000, 1800, 85000000),  # 45000 x 1800 = 81000000
    ("Wet mix macadam, Km 10+000 to 22+000", "cum", 30000, 2200, 66000000),
    ("Dense bituminous macadam, Km 10+000 to 22+000", "cum", 9500, 9800, 93100000),
    ("Bituminous concrete, Km 10+000 to 22+000", "cum", 5200, 10500, 54600000),
    ("Pipe culverts (7 nos)", "nos", 7, 450000, 3150000),
]
COST_TOTAL_STATED = 340000000  # the rows add up to 331850000


class Report(FPDF):
    """A4 report with a fixed footer; ``n`` counts pages for the footer text."""

    def footer(self) -> None:
        """Print the sample footer on every page."""
        self.set_y(-14)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(90, 90, 90)
        self.cell(0, 6, FOOT.format(n=self.page_no()), align="C")
        self.set_text_color(0, 0, 0)


def _h(pdf: Report, text: str) -> None:
    """Chapter heading."""
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 17)
    pdf.multi_cell(0, 10, text, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    pdf.set_font("Helvetica", "", 11)


def _p(pdf: Report, text: str) -> None:
    """Body paragraph."""
    pdf.set_font("Helvetica", "", 11)
    pdf.multi_cell(0, 6, text, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2.5)


def _t(pdf: Report, rows: Sequence[Sequence[object]], widths: Sequence[float], right_from: int = 99) -> None:
    """Ruled table; the first row is the header. Columns from ``right_from`` are right-aligned."""
    pdf.set_font("Helvetica", "", 9.5)
    aligns = tuple("RIGHT" if i >= right_from else "LEFT" for i in range(len(widths)))
    with pdf.table(
        col_widths=tuple(widths),
        text_align=aligns,
        line_height=6.2,
        width=sum(widths),
        cell_fill_mode=TableCellFillMode.NONE,
        borders_layout="ALL",
    ) as t:
        for r in rows:
            row = t.row()
            for c in r:
                row.cell(str(c))
    pdf.ln(4)


def _contents(pdf: Report) -> None:
    """Table of contents page (plain lines)."""
    _h(pdf, "Contents")
    for line in (
        "Executive Summary",
        "Chapter 1 - Introduction",
        "Chapter 2 - Traffic Survey and Projections",
        "Chapter 3 - Geometric Design",
        "Chapter 4 - Pavement Design",
        "Chapter 5 - Structures",
        "Chapter 5A - Widening Schedule",
        "Chapter 6 - Cost Estimate",
        "Chapter 7 - Implementation Schedule",
        "Chapter 8 - Drainage and Hydrology",
        "Chapter 9 - Land Acquisition and Utilities",
        "Chapter 10 - Road Safety and Road Furniture",
        "Chapter 11 - Environmental and Social Safeguards",
        "Annexure A - List of Drawings",
    ):
        _p(pdf, line)


def build_dpr(path: pathlib.Path) -> None:
    """Write ``demo_dpr.pdf``.

    Args:
        path: Output PDF path.
    """
    pdf = Report(orientation="P", unit="mm", format="A4")
    pdf.set_margins(20, 18, 20)
    pdf.set_auto_page_break(True, 18)
    pdf.set_creation_date(dt.datetime(2026, 3, 14, 10, 0, 0, tzinfo=dt.timezone.utc))
    pdf.set_title("Detailed Project Report - Demo Corridor (fictional sample)")
    pdf.set_author("DPR Drishti sample generator")

    pdf.add_page()
    pdf.set_y(70)
    pdf.set_font("Helvetica", "B", 24)
    pdf.multi_cell(0, 12, "Detailed Project Report", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "B", 15)
    pdf.multi_cell(0, 9, TITLE, align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 12)
    pdf.multi_cell(0, 8, "Km 10+000 to Km 22+000, Hybrid Annuity Mode", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(18)
    pdf.set_font("Helvetica", "I", 10)
    pdf.multi_cell(
        0, 6,
        "This document is a fictional sample created to demonstrate DPR Drishti. It contains deliberate "
        "inconsistencies. No part of it describes a real project.",
        align="C", new_x="LMARGIN", new_y="NEXT",
    )

    _contents(pdf)

    _h(pdf, "Executive Summary")
    _p(pdf, "The project proposes four-laning of the Demo Corridor from Km 10+000 to Km 22+000, a total length of "
            "12.000 km, with a paved shoulder of 1.5 m on both sides.")
    _p(pdf, "The design speed adopted is 100 km/h for the entire stretch. The carriageway width is 7.5 m per "
            "direction with a central median of 4.5 m.")
    _p(pdf, "The design life of the pavement is 20 years. The total civil cost is Rs 185.00 crore including "
            "contingencies.")
    _p(pdf, "The corridor includes 1 major bridge at Km 12+350, 1 minor bridge at Km 15+600, 6 pipe culverts, "
            "2 box culverts, 1 vehicular underpass and 1 pedestrian underpass.")

    _h(pdf, "Chapter 1 - Introduction")
    _p(pdf, "1.1 Background. The existing two-lane road carries heavy commercial traffic between the industrial "
            "cluster and the port. Widening is required to relieve congestion and improve safety.")
    _p(pdf, "1.2 Project stretch. The project stretch starts at Km 10+000 and ends at Km 21+200, a length of "
            "11.200 km.")
    _p(pdf, "1.3 Terrain. The terrain is plain with a few low rolling sections between Km 15+000 and Km 17+000.")
    _p(pdf, "1.4 Submission. This report is submitted together with the technical schedules, the bill of "
            "quantities, the drawing set and the surveyed alignment file listed in Annexure A.")

    _h(pdf, "Chapter 2 - Traffic Survey and Projections")
    _p(pdf, "Classified volume counts were carried out for seven days at two locations. The average daily traffic "
            "in 2026 is 9,800 PCU. With an annual growth rate of 5.5 per cent the traffic in the opening year is "
            "estimated at 11,500 PCU and 28,400 PCU at the end of the design life.")
    _p(pdf, "The design life considered for traffic projections is 15 years. Axle load surveys indicate a vehicle "
            "damage factor of 4.2 for commercial vehicles.")
    _t(pdf, [("Vehicle category", "ADT 2026 (PCU)"), ("Car and jeep", 2650), ("Two-wheeler", 520), ("Bus", 1140),
             ("Light commercial vehicle", 880), ("Truck (2 and 3 axle)", 3080), ("Multi-axle vehicle", 1150),
             ("Tractor and other", 380), ("Total", 9800)], (90, 40), right_from=1)

    _h(pdf, "Chapter 3 - Geometric Design")
    _p(pdf, "3.1 Design speed. The design speed for the plain terrain sections is 80 km/h, with a ruling minimum "
            "radius of 250 m.")
    _p(pdf, "3.2 Cross section. The carriageway is 7.0 m wide per direction with a 1.5 m paved shoulder and a "
            "4.5 m median. The right of way is 45 m.")
    _p(pdf, "3.3 Horizontal alignment. The alignment follows the existing road with improvements at Km 14+200 and "
            "Km 18+600 to meet minimum radius requirements. The curve data are tabulated below.")
    rows = [("Curve no.", "Mid-curve chainage (km)", "Radius R (m)", "Deflection angle (deg)", "Length of curve (m)")]
    for c in M.CURVES:
        length = 520 if c.no == 5 else round(c.length)  # planted: true length is about 460 m
        rows.append((c.no, M.fmt_ch(c.mid), c.radius, round(c.deflection_deg, 1), length))
    _t(pdf, rows, (22, 42, 28, 40, 34), right_from=1)

    _h(pdf, "Chapter 4 - Pavement Design")
    _p(pdf, "The subgrade CBR adopted for design is 8 per cent based on soaked laboratory tests on samples "
            "collected at 500 m intervals. A flexible pavement is proposed with 40 mm bituminous concrete, 70 mm "
            "dense bituminous macadam, 250 mm wet mix macadam and 200 mm granular sub-base.")
    _p(pdf, "The design traffic is 62 msa for the design life.")
    _p(pdf, "Test results show an average CBR of 6 per cent for the stretch Km 16+000 to Km 20+000.")
    _t(pdf, [("Layer", "Thickness (mm)"), ("Bituminous concrete", 40), ("Dense bituminous macadam", 70),
             ("Wet mix macadam", 250), ("Granular sub-base", 200), ("Total pavement thickness", 560)],
       (90, 40), right_from=1)

    _h(pdf, "Chapter 5 - Structures")
    _p(pdf, "The proposed structures along the corridor are listed below.")
    rows = [("S.No", "Type", "Chainage", "Span / size", "Remarks")]
    n = 0
    for s in M.STRUCTURES:
        if s.ch == 20_300:  # planted: the box culvert at 20+300 is in the schedule but missing here
            continue
        n += 1
        rows.append((n, s.kind, M.fmt_ch(s.ch), s.size, s.remark))
    _t(pdf, rows, (14, 46, 26, 34, 36))

    _h(pdf, "Chapter 5A - Widening Schedule")
    _p(pdf, "Widening proposals by reach are tabulated below.")
    rows = [("S.No", "From (km)", "To (km)", "Length (m)", "Proposal")]
    for i, (a, b, _true, printed, kind) in enumerate(M.WIDENING, 1):
        rows.append((i, M.fmt_ch(a), M.fmt_ch(b), printed, kind))
    _t(pdf, rows, (14, 28, 28, 28, 56))

    _h(pdf, "Chapter 6 - Cost Estimate")
    _p(pdf, "The abstract of civil cost is given below (amounts in Rs). The detailed bill of quantities is "
            "submitted separately.")
    rows = [("S.No", "Item", "Unit", "Quantity", "Rate", "Amount")]
    for i, (item, unit, q, r, a) in enumerate(COST_ROWS, 1):
        rows.append((i, item, unit, q, r, a))
    rows.append(("", "Total civil cost", "", "", "", COST_TOTAL_STATED))
    _t(pdf, rows, (11, 66, 12, 22, 22, 33), right_from=3)
    _p(pdf, "The works are phased over a construction period of 30 months including the monsoon seasons.")

    _h(pdf, "Chapter 7 - Implementation Schedule")
    _p(pdf, "The construction period is 24 months from the appointed date. Land acquisition is expected to be "
            "completed within 6 months. The project will be executed in Hybrid Annuity Mode.")
    _t(pdf, [("Milestone", "Month"), ("Appointed date", 0), ("Land acquisition complete", 6),
             ("Structures complete", 16), ("Pavement complete", 22), ("Completion", 24)], (90, 30), right_from=1)

    _h(pdf, "Chapter 8 - Drainage and Hydrology")
    _p(pdf, "Cross drainage is designed for a 50 year return period flood. Existing culverts are retained where "
            "their waterway is adequate and extended on both sides; the remainder are replaced. Side drains are "
            "lined RCC drains on both sides in built-up reaches and unlined elsewhere. Outfalls are provided at "
            "every low point.")
    _p(pdf, "Catchment areas were delineated from survey sheets and checked on site. The major bridge at "
            "Km 12+350 crosses the only perennial stream on the corridor.")

    _h(pdf, "Chapter 9 - Land Acquisition and Utilities")
    _p(pdf, "The existing right of way varies between 15 m and 17 m in the built-up reaches. A right of way of "
            "60 m is proposed for the four-lane section, requiring acquisition of additional land along most of "
            "the corridor.")
    rows = [("Habitation", "From (km)", "To (km)", "Existing ROW (m)")]
    for name, a, b, row in M.VILLAGES:
        rows.append((name, M.fmt_ch(a), M.fmt_ch(b), row))
    _t(pdf, rows, (60, 34, 34, 40), right_from=3)
    _p(pdf, "Overhead power lines and buried water mains at the habitations listed above will be shifted before "
            "construction; the cost is carried as a provisional sum in the bill of quantities.")

    _h(pdf, "Chapter 10 - Road Safety and Road Furniture")
    _p(pdf, "A metal beam crash barrier is provided on embankments higher than 3 m and at the approaches of "
            "structures. Signs, road markings and reflective studs follow the standard layouts. Pedestrian "
            "underpass and service roads are provided at the habitations to separate local and through traffic.")

    _h(pdf, "Chapter 11 - Environmental and Social Safeguards")
    _p(pdf, "Trees to be felled will be compensated by plantation at a ratio of 1 to 10 along the median and the "
            "service roads. Dust and noise control measures apply during construction. Affected persons will be "
            "compensated as per the applicable resettlement policy.")

    _h(pdf, "Annexure A - List of Drawings")
    _p(pdf, "The following drawings accompany this report.")
    _t(pdf, [("Drawing no.", "Title", "Chainage range"),
             ("DRG-PP-01", "Plan and profile", "10+000 to 16+000"),
             ("DRG-PP-02", "Plan and profile", "16+400 to 22+000"),
             ("DRG-GAD-12350", "GAD of major bridge", "12+350")], (40, 70, 50))
    pdf.output(str(path))

