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
                out.append({"cls": cls, "ch": ch, "page": p["n"], "row": row, "table": t.get("caption"),
                            "span": span_of(row)})
    return out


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
    near = [(abs(s["ch"] - o["ch"]), i, j) for i, s in enumerate(sched) for j, o in enumerate(other)
            if abs(s["ch"] - o["ch"]) <= SAME_M]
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
            if sched[i]["cls"] == other[j]["cls"] and abs(sched[i]["ch"] - other[j]["ch"]) <= SHIFT_M}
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
