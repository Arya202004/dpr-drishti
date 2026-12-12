"""Seeded-defect corpus generator for the DPR review engine.

@module    tests.corpus.make_corpus
@layer     verify
@stability stable

Builds, from a fixed random seed, a set of synthetic Detailed Project Reports (PDF), BOQ workbooks and
technical schedules (XLSX). Every case is either *clean* or carries exactly one planted defect of a named
class, so precision and recall can be counted per class by :mod:`tests.corpus.score`.

The documents deliberately vary in layout (font family and size, heading style, table style, page furniture,
chainage notation, money units, optional contents page) so the engine is not tuned to one template. The text is
invented; no real project, person or confidential material is used.

Usage::

    python tests/corpus/make_corpus.py [--out DIR] [--seed N]

Output: ``DIR/<case>/<files>`` plus ``DIR/manifest.json`` listing every case, its files and its planted class.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import random
import shutil
from typing import Any, Dict, List, Optional, Tuple

from fpdf import FPDF
from fpdf.enums import TableBordersLayout
from openpyxl import Workbook

HERE = pathlib.Path(__file__).resolve().parent
DEFAULT_OUT = HERE / "generated"

# Defect classes (the keys used in the manifest and by the scorer) with a one-line description.
CLASSES: Dict[str, str] = {
    "boq_line": "BOQ line amount differs from quantity x rate",
    "boq_total": "Stated BOQ total differs from the sum of its lines",
    "chainage_gap": "Gap between consecutive reaches in a table",
    "chainage_overlap": "Overlap between consecutive reaches in a table",
    "chainage_reversed": "'To' chainage smaller than 'From' chainage",
    "row_length": "Reach length differs from the chainage difference",
    "project_length": "Stated project length differs from the chainage extent",
    "extent_conflict": "Start / end chainage differs between two places in the text",
    "struct_count": "Structure count in the summary differs from the structures table",
    "unit_slip": "Cost stated with a lakh / crore / million slip",
    "cost_conflict": "Civil cost in the text differs from the BOQ total",
    "param_speed": "Design speed given two different values",
    "param_width": "Carriageway width given two different values",
    "param_life": "Design life given two different values",
    "param_cbr": "Subgrade CBR given two different values",
    "sched_shift": "Schedule structure chainage shifted against the DPR",
    "sched_dropped": "Structure in the DPR missing from the schedule",
    "sched_added": "Structure only in the schedule",
    "sched_type": "Structure type differs between DPR and schedule",
    "sched_span": "Structure span differs between DPR and schedule",
    "missing_chapter": "A chapter of the usual DPR outline is absent",
}

CHAPTERS = [
    (1, "Introduction"),
    (2, "Engineering Surveys and Investigations"),
    (3, "Socio-Economic Profile of the Project Influence Area"),
    (4, "Design Standards"),
    (5, "Traffic Analysis and Forecasting"),
    (6, "Improvement Proposals and Preliminary Design"),
    (7, "Rate Analysis"),
    (8, "Project Cost Estimate"),
    (9, "Land Acquisition"),
]
STRUCT_TYPES = ["Pipe culvert", "Box culvert", "Slab culvert", "Minor bridge", "Major bridge"]
STATES = ["Gujarat", "Rajasthan", "Odisha", "Karnataka", "Bihar", "Maharashtra", "Telangana", "Assam"]
BOQ_ITEMS = [
    ("Earthwork in embankment", "cum", 180),
    ("Granular sub-base", "cum", 1750),
    ("Wet mix macadam", "cum", 2150),
    ("Dense bituminous macadam", "cum", 9600),
    ("Bituminous concrete", "cum", 10400),
    ("Cement concrete in drains", "cum", 5600),
    ("Road signs and markings", "sqm", 950),
    ("Metal beam crash barrier", "rmt", 3100),
]


# --------------------------------------------------------------------------------------------------
# Project model
# --------------------------------------------------------------------------------------------------
def fmt_ch(m: int, style: str = "plain") -> str:
    """Format metres as a chainage string in the requested notation.

    Args:
        m: Chainage in metres.
        style: 'plain' (12+350), 'km' (Km 12+350), 'slash' (12/350) or 'ch' (Ch. 12+350).

    Returns:
        The formatted chainage.
    """
    base = f"{m // 1000}+{m % 1000:03d}"
    if style == "slash":
        return f"{m // 1000}/{m % 1000:03d}"
    if style == "km":
        return "Km " + base
    if style == "ch":
        return "Ch. " + base
    return base


def make_project(rng: random.Random, small_cost: bool = False) -> Dict[str, Any]:
    """Draw a self-consistent synthetic project (extent, reaches, structures, BOQ, parameters).

    Args:
        rng: Seeded generator.
        small_cost: When True the civil cost is below Rs 100 crore (a common NH two-lane case).

    Returns:
        A project dict; defect injectors later alter copies of the fields they plant a defect in.
    """
    start = rng.randrange(5, 300) * 1000
    length = rng.randrange(80, 240) * 100  # 8.0 .. 23.9 km
    end = start + length
    c1 = round((start + length * rng.uniform(0.22, 0.42)) / 100) * 100  # reaches at least ~2 km long
    c2 = round((start + length * rng.uniform(0.58, 0.8)) / 100) * 100
    bounds = [start, c1, c2, end]
    reaches = [(bounds[i], bounds[i + 1], bounds[i + 1] - bounds[i]) for i in range(3)]
    structs: List[Dict[str, Any]] = []
    used: List[int] = []
    for typ, n in [("Pipe culvert", rng.randrange(5, 9)), ("Box culvert", rng.randrange(4, 7)),
                   ("Minor bridge", rng.randrange(1, 3)), ("Major bridge", rng.randrange(0, 2))]:
        for _ in range(n):
            for _try in range(50):
                c = rng.randrange(start + 300, end - 300, 50)
                if all(abs(c - u) > 400 for u in used):
                    used.append(c)
                    span = {"Pipe culvert": "1 x 1.2 m", "Box culvert": f"{rng.choice([1, 2])} x {rng.choice([2.0, 3.0, 4.0])} m",
                            "Minor bridge": f"1 x {rng.choice([12, 15, 18])} m", "Major bridge": f"{rng.choice([3, 4])} x {rng.choice([30, 40])} m"}[typ]
                    structs.append({"type": typ, "ch": c, "span": span})
                    break
    structs.sort(key=lambda s: s["ch"])
    target_cr = rng.uniform(24, 92) if small_cost else rng.uniform(130, 420)
    lines = []
    shares = [rng.uniform(0.6, 1.4) for _ in range(6)]
    k = sum(shares)
    for (desc, unit, rate), sh in zip(rng.sample(BOQ_ITEMS, 6), shares):
        rate = int(rate * rng.uniform(0.9, 1.15))
        qty = max(10, int(target_cr * 1e7 * sh / k / rate))
        lines.append({"desc": desc, "unit": unit, "qty": qty, "rate": rate, "amount": qty * rate})
    return {
        "name": f"{rng.choice(['Four-laning', 'Two-laning with paved shoulders', 'Strengthening and widening'])} of "
                f"{rng.choice(['Alpha', 'Beta', 'Gamma', 'Delta', 'Sigma', 'Omega'])} Corridor, NH-{rng.randrange(2, 99)}",
        "state": rng.choice(STATES),
        "start": start, "end": end, "reaches": reaches, "structs": structs, "lines": lines,
        "speed": rng.choice([80, 100, 60]), "cbr": rng.choice([5, 6, 8, 10]), "life": rng.choice([15, 20]),
        "width": rng.choice([7.0, 7.5, 10.5]), "msa": rng.choice([42, 62, 85, 110]),
        "stated_len": length / 1000.0, "stated_total": None, "summary_counts": None, "chapters": [c[0] for c in CHAPTERS],
        "cost_style": "crore", "total_override": None, "ext_text": None, "life_traffic": None, "speed_ch": None,
        "width_ch": None, "cbr_test": None, "tab_reaches": None, "service": None,
        "phr": {k: rng.randrange(3) for k in ("speed", "width", "life", "cost")},
    }


def total_rs(p: Dict[str, Any]) -> int:
    """Sum of the BOQ line amounts in rupees."""
    return sum(l["amount"] for l in p["lines"])


def money_text(rs: float, style: str) -> str:
    """Render a rupee amount in the notation chosen for the document.

    Args:
        rs: Amount in rupees.
        style: 'crore', 'lakh', 'million', 'rupees' or 'inr_crore'.

    Returns:
        Text such as 'Rs 62.40 crore' or 'INR 624.00 million'.
    """
    if style == "lakh":
        return f"Rs. {rs / 1e5:,.0f} lakh"
    if style == "million":
        return f"INR {rs / 1e6:,.2f} million"
    if style == "rupees":
        s = f"{int(round(rs)):d}"
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        return "Rs " + ",".join(parts + [tail])
    if style == "inr_crore":
        return f"INR {rs / 1e7:.2f} crore"
    return f"Rs {rs / 1e7:.2f} crore"


# --------------------------------------------------------------------------------------------------
# PDF rendering
# --------------------------------------------------------------------------------------------------
class Style:
    """Layout choices for one generated PDF (font, headings, tables, page furniture)."""

    def __init__(self, rng: random.Random) -> None:
        """Pick a random but reproducible layout.

        Args:
            rng: Seeded generator.
        """
        self.font = rng.choice(["helvetica", "times", "courier"])
        self.size = rng.choice([9.5, 10, 11, 12]) if self.font != "courier" else rng.choice([9, 10])
        self.heading = rng.choice(["chapter", "numbered", "upper"])
        self.table = rng.choice(["grid", "lines", "none", "minimal"])
        self.margin = rng.choice([14, 18, 22])
        self.footer = rng.choice(["page", "dash", "none"])
        self.header = rng.choice([True, False])
        self.toc = rng.choice([True, False])
        self.ch_style = rng.choice(["plain", "km", "ch"])
        self.sections = rng.choice([True, False])


LAYOUTS = {
    "grid": TableBordersLayout.ALL,
    "lines": TableBordersLayout.HORIZONTAL_LINES,
    "none": TableBordersLayout.NONE,
    "minimal": TableBordersLayout.MINIMAL,
}


class Report(FPDF):
    """FPDF subclass adding a running header/footer according to a :class:`Style`."""

    def __init__(self, st: Style, title: str) -> None:
        """Create the document.

        Args:
            st: Layout choices.
            title: Short project title for the running header.
        """
        super().__init__(format="A4")
        self.st, self.short = st, title[:60]
        self.set_margins(st.margin, st.margin + 4, st.margin)
        self.set_auto_page_break(True, 18)

    def header(self) -> None:
        """Running header (optional)."""
        if self.st.header and self.page_no() > 1:
            self.set_font(self.st.font, "I", 8)
            self.cell(0, 6, self.short, new_x="LMARGIN", new_y="NEXT")
            self.set_font(self.st.font, "", self.st.size)

    def footer(self) -> None:
        """Page number furniture (optional, two spellings)."""
        if self.st.footer == "none":
            return
        self.set_y(-12)
        self.set_font(self.st.font, "", 8)
        txt = f"Page {self.page_no()}" if self.st.footer == "page" else f"- {self.page_no()} -"
        self.cell(0, 6, txt, align="C")


def heading(pdf: Report, num: int, title: str) -> None:
    """Write a chapter heading in the document's heading style (always on a new page)."""
    pdf.add_page()
    pdf.set_font(pdf.st.font, "B", pdf.st.size + 4)
    text = {"chapter": f"Chapter {num} - {title}", "numbered": f"{num}. {title}", "upper": f"{num} {title.upper()}"}[pdf.st.heading]
    pdf.cell(0, 9, text, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(pdf.st.font, "", pdf.st.size)


def para(pdf: Report, text: str, bold: bool = False) -> None:
    """Write a body paragraph."""
    pdf.set_font(pdf.st.font, "B" if bold else "", pdf.st.size)
    pdf.multi_cell(0, 5.2, text, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1.5)


def section(pdf: Report, num: str, title: str, text: str) -> None:
    """Write a numbered section (heading line plus text) when the style uses sections, else plain text."""
    if pdf.st.sections:
        pdf.set_font(pdf.st.font, "B", pdf.st.size + 1)
        pdf.cell(0, 6, f"{num} {title}", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font(pdf.st.font, "", pdf.st.size)
    para(pdf, text)


def table(pdf: Report, rows: List[List[Any]], widths: Optional[List[int]] = None, caption: str = "") -> None:
    """Render a table in the document's table style; the first row is the header."""
    if caption:
        pdf.set_font(pdf.st.font, "B", pdf.st.size)
        pdf.cell(0, 6, caption, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(pdf.st.font, "", pdf.st.size - 0.5)
    with pdf.table(rows, borders_layout=LAYOUTS[pdf.st.table], col_widths=widths, text_align="LEFT",
                   first_row_as_headings=True, line_height=5.5) as _t:
        pass
    pdf.ln(3)
    pdf.set_font(pdf.st.font, "", pdf.st.size)


PHRASES = {
    # kind -> variants; the last variant is worded in a way the engine's lexicon does not read (an honest limit).
    "speed": ["The design speed adopted is {v} km/h for the entire stretch.", "Design speed: {v} km/h.",
              "The road is planned for a design speed of {v} km/h.", "A speed of {v} km/h has been adopted in design."],
    "width": ["The carriageway width is {v} m per direction with a central median of 4.5 m.",
              "Carriageway width of {v} m per direction is provided with a 4.5 m median.",
              "Each direction has a carriageway of {v} m.", "Each direction is {v} m wide between kerbs."],
    "life": ["The design life of the pavement is {v} years.", "Pavement design life: {v} years.",
             "The pavement is designed for a design period of {v} years.", "The pavement is expected to serve for {v} years."],
    "cost": ["The total civil cost is {v} including contingencies.", "Civil construction cost: {v}.",
             "The estimated cost of civil works is {v}.", "The works are estimated to cost about {v}."],
}


def say(kind: str, variant: int, value: Any) -> str:
    """One sentence stating a parameter in the wording selected for the document.

    Args:
        kind: 'speed', 'width', 'life' or 'cost'.
        variant: Index into :data:`PHRASES` (3 is a wording the engine's lexicon cannot read).
        value: The number (or money text) to state.

    Returns:
        The sentence.
    """
    return PHRASES[kind][variant].format(v=value)


def render_dpr(p: Dict[str, Any], st: Style, path: pathlib.Path) -> None:
    """Render a project dict into a PDF.

    Args:
        p: Project (possibly carrying planted defects in its override fields).
        st: Layout choices.
        path: Output file.
    """
    pdf = Report(st, p["name"])
    cs = st.ch_style
    c = lambda m: fmt_ch(m, cs)  # noqa: E731 - tiny local formatter
    ext = p["ext_text"] or (p["start"], p["end"])
    total = total_rs(p)
    stated = p["stated_total"] if p["stated_total"] is not None else total
    sc = p["summary_counts"] or {}
    n_by = {t: sum(1 for s in p["structs"] if s["type"] == t) for t in STRUCT_TYPES}
    chapters = [(n, t) for n, t in CHAPTERS if n in p["chapters"]]

    pdf.add_page()
    pdf.set_font(st.font, "B", 20)
    pdf.multi_cell(0, 10, "Detailed Project Report", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(st.font, "B", 14)
    pdf.multi_cell(0, 8, p["name"], new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(st.font, "", st.size)
    pdf.multi_cell(0, 6, f"{c(p['start'])} to {c(p['end'])}, State of {p['state']}", new_x="LMARGIN", new_y="NEXT")
    pdf.multi_cell(0, 6, "Synthetic example for software testing. Not a real project.", new_x="LMARGIN", new_y="NEXT")

    if st.toc:
        pdf.add_page()
        pdf.set_font(st.font, "B", 14)
        pdf.cell(0, 8, "Table of Contents", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font(st.font, "", st.size)
        for i, (n, t) in enumerate(chapters):
            pdf.cell(0, 6, f"{n}. {t} " + "." * 40 + f" {4 + i * 2}", new_x="LMARGIN", new_y="NEXT")

    pdf.add_page()
    pdf.set_font(st.font, "B", st.size + 4)
    pdf.cell(0, 9, "Executive Summary", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(st.font, "", st.size)
    para(pdf, f"The project proposes {p['name'].split(',')[0].lower()} from {c(ext[0])} to {c(ext[1])}, "
              f"a total length of {p['stated_len']:.3f} km, with a paved shoulder of 1.5 m on both sides.")
    ph = p["phr"]
    para(pdf, say("speed", ph["speed"], p["speed"]) + " " + say("width", ph["width"], f"{p['width']:g}"))
    para(pdf, say("life", ph["life"], p["life"]) + " " + say("cost", ph["cost"], money_text(stated, p["cost_style"])))
    cnt = lambda t: sc.get(t, n_by[t])  # noqa: E731
    para(pdf, f"The corridor includes {cnt('Major bridge')} major bridge(s), {cnt('Minor bridge')} minor bridge(s), "
              f"{cnt('Box culvert')} box culverts and {cnt('Pipe culvert')} pipe culverts.")

    for n, t in chapters:
        heading(pdf, n, t)
        if n == 1:
            section(pdf, "1.1", "Background", "The existing road carries heavy commercial traffic between the industrial cluster and the port. "
                    "Widening is required to relieve congestion and improve safety.")
            section(pdf, "1.2", "Project stretch", f"The project stretch starts at {c(p['start'])} and ends at {c(p['end'])}, "
                    f"a length of {(p['end'] - p['start']) / 1000:.3f} km.")
        elif n == 2:
            section(pdf, "2.1", "Terrain", f"The terrain is plain with a few rolling sections between {c(p['start'] + 3000)} and {c(p['start'] + 5000)}.")
            section(pdf, "2.2", "Soil", f"The subgrade CBR adopted for design is {p['cbr']} per cent based on soaked laboratory tests. "
                    f"Test results show an average CBR of {p['cbr_test'] or p['cbr']} per cent for the stretch {c(p['start'] + 4000)} to {c(p['start'] + 8000)}.")
        elif n == 3:
            section(pdf, "3.1", "District profile", "The project influence area covers two districts with a combined population of about 2.4 million. "
                    "Agriculture and small industry dominate the local economy.")
        elif n == 4:
            section(pdf, "4.1", "Design speed", f"The design speed for the plain terrain sections is {p['speed_ch'] or p['speed']} km/h, "
                    "with a ruling minimum radius of 250 m.")
            section(pdf, "4.2", "Cross section", f"The carriageway is {p['width_ch'] or p['width']:g} m wide per direction with a 1.5 m paved shoulder "
                    "and a 4.5 m median. The right of way is 45 m.")
        elif n == 5:
            section(pdf, "5.1", "Traffic", "Classified volume counts were carried out for seven days at two locations. The average daily traffic in 2026 is "
                    "9,800 PCU. With an annual growth rate of 5.5 per cent the traffic is projected over the design life.")
            section(pdf, "5.2", "Design traffic", f"The design life considered for traffic projections is {p['life_traffic'] or p['life']} years. "
                    f"The design traffic is {p['msa']} msa for the design life.")
        elif n == 6:
            section(pdf, "6.1", "Widening schedule", "Widening proposals by reach are tabulated below.")
            reaches = p["tab_reaches"] or p["reaches"]
            rows = [["S.No", "From (km)", "To (km)", "Length (m)", "Proposal"]]
            for i, (a, b, ln) in enumerate(reaches, 1):
                rows.append([str(i), c(a), c(b), str(ln), "Two lane to four lane"])
            table(pdf, rows, [14, 36, 36, 30, 60], "Table 6.1 Widening schedule")
            if p["service"]:
                rows = [["S.No", "From (km)", "To (km)", "Length (m)", "Proposal"]]
                for i, (a, b) in enumerate(p["service"], 1):
                    rows.append([str(i), c(a), c(b), str(b - a), "Service road"])
                table(pdf, rows, [14, 36, 36, 30, 60], "Table 6.1A Service road reaches")
            section(pdf, "6.2", "Structures", "The proposed structures along the corridor are listed below.")
            rows = [["S.No", "Type", "Chainage", "Span / size", "Remarks"]]
            for i, s in enumerate(p["structs"], 1):
                rows.append([str(i), s["type"], c(s["ch"]), s["span"], "New"])
            table(pdf, rows, [14, 40, 36, 40, 40], "Table 6.2 Structures schedule")
        elif n == 7:
            para(pdf, "Rates are adopted from the current schedule of rates with a 10 per cent allowance for contractor profit and overheads.")
        elif n == 8:
            para(pdf, "The abstract of civil cost is given below (amounts in Rs).")
            rows = [["S.No", "Item", "Unit", "Quantity", "Rate", "Amount"]]
            for i, l in enumerate(p["lines"], 1):
                rows.append([str(i), l["desc"], l["unit"], str(l["qty"]), str(l["rate"]), str(l["amount"])])
            tot = p["total_override"] if p["total_override"] is not None else total
            rows.append(["", "Total civil cost", "", "", "", str(tot)])
            table(pdf, rows, [14, 62, 16, 26, 24, 40], "Table 8.1 Abstract of civil cost")
            para(pdf, f"The total civil cost is {money_text(stated, p['cost_style'])}.")
        elif n == 9:
            para(pdf, "Land acquisition of 38.5 ha is required, largely for service roads and junction improvements.")
    pdf.output(str(path))


# --------------------------------------------------------------------------------------------------
# Workbooks
# --------------------------------------------------------------------------------------------------
def write_boq(p: Dict[str, Any], path: pathlib.Path, rng: random.Random, total_override: Optional[int] = None,
              bad_line: Optional[int] = None) -> None:
    """Write a BOQ abstract workbook from the project's lines.

    Args:
        p: Project.
        path: Output file.
        rng: Seeded generator (column naming variant).
        total_override: Stated total in rupees (a planted total mismatch).
        bad_line: Index of a line whose amount is altered (a planted quantity x rate mismatch).
    """
    hdr = rng.choice([["Sr. No.", "Quantity", "Unit", "Description of Item", "Rate", "Per", "Amount"],
                      ["S.No", "Item of work", "Unit", "Qty", "Rate (Rs)", "Amount (Rs)"]])
    wb = Workbook()
    ws = wb.active
    ws.title = "Abstract"
    ws.append(["Name of Work: " + p["name"]])
    ws.append(["ABSTRACT OF COST"])
    ws.append([])
    ws.append(hdr)
    tot = 0
    for i, l in enumerate(p["lines"], 1):
        amt = l["amount"]
        if bad_line == i - 1:
            amt = int(amt * 1.18)
        tot += amt
        if len(hdr) == 7:
            ws.append([str(i), l["qty"], l["unit"], l["desc"], l["rate"], l["unit"], amt])
        else:
            ws.append([str(i), l["desc"], l["unit"], l["qty"], l["rate"], amt])
    stated = total_override if total_override is not None else tot  # a bad line alone must not also break the total
    ws.append(["", "", "", "Total", "", "", stated] if len(hdr) == 7 else ["", "Total", "", "", "", stated])
    wb.save(path)


def write_schedule(p: Dict[str, Any], path: pathlib.Path, style: str = "plain", drop: Optional[int] = None,
                   add: Optional[Tuple[str, int, str]] = None, shift: Optional[Tuple[int, int]] = None,
                   retype: Optional[Tuple[int, str]] = None, respan: Optional[Tuple[int, str]] = None) -> None:
    """Write a technical schedule of structures, optionally altered against the DPR.

    Args:
        p: Project holding the DPR structures.
        path: Output file.
        style: Chainage notation for the Chainage column.
        drop: Index of a DPR structure left out of the schedule.
        add: (type, chainage, span) of a structure present only in the schedule.
        shift: (index, metres) chainage shift of one structure.
        retype: (index, new type) type change of one structure.
        respan: (index, new span) span change of one structure.
    """
    wb = Workbook()
    ws = wb.active
    ws.title = "Structures"
    ws.append(["SCHEDULE OF STRUCTURES"])
    ws.append(["S.No", "Chainage", "Type of structure", "Span (m)"])
    rows = [dict(s) for s in p["structs"]]
    if shift:
        rows[shift[0]]["ch"] += shift[1]
    if retype:
        rows[retype[0]]["type"] = retype[1]
    if respan:
        rows[respan[0]]["span"] = respan[1]
    if drop is not None:
        rows.pop(drop)
    if add:
        rows.append({"type": add[0], "ch": add[1], "span": add[2]})
    rows.sort(key=lambda s: s["ch"])
    for i, s in enumerate(rows, 1):
        ws.append([i, fmt_ch(s["ch"], style), s["type"], s["span"]])
    wb.save(path)


# --------------------------------------------------------------------------------------------------
# Case construction
# --------------------------------------------------------------------------------------------------
def build_cases(seed: int) -> List[Dict[str, Any]]:
    """Define every case of the corpus (clean and seeded) without writing files.

    Args:
        seed: Master seed; each case derives its own generator from it so cases stay stable when others change.

    Returns:
        Case dicts ``{id, clean, cls, desc, kind, project, extras}`` in a fixed order.
    """
    cases: List[Dict[str, Any]] = []

    def new(cid: str, cls: Optional[str], desc: str, small: bool = False, **kw: Any) -> Dict[str, Any]:
        rng = random.Random(f"{seed}-{cid}")
        proj = make_project(rng, small)
        case = {"id": cid, "cls": cls, "clean": cls is None, "desc": desc, "project": proj, "rng": rng, "extras": {}, "kw": kw}
        cases.append(case)
        return case

    # ---- clean documents (18): layout, unit and notation variety, legitimate sub-stretches, small projects
    for i in range(18):
        c = new(f"clean_{i + 1:02d}", None, "clean document", small=(i % 3 == 0))
        p = c["project"]
        p["cost_style"] = ["crore", "lakh", "million", "rupees", "inr_crore"][i % 5]
        if i % 4 == 1:
            c["extras"]["schedule"] = {"style": ["plain", "km", "slash"][i % 3]}
        if i % 6 == 2:
            c["extras"]["boq"] = {}
        if i % 5 == 3:  # legitimate non-contiguous sub-stretches (service roads) inside the extent
            a = p["start"] + 1500
            p["service"] = [(a, a + 2400), (p["end"] - 4200, p["end"] - 1700)]

    # ---- BOQ arithmetic
    for i in range(3):
        c = new(f"boq_line_{i + 1}", "boq_line", "one BOQ line amount inflated", small=(i == 1))
        if i == 1:
            c["extras"]["boq"] = {"bad_line": 2}
        else:
            c["project"]["lines"][2 + i] = dict(c["project"]["lines"][2 + i], amount=int(c["project"]["lines"][2 + i]["amount"] * (1.2 + 0.1 * i)))
    for i in range(3):
        c = new(f"boq_total_{i + 1}", "boq_total", "stated BOQ total differs from the sum", small=(i == 2))
        if i == 1:
            c["extras"]["boq"] = {"total_override": int(total_rs(c["project"]) * 1.31)}
        else:
            c["project"]["total_override"] = int(total_rs(c["project"]) * (1.35 if i == 0 else 3.0))
            c["project"]["cost_style"] = "million" if i == 2 else "crore"

    # ---- chainage logic in the reaches table
    for i in range(2):
        c = new(f"chainage_gap_{i + 1}", "chainage_gap", "300 m gap between reaches")
        r = c["project"]["reaches"]
        c["project"]["tab_reaches"] = [r[0], (r[1][0] + 300, r[1][1], r[1][2] - 300), r[2]]
    for i in range(2):
        c = new(f"chainage_overlap_{i + 1}", "chainage_overlap", "300 m overlap between reaches")
        r = c["project"]["reaches"]
        c["project"]["tab_reaches"] = [r[0], (r[1][0] - 300, r[1][1], r[1][2] + 300), r[2]]
    for i in range(2):
        c = new(f"chainage_reversed_{i + 1}", "chainage_reversed", "reach with To < From")
        r = c["project"]["reaches"]
        c["project"]["tab_reaches"] = [r[0], (r[1][1], r[1][0], r[1][2]), r[2]]
    for i in range(2):
        c = new(f"row_length_{i + 1}", "row_length", "reach length differs from chainage difference")
        r = c["project"]["reaches"]
        c["project"]["tab_reaches"] = [r[0], r[1], (r[2][0], r[2][1], r[2][2] + 700 + 100 * i)]

    # ---- project length / extent
    for i in range(3):
        c = new(f"project_length_{i + 1}", "project_length", "stated total length differs from chainage extent")
        c["project"]["stated_len"] = round((c["project"]["end"] - c["project"]["start"]) / 1000 + [0.8, -1.2, 2.5][i], 3)
    for i in range(2):
        c = new(f"extent_conflict_{i + 1}", "extent_conflict", "summary extent differs from the chapter 1 extent")
        c["project"]["ext_text"] = (c["project"]["start"], c["project"]["end"] + 800 + 400 * i)

    # ---- structure count
    for i in range(3):
        c = new(f"struct_count_{i + 1}", "struct_count", "culvert count in the summary differs from the table")
        t = ["Pipe culvert", "Box culvert", "Pipe culvert"][i]
        n = sum(1 for s in c["project"]["structs"] if s["type"] == t)
        c["project"]["summary_counts"] = {t: n + 2 + i}

    # ---- money
    for i, (style, factor) in enumerate([("lakh", 100), ("crore", 0.01), ("million", 10)]):
        c = new(f"unit_slip_{i + 1}", "unit_slip", f"cost stated with a x{factor:g} unit slip", small=(i != 0))
        c["project"]["cost_style"] = style
        c["project"]["stated_total"] = total_rs(c["project"]) * factor
    for i, ratio in enumerate([5.4, 0.55, 2.2]):
        c = new(f"cost_conflict_{i + 1}", "cost_conflict", f"text cost x{ratio} of the BOQ total", small=(i != 0))
        c["project"]["stated_total"] = total_rs(c["project"]) * ratio
        c["project"]["cost_style"] = ["crore", "inr_crore", "lakh"][i]
        if i == 2:
            c["project"]["phr"]["cost"] = 3

    # ---- design parameter conflicts (summary vs chapter)
    for i in range(2):
        c = new(f"param_speed_{i + 1}", "param_speed", "design speed differs between summary and chapter 4")
        c["project"]["speed"], c["project"]["speed_ch"] = [(100, 80), (80, 60)][i]
        if i == 1:
            c["project"]["phr"]["speed"] = 3  # summary wording the lexicon cannot read: only one value is seen
    for i in range(2):
        c = new(f"param_width_{i + 1}", "param_width", "carriageway width differs between summary and chapter 4")
        c["project"]["width"], c["project"]["width_ch"] = [(7.5, 7.0), (10.5, 7.0)][i]
    for i in range(2):
        c = new(f"param_life_{i + 1}", "param_life", "design life differs between summary and traffic chapter")
        c["project"]["life"], c["project"]["life_traffic"] = [(20, 15), (15, 20)][i]
        if i == 1:
            c["project"]["phr"]["life"] = 3
    for i in range(2):
        c = new(f"param_cbr_{i + 1}", "param_cbr", "adopted CBR differs from the CBR test result")
        c["project"]["cbr"], c["project"]["cbr_test"] = [(8, 5), (10, 6)][i]

    # ---- schedules (the DPR is clean; the schedule carries the defect)
    c = new("sched_shift_1", "sched_shift", "one structure shifted by 300 m in the schedule")
    c["extras"]["schedule"] = {"style": "plain", "shift": (3, 300)}
    c = new("sched_shift_2", "sched_shift", "one structure shifted by 450 m, schedule written 11/100 style")
    c["extras"]["schedule"] = {"style": "slash", "shift": (5, 450)}
    c = new("sched_dropped_1", "sched_dropped", "structure absent from the schedule")
    c["extras"]["schedule"] = {"style": "plain", "drop": 4}
    c = new("sched_dropped_2", "sched_dropped", "structure absent from the schedule (km notation)")
    c["extras"]["schedule"] = {"style": "km", "drop": 7}
    c = new("sched_added_1", "sched_added", "structure only in the schedule")
    c["extras"]["schedule"] = {"style": "plain", "add": ("Box culvert", None, "2 x 3.0 m")}
    c = new("sched_type_1", "sched_type", "culvert listed as a bridge in the schedule")
    c["extras"]["schedule"] = {"style": "plain", "retype": (2, "Minor bridge")}
    c = new("sched_span_1", "sched_span", "span 2x30 vs 2x45 style span mismatch")
    c["extras"]["schedule"] = {"style": "plain", "respan": (1, "3 x 6.0 m")}
    c = new("sched_span_2", "sched_span", "span mismatch, schedule written 11/100 style")
    c["extras"]["schedule"] = {"style": "slash", "respan": (6, "2 x 5.0 m")}

    # ---- missing chapters
    for i, drop in enumerate([[3], [7, 9], [9]]):
        c = new(f"missing_chapter_{i + 1}", "missing_chapter", f"chapters {drop} absent")
        c["project"]["chapters"] = [n for n, _ in CHAPTERS if n not in drop]
        c["extras"]["dropped"] = [dict(CHAPTERS)[n] for n in drop]
    return cases


def write_case(case: Dict[str, Any], out: pathlib.Path) -> Dict[str, Any]:
    """Write the files of one case and return its manifest entry.

    Args:
        case: Case from :func:`build_cases`.
        out: Corpus directory.

    Returns:
        Manifest entry ``{id, cls, clean, desc, files:{role: relative path}, dropped?}``.
    """
    d = out / case["id"]
    d.mkdir(parents=True, exist_ok=True)
    rng, p, ex = case["rng"], case["project"], case["extras"]
    st = Style(random.Random(f"{case['id']}-style"))
    files: Dict[str, str] = {}
    sch = ex.get("schedule")
    if sch and sch.get("add") and sch["add"][1] is None:
        used = [s["ch"] for s in p["structs"]]
        c = max(p["start"] + 500, min(used) + 125)
        while any(abs(c - u) < 400 for u in used):
            c += 50
        sch["add"] = (sch["add"][0], c, sch["add"][2])
    render_dpr(p, st, d / "dpr.pdf")
    files["dpr"] = f"{case['id']}/dpr.pdf"
    if sch:
        write_schedule(p, d / "schedule.xlsx", **sch)
        files["schedule"] = f"{case['id']}/schedule.xlsx"
    if "boq" in ex:
        write_boq(p, d / "boq.xlsx", rng, **ex["boq"])
        files["boq"] = f"{case['id']}/boq.xlsx"
    entry = {"id": case["id"], "cls": case["cls"], "clean": case["clean"], "desc": case["desc"], "files": files,
             "cost_cr": round(total_rs(p) / 1e7, 2), "extent": [p["start"], p["end"]]}
    if "dropped" in ex:
        entry["dropped"] = ex["dropped"]
    return entry


def build_corpus(out: pathlib.Path = DEFAULT_OUT, seed: int = 20260101) -> Dict[str, Any]:
    """Generate the whole corpus into ``out`` (replacing a previous one) and write ``manifest.json``.

    Args:
        out: Target directory.
        seed: Master seed.

    Returns:
        The manifest dict ``{seed, classes, cases}``.
    """
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    cases = [write_case(c, out) for c in build_cases(seed)]
    man = {"seed": seed, "classes": CLASSES, "cases": cases}
    (out / "manifest.json").write_text(json.dumps(man, indent=1), encoding="utf-8")
    return man


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--seed", type=int, default=20260101)
    a = ap.parse_args()
    m = build_corpus(pathlib.Path(a.out), a.seed)
    seeded = [c for c in m["cases"] if not c["clean"]]
    print(f"{len(m['cases'])} cases: {len(seeded)} seeded, {len(m['cases']) - len(seeded)} clean -> {a.out}")
