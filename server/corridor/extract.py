"""Read corridor facts from the submission's PDFs: section bands, section widths, sheet coverage, realignments.

@module   server.corridor.extract
@layer    ingest
@stability stable

Runs once, at import time (:func:`server.corridor.build`), never on a request. Every value returned carries the page,
the box of the printed text (PDF points, rotation applied, origin top-left - the convention of every ``bbox`` in a
review) and the quoted text, so the importer turns each into a SourceRef (R-SRC). Nothing is inferred: a value that
is not printed is absent, and the caller shows "not stated" (COPY_DECK RPV-08).

Readers (each takes an open PyMuPDF document; PyMuPDF is an import-tool dependency, see requirements-dev.txt):

* :func:`tcs_bands` - TCS Schedule rows ``Sr, from, to, length, TCS type, description`` (VIZ_SPEC 8 item 1);
* :func:`tcs_sections` - per TCS type, the widths printed on its typical cross-section sheet, checked for closure;
* :func:`sheet_coverage` - drawing sheets (PnP / RFD) with the chainage range in their title and a chainage axis
  calibration for the vertical line of the Sheet view (VIZ_SPEC 9.2, COPY_DECK B7.4);
* :func:`realignments` - realignment and greenfield bypass stretches of Schedule B 2.3.3 / 2.3.4.

The parsing helpers (:func:`parse_tcs_rows`, :func:`solve_section`, :func:`fit_axis`, :func:`parse_stretches`) are
pure functions over word lists so they can be tested without the dataset.
"""

from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

CH = re.compile(r"^(\d{3})\+(\d{3})(?:\.\d+)?$")
#: A TCS type as printed in the TCS Schedule ("TCS-7A").
TCS_TYPE = re.compile(r"^TCS-\d{1,2}[A-Z]?$")

Word = Tuple[float, float, float, float, str]  # x0, y0, x1, y1, text (display orientation)


def ch_m(text: str) -> Optional[int]:
    """``"117+240"`` -> 117240; anything else -> None (partial chainages such as ``"121+"`` are rejected, VIZ_SPEC 4.1)."""
    m = CH.match(str(text).strip())
    return int(m.group(1)) * 1000 + int(m.group(2)) if m else None


def page_words(page) -> List[Word]:
    """Words of a PyMuPDF page in display orientation (the page's rotation applied)."""
    import pymupdf  # local: the module stays importable where PyMuPDF is not installed

    mat = page.rotation_matrix
    out: List[Word] = []
    for w in page.get_text("words"):
        r = pymupdf.Rect(w[:4]) * mat
        out.append((round(r.x0, 1), round(r.y0, 1), round(r.x1, 1), round(r.y1, 1), w[4]))
    return out


def _src(doc_id: str, page_no: int, size: Sequence[float], box: Optional[Sequence[float]], quote: str) -> Dict[str, Any]:
    """A raw source record in the importer's shape (turned into a SourceRef by :func:`server.sourceref.make`)."""
    return {
        "doc_id": doc_id,
        "page": page_no,
        "bbox": [round(float(v), 1) for v in box] if box else None,
        "page_size": [round(float(size[0]), 1), round(float(size[1]), 1)],
        "quote": quote,
        "quote_verified": True,
    }


def _union(words: Iterable[Word]) -> Optional[List[float]]:
    """Bounding box ``[x0, y0, x1, y1]`` around the given words; None for no words."""
    ws = list(words)
    if not ws:
        return None
    return [min(w[0] for w in ws), min(w[1] for w in ws), max(w[2] for w in ws), max(w[3] for w in ws)]


# --------------------------------------------------------------------------------------------------- TCS Schedule


def parse_tcs_rows(tokens: Sequence[str]) -> List[Dict[str, Any]]:
    """Rows of the TCS Schedule from its text tokens in reading order.

    A row is ``Sr. No.``, ``from``, ``to``, ``length (m)``, ``TCS type`` followed by a description that runs until the
    next row's serial number.

    Args:
        tokens: Text lines of the page (``page.get_text().split("\\n")``), stripped.

    Returns:
        ``[{sr, from_m, to_m, from_ch, to_ch, length_m, tcs, description}]``; rows whose length does not equal
        ``to - from`` are kept and flagged ``length_differs`` (they are facts of the document, not errors of the reader).
    """
    t = [x.strip() for x in tokens if x.strip()]
    rows: List[Dict[str, Any]] = []
    i = 0
    while i + 4 < len(t):
        sr, a, b, ln, ty = t[i : i + 5]
        if sr.isdigit() and ch_m(a) is not None and ch_m(b) is not None and ln.isdigit() and TCS_TYPE.match(ty):
            j = i + 5
            desc: List[str] = []
            while j < len(t) and not (
                t[j].isdigit() and j + 1 < len(t) and ch_m(t[j + 1]) is not None
            ):
                desc.append(t[j])
                j += 1
            a_m, b_m = ch_m(a), ch_m(b)
            row = {
                "sr": int(sr),
                "from_m": a_m,
                "to_m": b_m,
                "from_ch": a,
                "to_ch": b,
                "length_m": int(ln),
                "tcs": ty,
                "description": " ".join(desc).strip(),
            }
            if b_m - a_m != int(ln):
                row["length_differs"] = True
            rows.append(row)
            i = j
        else:
            i += 1
    return rows


def tcs_bands(doc, doc_id: str) -> List[Dict[str, Any]]:
    """Section bands of the TCS Schedule, each with the source box of its row.

    Returns:
        ``[{from_m, to_m, tcs, description, sr, src}]`` sorted by ``from_m``.
    """
    out: List[Dict[str, Any]] = []
    for pno, page in enumerate(doc, start=1):
        words = page_words(page)
        size = (page.rect.width, page.rect.height)
        for row in parse_tcs_rows(page.get_text().split("\n")):
            hit = [w for w in words if w[4] in (row["from_ch"], row["to_ch"], row["tcs"])]
            # keep the words of this row only: same line as the first "from" token
            first = next((w for w in words if w[4] == row["from_ch"]), None)
            if first:
                hit = [w for w in hit if abs((w[1] + w[3]) / 2 - (first[1] + first[3]) / 2) < 6]
            quote = f"{row['sr']} {row['from_ch']} {row['to_ch']} {row['length_m']} {row['tcs']} {row['description']}".strip()
            out.append({**row, "src": _src(doc_id, pno, size, _union(hit), quote[:240])})
    out.sort(key=lambda r: (r["from_m"], r["sr"]))
    return out


# --------------------------------------------------------------------------------------------------- TCS sheets

#: Widths (mm) the typical sections of NH projects print; only these tokens are read as section elements.
_CW = (7000, 10000)
_PS = (1500,)
_ES = (1000, 2000)
_MEDIAN = (1610,)


def solve_section(nums: Sequence[int], text: str) -> Dict[str, Any]:
    """Section elements (mm) from the dimension tokens printed on one typical cross-section sheet.

    The formation is two carriageways, a median and, each side, a paved and an earthen shoulder. The earthen shoulder
    is not read from a token (the same figure also labels the utility corridor) but solved from the printed formation
    width and accepted only when the solved value is itself printed on the sheet. Footpath-cum-drain, service road and
    slip road widths are taken when their label is printed. PROW is the largest width printed.

    Args:
        nums: Every integer dimension token on the sheet (mm).
        text: Upper-case sheet text, for element labels.

    Returns:
        ``{carriageway, median, paved_shoulder, earthen_shoulder, formation, prow, footpath_drain, side_road,
        closes}``; an element that is not printed (or does not close) is absent. ``closes`` is True when the drawn
        elements add up to the printed formation width.
    """
    have = set(nums)
    out: Dict[str, Any] = {}
    cw = next((v for v in _CW if v in have), None)
    if cw:
        out["carriageway"] = cw
    big = sorted(v for v in have if v >= 25000)
    if big:
        out["prow"] = big[-1]
    formation = sorted(v for v in have if 15000 <= v < (big[-1] if big else 10**9) and v % 10 == 0 and str(v).endswith(("610", "110")))
    median = next((v for v in _MEDIAN if v in have), None)
    ps = next((v for v in _PS if v in have), None)
    if median:
        out["median"] = median
    if ps:
        out["paved_shoulder"] = ps
    if formation:
        out["formation"] = formation[0]
    if cw and median and ps and formation:
        es = (formation[0] - 2 * cw - median - 2 * ps) / 2
        if es in _ES and int(es) in have:
            out["earthen_shoulder"] = int(es)
    if "DRAIN" in text and "FOOTPATH" in text and 2500 in have:
        out["footpath_drain"] = 2500
    if ("SERVICE" in text or "SLIP" in text or "CONNECTING" in text):
        side = next((v for v in (7500, 5500) if v in have), None)
        if side:
            out["side_road"] = side
    out["closes"] = bool(cw and median and ps and out.get("earthen_shoulder") and formation)
    return out


def _sheet_number(text: str) -> Optional[str]:
    """TCS drawing sheet number printed in the title block (``NH-753B/TCS/07`` -> ``"7"``), or None."""
    m = re.search(r"NH-753B/TCS/\s*(\d{1,2})", text)
    return m.group(1).lstrip("0") if m else None


def tcs_sections(doc, doc_id: str, types: Iterable[str]) -> Dict[str, Dict[str, Any]]:
    """Widths of each TCS type from its typical cross-section sheet.

    Sheets are matched to types by the ``TCS-n`` label printed on the sheet; where several consecutive sheets carry the
    same number, they take the letters A, B, C in page order, and a letter is kept only when the TCS Schedule uses that
    type (``types``).

    Returns:
        ``{tcs: {page, elements: {name: {mm, src}}, closes, src}}``.
    """
    wanted = set(types)
    pages: List[Tuple[int, str, Any]] = []
    for pno, page in enumerate(doc, start=1):
        text = page.get_text()
        m = re.search(r"TCS\s*-\s*(\d{1,2})", text)
        if m:
            pages.append((pno, m.group(1), page))
    groups: Dict[str, List[Tuple[int, Any]]] = {}
    for pno, n, page in pages:
        groups.setdefault(n, []).append((pno, page))
    out: Dict[str, Dict[str, Any]] = {}
    for n, items in groups.items():
        for k, (pno, page) in enumerate(items):
            cands = [f"TCS-{n}"] if len(items) == 1 else [f"TCS-{n}{'ABC'[k]}"] if k < 3 else []
            name = next((c for c in cands if c in wanted), None)
            if not name and len(items) == 1 and f"TCS-{n}A" in wanted and f"TCS-{n}B" not in wanted:
                name = f"TCS-{n}A"
            if not name:
                continue
            words = page_words(page)
            size = (page.rect.width, page.rect.height)
            text = page.get_text().upper()
            nums = [int(w[4]) for w in words if re.fullmatch(r"\d{3,5}", w[4])]
            sol = solve_section(nums, text)
            label = next((w for w in words if w[4].startswith("TCS-")), None)
            elements: Dict[str, Any] = {}
            for key, mm in sol.items():
                if key == "closes":
                    continue
                w = next((w for w in words if w[4] == str(mm)), None)
                elements[key] = {"mm": mm, "src": _src(doc_id, pno, size, w[:4] if w else None, str(mm))}
            out[name] = {
                "page": pno,
                "elements": elements,
                "closes": sol["closes"],
                "src": _src(doc_id, pno, size, label[:4] if label else None, name),
            }
    return out


# --------------------------------------------------------------------------------------------------- sheets

TITLE_RANGE = re.compile(r"(\d{3}\+\d{3})\s*to\s*(\d{3}\+\d{3})")


def fit_axis(points: Sequence[Tuple[int, float]], width: float) -> Optional[Dict[str, float]]:
    """Linear chainage axis ``x = a * m + b`` (as a fraction of the page width) from labelled ticks.

    Uses the largest set of tick labels lying on one horizontal row (the profile chainage row of a plan-and-profile
    sheet, or the 100 m labels of a plan). Rejected (None) when fewer than four ticks, when x does not increase with
    chainage or when any tick is more than 1.5% of the width off the line.

    Args:
        points: ``(chainage_m, x_points)`` pairs of one row.
        width: Page width in points.

    Returns:
        ``{a, b, max_err}`` (a and b in page-width fractions per metre / fraction) or None.
    """
    pts = sorted({(m, x) for m, x in points})
    if len(pts) < 4:
        return None
    if any(b[1] <= a[1] for a, b in zip(pts, pts[1:])):
        return None
    n = len(pts)
    mx = sum(p[0] for p in pts) / n
    my = sum(p[1] for p in pts) / n
    sxx = sum((p[0] - mx) ** 2 for p in pts)
    if not sxx:
        return None
    a = sum((p[0] - mx) * (p[1] - my) for p in pts) / sxx
    b = my - a * mx
    err = max(abs(a * p[0] + b - p[1]) for p in pts)
    if err > 0.015 * width:
        return None
    return {"a": a / width, "b": b / width, "max_err": round(err / width, 4)}


def _axis_rows(words: Sequence[Word], lo: int, hi: int) -> List[List[Tuple[int, float]]]:
    """Rows of chainage labels within [lo - 200, hi + 200], grouped by their vertical position."""
    rows: Dict[int, List[Tuple[int, float]]] = {}
    for w in words:
        m = ch_m(w[4])
        if m is None or not (lo - 200 <= m <= hi + 200):
            continue
        rows.setdefault(int(round((w[1] + w[3]) / 2 / 4)), []).append((m, (w[0] + w[2]) / 2))
    return sorted(rows.values(), key=len, reverse=True)


def sheet_coverage(doc, doc_id: str, exclude: Sequence[str] = ()) -> List[Dict[str, Any]]:
    """Drawing sheets with the chainage range printed in their title block.

    Args:
        doc: PyMuPDF document of a drawing set.
        doc_id: Document id.
        exclude: Upper-case phrases marking sheets of another series (e.g. ``"TRUCK LAY BYE"``).

    Returns:
        ``[{page, sheet_no, from_m, to_m, axis, src}]`` in page order; ``axis`` as :func:`fit_axis` (or None).
    """
    out: List[Dict[str, Any]] = []
    for pno, page in enumerate(doc, start=1):
        text = page.get_text()
        up = text.upper()
        if any(x in up for x in exclude):
            continue
        m = TITLE_RANGE.search(text)
        if not m:
            continue
        a, b = ch_m(m.group(1)), ch_m(m.group(2))
        if a is None or b is None or b <= a:
            continue
        words = page_words(page)
        size = (page.rect.width, page.rect.height)
        tw = [w for w in words if w[4] in (m.group(1), m.group(2), "to")]
        lines = text[: m.start()].rstrip().split("\n")
        sheet_no = lines[-1].strip() if lines and lines[-1].strip().isdigit() else None
        axis = None
        for row in _axis_rows(words, a, b):
            axis = fit_axis(row, size[0])
            if axis:
                break
        out.append(
            {
                "page": pno,
                "sheet_no": sheet_no,
                "from_m": a,
                "to_m": b,
                "axis": axis,
                "src": _src(doc_id, pno, size, _union(tw[-3:]) if tw else None, f"{m.group(1)} to {m.group(2)}"),
            }
        )
    return out


# --------------------------------------------------------------------------------------------------- realignments


def parse_stretches(tokens: Sequence[str], heading: str) -> List[Dict[str, Any]]:
    """Stretches listed after ``heading`` as ``Sr, [name], existing from, existing to, design from, design to, length``.

    Returns:
        ``[{name, existing_from_m, existing_to_m, from_m, to_m, length_km, design_from_ch}]``.
    """
    t = [x.strip() for x in tokens if x.strip()]
    try:
        start = next(i for i, x in enumerate(t) if heading.lower() in x.lower())
    except StopIteration:
        return []
    out = []
    i = start
    while i < len(t) - 5 and i < start + 60:
        name = None
        j = i
        if t[j].isdigit() and ch_m(t[j + 1]) is None and j + 6 < len(t) and ch_m(t[j + 2]) is not None:
            name, j = t[j + 1], j + 1
        vals = t[j + 1 : j + 6]
        if t[i].isdigit() and len(vals) == 5 and all(ch_m(v) is not None for v in vals[:4]) and re.fullmatch(r"\d+(\.\d+)?", vals[4]):
            ex0, ex1, d0, d1 = (ch_m(v) for v in vals[:4])
            out.append(
                {"name": name, "existing_from_m": ex0, "existing_to_m": ex1, "from_m": d0, "to_m": d1, "length_km": float(vals[4]), "design_from_ch": vals[2]}
            )
            i = j + 6
            continue
        i += 1
    return out


def realignments(doc, doc_id: str) -> List[Dict[str, Any]]:
    """Realignment and greenfield bypass stretches from Schedule B (sections 2.3.3 and 2.3.4).

    Returns:
        ``[{kind: "realignment"|"bypass", name, from_m, to_m, existing_from_m, existing_to_m, length_km, src}]``.
    """
    found: List[Dict[str, Any]] = []
    pending: Optional[str] = None
    for pno, page in enumerate(doc, start=1):
        if pno > 12:
            break
        tokens = page.get_text().split("\n")
        words = page_words(page)
        size = (page.rect.width, page.rect.height)
        for kind, heading in (("realignment", "Realignments"), ("bypass", "Greenfield Bypass")):
            rows = parse_stretches(tokens, heading)
            if not rows and pending == kind:
                rows = parse_stretches(["start"] + tokens, "start")
            if not rows and any(heading.lower() in x.lower() for x in tokens):
                pending = kind
                continue
            for r in rows:
                w = next((w for w in words if w[4] == r["design_from_ch"]), None)
                quote = " ".join(x for x in [r["name"] or "", *(f"{v // 1000}+{v % 1000:03d}" for v in (r["existing_from_m"], r["existing_to_m"], r["from_m"], r["to_m"])), f"{r['length_km']:.2f}"] if x)
                found.append({"kind": kind, **{k: v for k, v in r.items() if k != "design_from_ch"}, "src": _src(doc_id, pno, size, w[:4] if w else None, quote)})
                if pending == kind:
                    pending = None
    uniq: Dict[Tuple[str, int], Dict[str, Any]] = {}
    for f in found:
        uniq.setdefault((f["kind"], f["from_m"]), f)
    return sorted(uniq.values(), key=lambda f: f["from_m"])
