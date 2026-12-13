"""Structure registers: reading a register out of a document and matching two registers.

@module    server.verify.schedule_match
@layer     verify
@stability stable

The technical schedule lists every structure (culvert, bridge, underpass) with chainage, type and span; the DPR,
drawings and BOQ list the same structures again. ``register_items`` reads such a table into rows and
``match_registers`` pairs two registers so the cross-validation can report, separately, a structure that is
missing, one that is extra, one whose chainage moved, one whose type changed and one whose span differs.
Chainages are accepted as ``12+350``, ``Km 12+350`` and ``12/350``.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import re

from ..intel import chainage as CH
from .checks_integrity import CLASSES

SAME_M = 20.0  # a structure is "the same one" when its chainage agrees within this many metres
SHIFT_M = 1000.0  # a same-type structure this close but not within SAME_M is read as moved, not as a different one
SPAN = re.compile(r"(\d+(?:\.\d+)?)\s*[x×*]\s*(\d+(?:\.\d+)?)(?:\s*[x×*]\s*(\d+(?:\.\d+)?))?\s*m?\b", re.I)


_SCHED_LETTER = re.compile(r"schedule[\s_\-\u2013\u2014:]*([A-D])(?![A-Za-z])", re.I)
_EXISTING_HDR = re.compile(r"\bexisting\b|site\s+of\s+the\s+project|inventory", re.I)
_PROPOSED_HDR = re.compile(
    r"\bproposed\b|new\s+construction|reconstruct|to\s+be\s+(?:constructed|built)|development\s+of\s+the\s+project", re.I
)


def schedule_letter(doc: Dict[str, Any]) -> Optional[str]:
    """Letter (A-D) of a contract schedule, read from the file name and, failing that, the first page.

    Args:
        doc: Ingested document.

    Returns:
        'A'..'D' or None when the document is not recognisably a schedule.
    """
    m = _SCHED_LETTER.search(doc.get("name") or "")
    if not m and doc.get("pages"):
        m = _SCHED_LETTER.search((doc["pages"][0].get("text") or "")[:600])
    return m.group(1).upper() if m else None


def doc_scope(doc: Dict[str, Any]) -> str:
    """Whether a document's structure register describes the existing road or the proposed works.

    Why: in a concession-agreement set Schedule A lists the existing site (existing culverts, existing
    right of way) and Schedule B the works to be built. Comparing an existing inventory with a proposed list
    reports every difference between "what is there" and "what will be built" as an inconsistency.

    Args:
        doc: Ingested document.

    Returns:
        'existing' (Schedule A), 'proposed' (Schedules B and C), or 'unknown'.
    """
    letter = schedule_letter(doc)
    if letter == "A":
        return "existing"
    if letter in ("B", "C"):
        return "proposed"
    return "unknown"


def table_scope(table: Dict[str, Any]) -> str:
    """'existing' when a table's caption or header rows describe existing features and not proposed ones.

    Args:
        table: Table dict (``caption``, ``rows``).

    Returns:
        'existing', 'proposed' or 'unknown'.
    """
    rows = table.get("rows") or []
    head = (table.get("caption") or "") + " " + " ".join(" ".join(str(c or "") for c in r) for r in rows[:2])
    ex, pr = bool(_EXISTING_HDR.search(head)), bool(_PROPOSED_HDR.search(head))
    if ex and not pr:
        return "existing"
    if pr and not ex:
        return "proposed"
    return "unknown"


def class_of(text: str) -> Optional[str]:
    """Structure class named in a text, using the same classes as the register check.

    Args:
        text: Row text or a type cell.

    Returns:
        Class name (e.g. 'pipe culvert') or None.
    """
    return next((c for c, rx in CLASSES if re.search(rx, text, re.I)), None)


def span_of(cells: List[str]) -> Optional[Tuple[float, ...]]:
    """Span written as ``n x L`` (or ``n x B x H``) in a row, as a tuple of numbers.

    Args:
        cells: Row cells; the chainage cell is ignored.

    Returns:
        Tuple such as (2.0, 30.0), or None when no span-like cell exists.
    """
    for c in cells:
        c = str(c or "")
        if CH.parse_ch_cell(c) is not None or CH.CH.search(c):
            continue
        m = SPAN.search(c)
        if m:
            return tuple(float(x) for x in m.groups() if x)
    return None


def register_items(doc: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Read structure rows (type, chainage, span) from every table of a document.

    Args:
        doc: Ingested document.

    Returns:
        Dicts ``{cls, ch, page, row, table, span}``, one per distinct (type, chainage).
    """
    out, seen = [], set()
    for p in doc["pages"]:
        if "hidden-sheet" in p["flags"]:
            continue
        for t in p.get("tables", []):
            for r in t["rows"]:
                row = [str(x or "") for x in r]
                joined = " ".join(row)
                ch = None
                m = CH.CH.search(joined)
                if m:
                    ch = CH.parse_ch(m.group(0))
                else:
                    ch = next((v for v in (CH.parse_ch_cell(c) for c in row) if v is not None), None)
                if ch is None:
                    continue
                cls = class_of(joined + " " + (t.get("caption") or ""))
                if not cls:
                    continue
                k = (cls, round(ch))
                if k in seen:
                    continue
                seen.add(k)
                out.append({"cls": cls, "ch": ch, "ch_end": _range_end(row, ch), "page": p["n"], "row": row,
                            "table": t.get("caption"), "span": span_of(row), "scope": table_scope(t)})
    return out


def _range_end(row: List[str], start: float) -> Optional[float]:
    """End chainage of a row that describes a reach (a second chainage 100 m to 3 km further on), else None.

    Why: a flyover with its slip road is listed as ``120+620`` to ``121+800``; the structure itself sits
    anywhere inside, so another document that places it at ``121+325`` agrees with the row.
    """
    vals = [v for v in (CH.parse_ch_cell(c) for c in row) if v is not None]
    if len(vals) < 2:
        vals = [CH.parse_ch(m.group(0)) for m in CH.CH.finditer(" ".join(row))]
    ends = [v for v in vals if 100 <= v - start <= 3000]
    return min(ends, key=lambda v: v - start) if ends else None


def _dist(a: Dict[str, Any], b: Dict[str, Any]) -> float:
    """Chainage distance between two items; zero when one lies inside the other's reach."""
    for x, y in ((a, b), (b, a)):
        e = x.get("ch_end")
        if e is not None and x["cls"] == y["cls"] and x["ch"] - SAME_M <= y["ch"] <= e + SAME_M:
            return 0.0
    return abs(a["ch"] - b["ch"])


_ALT_TYPE = re.compile(
    r"(?:under\s*pass|over\s*pass|fly\s*over|bridge|culvert)\s*/\s*[A-Za-z]|[A-Za-z]\s*/\s*(?:under\s*pass|over\s*pass|fly\s*over|bridge|culvert)",
    re.I,
)


def ambiguous_type(row: List[str]) -> bool:
    """True when a row names more than one structure type (``Underpass/Flyover``) or describes a reach."""
    joined = " ".join(row)
    return sum(1 for _c, rx in CLASSES if re.search(rx, joined, re.I)) > 1 or bool(_ALT_TYPE.search(joined))


def _greedy(pairs: List[Tuple[float, int, int]]) -> List[Tuple[int, int]]:
    """Assign each left and right item at most once, nearest pairs first."""
    used_l, used_r, out = set(), set(), []
    for _d, i, j in sorted(pairs):
        if i not in used_l and j not in used_r:
            used_l.add(i)
            used_r.add(j)
            out.append((i, j))
    return out


def match_registers(sched: List[Dict[str, Any]], other: List[Dict[str, Any]]) -> Dict[str, list]:
    """Pair the structures of a schedule with those of another document.

    Why: reporting each difference under its own heading (moved, retyped, re-spanned, missing, extra) tells the
    officer what to fix; one undifferentiated "not found" list does not.

    Args:
        sched: Items of the technical schedule.
        other: Items of the DPR / drawing / BOQ being checked.

    Returns:
        ``{same, type, shift, span, missing, extra}`` where the first four hold ``(schedule_item, other_item)``
        pairs, ``missing`` holds schedule items absent from the other document and ``extra`` holds items of the
        other document absent from the schedule.
    """
    near = [(_dist(s, o), i, j) for i, s in enumerate(sched) for j, o in enumerate(other)
            if _dist(s, o) <= SAME_M]
    pairs = _greedy([(d + (0 if sched[i]["cls"] == other[j]["cls"] else 0.5), i, j) for d, i, j in near])
    same, retyped = [], []
    for i, j in pairs:
        (same if sched[i]["cls"] == other[j]["cls"] else retyped).append((sched[i], other[j]))
    left = [i for i in range(len(sched)) if i not in {a for a, _ in pairs}]
    right = [j for j in range(len(other)) if j not in {b for _, b in pairs}]
    # A structure counts as "moved" only when the match is unambiguous: exactly one unmatched structure of the same
    # type lies within SHIFT_M on each side. In a dense register several neighbours qualify, and calling one of
    # them a shift would hide a genuinely missing or extra structure.
    cand = {(i, j) for i in left for j in right
            if sched[i]["cls"] == other[j]["cls"] and abs(sched[i]["ch"] - other[j]["ch"]) <= SHIFT_M
            and sched[i].get("ch_end") is None and other[j].get("ch_end") is None}
    moved_pairs = [(i, j) for i, j in cand
                   if sum(1 for a, _ in cand if a == i) == 1 and sum(1 for _, b in cand if b == j) == 1]
    moved = [(sched[i], other[j]) for i, j in moved_pairs]
    left = [i for i in left if i not in {a for a, _ in moved_pairs}]
    right = [j for j in right if j not in {b for _, b in moved_pairs}]
    spans = [(s, o) for s, o in same if s["span"] and o["span"] and not _span_equal(s["span"], o["span"])]
    return {"same": same, "type": retyped, "shift": moved, "span": spans,
            "missing": [sched[i] for i in left], "extra": [other[j] for j in right]}


def _span_equal(a: Tuple[float, ...], b: Tuple[float, ...]) -> bool:
    """True when two spans agree within 5 % in every dimension; spans written with a different number of
    dimensions (``1 x 12 m`` against ``1 x 3 x 2 m``) are not comparable and count as equal."""
    return len(a) != len(b) or all(abs(x - y) <= 0.05 * max(x, y) for x, y in zip(a, b))
