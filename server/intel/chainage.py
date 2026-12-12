"""Chainage parsing and arithmetic (``12+500`` / ``km 12/500`` forms) and project-extent detection.

@module    server.intel.chainage
@layer     intel
@stability stable

Chainages are handled in metres internally and formatted back to ``km+mmm``. ``project_extent`` finds the
declared 'from km A to km B' in any usual spelling; the most common wins.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import re

CH = re.compile(r"(?<!\d)(?<!\d\.)(\d{1,3})\s*\+\s*(\d{3})(?:\.(\d{1,3}))?(?!\d)")
KM = re.compile(r"\bkm\.?\s*(\d{1,3}\.\d{1,3})\b", re.I)
SL = re.compile(r"\b(?:km|ch(?:ainage|\.)?)\.?\s*(\d{1,3})\s*/\s*(\d{3})\b", re.I)  # Km 12/500 style


def parse_ch(s: Any) -> Optional[float]:
    """Parse the first chainage found in text.

    Args:
        s: Text such as '12+500' or 'km 12/500'.

    Returns:
        Chainage in metres, or None.
    """
    m = CH.search(str(s))
    if m:
        return int(m.group(1)) * 1000 + int(m.group(2)) + (float("0." + m.group(3)) if m.group(3) else 0)
    m = SL.search(str(s))
    if m:
        return int(m.group(1)) * 1000 + int(m.group(2))
    m = KM.search(str(s))
    if m:
        return float(m.group(1)) * 1000
    return None


CELL = re.compile(r"^\s*(?:km\.?|ch(?:ainage|\.)?)?\.?\s*(\d{1,3})\s*[+/]\s*(\d{3})\s*$", re.I)


def parse_ch_cell(s: Any) -> Optional[float]:
    """Parse a table cell that holds nothing but one chainage (``12+350``, ``Km 12+350`` or ``12/350``).

    Why: in a chainage column a bare ``12/350`` is unambiguous, whereas in running text it could be a fraction
    or a date, so the slash form is only accepted for a whole cell.

    Args:
        s: Cell text.

    Returns:
        Chainage in metres, or None when the cell is not a single chainage.
    """
    m = CELL.match(str(s))
    return int(m.group(1)) * 1000 + int(m.group(2)) if m else None


def fmt(m: float) -> str:
    """Format metres as a chainage string.

    Args:
        m: Chainage in metres.

    Returns:
        Text like '12+500'.
    """
    return f"{int(m // 1000)}+{int(round(m % 1000)):03d}"


def all_chainages(text: str) -> List[Tuple[int, str]]:
    """Find every chainage mentioned in a text.

    Args:
        text: Any text.

    Returns:
        (metres, matched text) in order of appearance.
    """
    out = [(int(m.group(1)) * 1000 + int(m.group(2)), m.group(0)) for m in CH.finditer(text)]
    out += [(int(m.group(1)) * 1000 + int(m.group(2)), m.group(0)) for m in SL.finditer(text)]
    return out


_T = r"(?:(\d{1,3})\s*\+\s*(\d{3})|(\d{1,3})\s*/\s*(\d{3})|(\d{1,3}\.\d{1,3}))"
_P = r"(?:km\.?|ch(?:ainage)?\.?)?\s*"
_KM = r"(?:km\.?|ch(?:ainage)?\.?)"
# 'from km A to km B' (prefix optional after 'from'/'between'), 'Km A - Km B' and 'starts at A and ends at B'.
EXT = re.compile(
    r"(?:(?:from|between)\s+" + _P + r"|" + _KM + r"\s*)" + _T + r"\s*(?:km)?\s*(?:to|-|–|—|and)\s*" + _P + _T,
    re.I,
)
STARTEND = re.compile(
    r"(?:start(?:s|ing)?|begin(?:s|ning)?|commenc\w+|originat\w+)\s+(?:at|from)\s+" + _P + _T
    + r"\s*(?:km)?\s*[,;]?\s*(?:and\s+)?(?:end(?:s|ing)?|terminat\w+|finish\w*|conclud\w+)\s+(?:at|on|in)\s+" + _P + _T,
    re.I,
)
# Wording that makes a range a statement about the whole project, versus a part of it (a test stretch, terrain, a reach).
PROJECT_CUE = re.compile(
    r"\b(project|proposed|proposes|proposal|corridor|highway|alignment|total length|overall length|extent|"
    r"starts? at|ends? at|begins? at|commences?|(?:two|four|six|eight)[\s\-]*lan\w*|widening|upgrad\w+|"
    r"strengthening|rehabilitation|improvement of|construction of|design chainage|existing chainage)\b",
    re.I,
)
SUB_CUE = re.compile(
    r"\b(cbr|tests?|terrain|rolling|bridge|culvert|reach(?:es)?|service roads?|village|town|bypass|"
    r"junction|surveys?|trial|boring|borrow|quarry|counts?|location|curve|radius|gradient|drainage|sub[\s\-]?stretch|"
    r"for the stretch|in the stretch|pavement|soil|traffic|accident|black\s?spot|utilit\w+|land)\b",
    re.I,
)
_LEN = re.compile(
    r"(?:(?:total|overall|project|road)\s+)?length\s+(?:of\s+(?:about\s+|approximately\s+)?)?(\d{1,3}(?:\.\d+)?)\s*km"
    r"|\((\d{1,3}(?:\.\d+)?)\s*km\)|(\d{1,3}(?:\.\d+)?)\s*km\s+long",
    re.I,
)
# A sentence boundary: a full stop before a capital or a section number ('1.3 Terrain'), not 'Ch. 56+000' / 'Rs. 6,240'.
_SENT = re.compile(
    r"(?<=[a-z0-9\)])(?<!\bRs)(?<!\bCh)(?<!\bNo)(?<!\bSr)\. (?=[A-Z]|\d+(?:\.\d+)+\s+[A-Za-z])"
)


def _tok(g, o):
    if g[o] is not None:
        return int(g[o]) + int(g[o + 1]) / 1000
    if g[o + 2] is not None:
        return int(g[o + 2]) + int(g[o + 3]) / 1000
    return float(g[o + 4])


def _window(t: str, i: int, j: int) -> tuple:
    """Bounds of the sentence around ``t[i:j]`` (limited to 220 characters either side)."""
    lo = max(0, i - 220)
    cut = [m.end() for m in _SENT.finditer(t, lo, i)]
    lo = cut[-1] if cut else lo
    hi = min(len(t), j + 220)
    nxt = _SENT.search(t, j, hi)
    return lo, (nxt.start() if nxt else hi)


def extent_statements(pages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Find every 'chainage A to chainage B' statement and classify it as project-level or a sub-stretch.

    Why: a DPR legitimately quotes many ranges (test stretches, terrain, reaches). Only a statement about the
    project as a whole may be compared with other statements of the project extent.

    Args:
        pages: Document pages.

    Returns:
        Dicts with ``a``/``b`` (km), ``page``, ``label``, ``quote``, ``role`` ('project' or 'sub'), ``len``
        (a project length stated in the same sentence, km, or None) and ``reversed``.
    """
    out = []
    for p in pages:
        t = re.sub(r"\s+", " ", p.get("text", ""))
        seen = set()
        for rx in (STARTEND, EXT):
            for m in rx.finditer(t):
                g = m.groups()
                if m.span() in seen or any(m.start() >= s0 and m.end() <= s1 for s0, s1 in seen):
                    continue
                try:
                    a, b = round(_tok(g, 0), 3), round(_tok(g, 5), 3)
                except Exception:
                    continue
                if not (0 <= min(a, b) and max(a, b) < 1000 and abs(b - a) > 1):
                    continue
                seen.add(m.span())
                lo, hi = _window(t, m.start(), m.end())
                win = t[lo:hi]
                near = t[max(0, m.start() - 50) : m.end() + 50]
                cover = p["n"] <= 2 and not SUB_CUE.search(near)  # a title page rarely has full sentences
                role = "project" if (cover or PROJECT_CUE.search(win)) and not SUB_CUE.search(win) else "sub"
                ln = _LEN.search(t, m.end(), hi)
                out.append(
                    {
                        "a": a,
                        "b": b,
                        "page": p["n"],
                        "label": p.get("label"),
                        "quote": t[max(0, m.start() - 30) : m.end() + 30],
                        "role": role,
                        "len": float(next(x for x in ln.groups() if x)) if ln else None,
                        "reversed": a > b,
                    }
                )
    return out


def project_extent(pages: List[Dict[str, Any]], loose: bool = False) -> List[tuple]:
    """Find declared project extents ('from km A to km B').

    Args:
        pages: Document pages.
        loose: Return every range, not only project-level statements (used for supporting documents, whose
            wording is not under the DPR's conventions).

    Returns:
        (start_km, end_km, page, label, context) for each match.
    """
    return [
        (s["a"], s["b"], s["page"], s["label"], s["quote"])
        for s in extent_statements(pages)
        if not s["reversed"] and (loose or s["role"] == "project")
    ]


def table_ranges(rows: List[List[str]]) -> List[Dict[str, Any]]:
    """Detect (from, to, length) chainage ranges in a table.

    Args:
        rows: Table rows.

    Returns:
        Detected ranges with their row index.
    """
    if not rows:
        return []
    ncol = max(len(r) for r in rows)
    chc = []
    for j in range(ncol):
        vals = [parse_ch(r[j]) for r in rows if j < len(r) and CH.search(str(r[j]))]
        if len(vals) >= 2:
            chc.append(j)
    out = []
    lencol = None
    for hr in rows[:3]:
        for j, c in enumerate(hr):
            if re.search(r"\blength\b|\blen\.?\b|\bdistance\b", str(c), re.I) and j not in chc:
                lencol = j
                break
        if lencol is not None:
            break
    if len(chc) >= 2:
        a, b = chc[0], chc[1]
        for i, r in enumerate(rows):
            if max(a, b) < len(r) and CH.search(str(r[a])) and CH.search(str(r[b])):
                s, e = parse_ch(r[a]), parse_ch(r[b])
                ln = None
                if lencol is not None and lencol < len(r):
                    try:
                        ln = float(re.sub(r"[^\d.]", "", str(r[lencol])) or "x")
                    except Exception:
                        ln = None
                for j in range(b + 1, len(r)) if ln is None else ():
                    try:
                        v = float(str(r[j]).replace(",", ""))
                        if abs(v - (e - s)) < 0.3 * max(1, abs(e - s)) + 5 or abs(v * 1000 - (e - s)) < 50:
                            ln = v
                            break
                    except Exception:
                        pass
                out.append({"row": i, "start": s, "end": e, "len": ln, "cells": r})
    return out
