"""File exports of a review: observation list and register workbooks (.xlsx) and the corridor KMZ.

@module   server.exports
@layer    domain
@stability stable

Every row of the observation workbook carries the document and page it rests on; the corridor file holds only items
that have both a source and a position on the alignment (an item without either is left out and counted in the
description of the file). Text that a spreadsheet could read as a formula is written as text.
"""

from __future__ import annotations

import io
import zipfile
from typing import Any, Dict, Iterable, List, Tuple
from xml.sax.saxutils import escape

import openpyxl
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from . import fmt, provenance, reviews, trail
from .corridor import geo
from .printing import _chainage, _decisions, sourceref_label

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
KMZ = "application/vnd.google-earth.kmz"
NAMES = {"observations.xlsx": XLSX, "register.xlsx": XLSX, "corridor.kmz": KMZ}


def _safe(v: Any) -> Any:
    return "'" + v if isinstance(v, str) and v[:1] in ("=", "+", "-", "@") else v


def _sheet(ws: Any, header: List[str], rows: Iterable[List[Any]], widths: Iterable[int] = ()) -> None:
    ws.append(header)
    for c in ws[1]:
        c.font = Font(bold=True)
    for r in rows:
        ws.append([_safe(x) for x in r])
    ws.freeze_panes = "A2"
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w


def _about(wb: Any, run: Dict[str, Any], what: str, rows: int, actor_name: str) -> None:
    v = reviews.adapt(run)
    ws = wb.create_sheet("About")
    _sheet(ws, ["Item", "Value"], [
        ["File", what], ["Review", v.get("title", run["id"])], ["Stage", f"{v.get('stage_label', '')} {v.get('revision', '')}".strip()],
        ["Rows", rows], ["Exported by", actor_name], ["Exported at", trail.fmt_ist(trail.iso_utc(trail.now_utc()))],
        ["Provenance", provenance.note(v)],
        ["Grades", "Computed by Drishti's draft grading rules, not NHAI policy. The basis of every grade is provisional."],
        ["Page numbers", "PDF pages."],
    ], (18, 90))


def _bytes(wb: Any) -> bytes:
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _origin(o: Dict[str, Any]) -> str:
    """Origin column text: the short chip, and the officer-check mark when the engine asks for it."""
    return provenance.label(o) + ("; " + provenance.CHECK_CHIP if o.get("needs_officer_check") else "")


def observations_xlsx(run: Dict[str, Any], actor_name: str) -> bytes:
    """Observation workbook: sheets ``Observations`` and ``About``; every row has Document and Page."""
    obs = reviews.observations(run)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Observations"
    rows = []
    for o in obs:
        refs = sorted(o.get("refs") or [], key=lambda r: (r.get("doc_label", ""), r.get("page") or 0))
        first = refs[0] if refs else {}
        rows.append([o["number"], o["grade"]["display"], "Provisional" if o["grade"]["provisional"] else "", o["title"], o.get("category", ""), _chainage(o),
                     first.get("doc_title") or first.get("doc_label") or "No source", first.get("page") or "",
                     "; ".join(dict.fromkeys(r.get("label") or sourceref_label(r) for r in refs)) or "No source",
                     o["status"]["label"], _decisions(o), (o.get("requirement") or {}).get("text", ""), o.get("action", ""),
                     _origin(o), first.get("value") or "", first.get("quote") or ""])
    _sheet(ws, ["No.", "Grade", "Grade note", "Observation", "Check", "Design chainage", "Document", "Page", "All sources", "Status", "Decision by level",
                "Requirement", "Action", "Origin", "Value extracted", "Quote"], rows, (8, 10, 12, 70, 18, 22, 34, 7, 40, 18, 40, 40, 40, 36, 24, 50))
    _about(wb, run, "Observation list", len(rows), actor_name)
    return _bytes(wb)


def register_xlsx(run: Dict[str, Any], actor_name: str) -> bytes:
    """Register workbook: sheets ``Counts``, ``Structures`` (one source column per document) and ``About``."""
    v = reviews.adapt(run)
    structs = v.get("structures") or []
    docs = sorted({(s.get("ref") or {}).get("doc_label", "") for st in structs for s in st.get("sources", []) if s.get("ref")} - {""})
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Counts"
    by_class: Dict[str, int] = {}
    for st in structs:
        by_class[st["class"]] = by_class.get(st["class"], 0) + 1
    states: Dict[str, int] = {}
    for st in structs:
        k = (st.get("agreement") or {}).get("label", "")
        states[k] = states.get(k, 0) + 1
    _sheet(ws, ["Group", "Item", "Count"], [["Structure class", k, n] for k, n in sorted(by_class.items())] + [["Agreement", k, n] for k, n in sorted(states.items())]
           + [["All", "Structures", len(structs)]], (18, 40, 10))
    ws2 = wb.create_sheet("Structures")
    rows = []
    for st in structs:
        per = {}
        for s in st.get("sources", []):
            d = (s.get("ref") or {}).get("doc_label")
            if d:
                per.setdefault(d, []).append(f"{s.get('chainage_raw', '')} p{(s.get('ref') or {}).get('page', '')}")
        rows.append([st.get("label") or st["class"], st["class"], fmt.chainage(st.get("design_m")), (st.get("agreement") or {}).get("label", ""), st.get("proposal", "")]
                    + ["; ".join(per.get(d, [])) for d in docs])
    _sheet(ws2, ["Structure", "Class", "Design chainage", "Agreement", "Proposal"] + docs, rows, (34, 18, 16, 28, 14) + (22,) * len(docs))
    _about(wb, run, "Register", len(rows), actor_name)
    return _bytes(wb)


def _placemark(name: str, desc: str, lat: float, lon: float) -> str:
    return f"<Placemark><name>{escape(name)}</name><description>{escape(desc)}</description><Point><coordinates>{lon},{lat},0</coordinates></Point></Placemark>"


def corridor_items(run: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], int]:
    """``(items, left_out)``: sourced items with a position on the alignment, and how many were left out."""
    v = reviews.adapt(run)
    ax = (v.get("corridor") or run.get("corridor") or {}).get("axis")
    items: List[Dict[str, Any]] = []
    left = 0
    for st in v.get("structures") or []:
        srcs = list(dict.fromkeys((s["ref"].get("label") or sourceref_label(s["ref"])) for s in st.get("sources", []) if s.get("ref")))
        pos = geo.locate(ax, st.get("design_m"))
        if srcs and pos:
            items.append({"name": f"{st.get('label') or st['class']} ({fmt.chainage(st['design_m'])})", "desc": "Source: " + "; ".join(srcs), "pos": pos})
        else:
            left += 1
    for o in reviews.observations(run):
        c = o.get("chainage") if isinstance(o.get("chainage"), dict) else None
        pos = geo.locate(ax, c.get("design_m")) if c else None
        srcs = list(dict.fromkeys(r.get("label") or sourceref_label(r) for r in o.get("refs") or []))
        if pos and srcs:
            items.append({"name": f"{o['number']} ({o['grade']['display']})", "desc": f"{o['title']} Source: " + "; ".join(srcs) + f". {provenance.label(o)}.", "pos": pos})
        elif c:
            left += 1
    return items, left


def corridor_kmz(run: Dict[str, Any]) -> bytes:
    """Corridor KMZ (``doc.kml`` inside a zip) with the sourced and positioned items only."""
    items, left = corridor_items(run)
    v = reviews.adapt(run)
    desc = (f"{len(items)} items with a source and a position on the alignment. {left} left out for lack of a source or a position. "
            + provenance.note(v))
    kml = ('<?xml version="1.0" encoding="UTF-8"?><kml xmlns="http://www.opengis.net/kml/2.2"><Document>'
           f"<name>{escape(str(v.get('title', run['id'])))}</name><description>{escape(desc)}</description>"
           + "".join(_placemark(i["name"], i["desc"], i["pos"]["lat"], i["pos"]["lon"]) for i in items) + "</Document></kml>")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("doc.kml", kml)
    return buf.getvalue()


def build(run: Dict[str, Any], name: str, actor_name: str) -> bytes:
    """The bytes of export ``name`` (one of :data:`NAMES`)."""
    if name == "observations.xlsx":
        return observations_xlsx(run, actor_name)
    if name == "register.xlsx":
        return register_xlsx(run, actor_name)
    return corridor_kmz(run)
