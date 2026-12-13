"""Chainage geometry and links: positions on the KMZ centreline, observation chainages, structure-observation links.

@module   server.corridor.geo
@layer    domain
@stability stable

Pure functions, run once at import time by :func:`server.corridor.build`.

* :func:`axis` - the design chainage axis: ``[m, lat, lon]`` every ``step`` metres, interpolated along the alignment
  polyline between the KMZ chainage points (VIZ_SPEC 4.2: positions are *derived* from chainage, never surveyed),
  with the per-kilometre position error (difference between the polyline length and the chainage interval);
* :func:`locate` - one chainage to ``(lat, lon, err_m)`` on that axis;
* :func:`observation_place` - the design chainage an observation names *and* a cited quote states (never guessed);
* :func:`links` - observations that name a structure's printed chainage, both ways;
* :func:`neighbours` - previous and next placed structure for each structure (ENT-07 "Nearby").
"""

from __future__ import annotations

import bisect
import math
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .. import fmt

R_EARTH = 6371008.8
_CH_TEXT = re.compile(r"(?<![\d.])(\d{3})\+(\d{3})(?!\d)")
#: Words before a chainage that mark it as an existing chainage (Schedule A context), not a design chainage.
_EXISTING_CTX = ("existing", "sch a", "schedule a", "(ex", "ex.")


def _dist(a: Sequence[float], b: Sequence[float]) -> float:
    """Metres between two (lon, lat) points (equirectangular; exact enough within one kilometre)."""
    lat = math.radians((a[1] + b[1]) / 2)
    dx = math.radians(b[0] - a[0]) * math.cos(lat)
    dy = math.radians(b[1] - a[1])
    return R_EARTH * math.hypot(dx, dy)


def _ticks(geojson: Dict[str, Any]) -> Tuple[List[List[float]], List[Tuple[int, List[float]]]]:
    """The longest LineString of the alignment and its Point features named by chainage, as ``(metres, [lon, lat])``."""
    line: List[List[float]] = []
    ticks: List[Tuple[int, List[float]]] = []
    for f in geojson.get("features") or []:
        g = f.get("geometry") or {}
        if g.get("type") == "LineString" and len(g.get("coordinates") or []) > len(line):
            line = g["coordinates"]
        elif g.get("type") == "Point":
            m = _CH_TEXT.fullmatch(str((f.get("properties") or {}).get("name", "")).strip())
            if m:
                ticks.append((int(m.group(1)) * 1000 + int(m.group(2)), g["coordinates"]))
    ticks.sort()
    return line, ticks


def _arc(line: Sequence[Sequence[float]]) -> List[float]:
    """Cumulative length in metres at each vertex of the polyline."""
    s = [0.0]
    for a, b in zip(line, line[1:]):
        s.append(s[-1] + _dist(a, b))
    return s


def _project(line: Sequence[Sequence[float]], arc: Sequence[float], p: Sequence[float]) -> float:
    """Arc length of the point of the polyline nearest to ``p``."""
    best, best_s = float("inf"), 0.0
    lat0 = math.radians(p[1])
    kx = math.cos(lat0)
    for i, (a, b) in enumerate(zip(line, line[1:])):
        ax, ay = (a[0] - p[0]) * kx, a[1] - p[1]
        bx, by = (b[0] - p[0]) * kx, b[1] - p[1]
        dx, dy = bx - ax, by - ay
        L = dx * dx + dy * dy
        t = 0.0 if not L else max(0.0, min(1.0, -(ax * dx + ay * dy) / L))
        d = (ax + t * dx) ** 2 + (ay + t * dy) ** 2
        if d < best:
            best, best_s = d, arc[i] + t * (arc[i + 1] - arc[i])
    return best_s


def _at(line: Sequence[Sequence[float]], arc: Sequence[float], s: float) -> List[float]:
    """``[lon, lat]`` at arc length ``s`` along the polyline (clamped to its ends)."""
    s = max(0.0, min(arc[-1], s))
    i = max(0, min(len(arc) - 2, bisect.bisect_right(arc, s) - 1))
    seg = arc[i + 1] - arc[i] or 1.0
    t = (s - arc[i]) / seg
    a, b = line[i], line[i + 1]
    return [a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])]


def axis(geojson: Optional[Dict[str, Any]], step: int = 50) -> Optional[Dict[str, Any]]:
    """Design chainage axis sampled every ``step`` metres along the alignment.

    Between two KMZ chainage points the chainage runs in proportion to the polyline length. The position error of a
    kilometre is half the difference between its polyline length and its chainage interval.

    Args:
        geojson: Alignment FeatureCollection (one LineString, Point features named by chainage).
        step: Sampling interval in metres.

    Returns:
        ``{points: [[m, lat, lon]], err: [[from_m, to_m, err_m]], from_m, to_m, source}`` or None without a line
        and at least two chainage points.
    """
    if not geojson:
        return None
    line, ticks = _ticks(geojson)
    if len(line) < 2 or len(ticks) < 2:
        return None
    arc = _arc(line)
    knots = [(m, _project(line, arc, c)) for m, c in ticks]
    knots = [k for i, k in enumerate(knots) if i == 0 or k[1] > knots[i - 1][1]]
    m0, m1 = knots[0][0], knots[-1][0]
    ms = [k[0] for k in knots]
    pts: List[List[float]] = []
    m = m0
    while m <= m1:
        pts.append([m, *_lat_lon(line, arc, knots, ms, m)])
        m = m + step - (m % step) if m % step else m + step
    if pts[-1][0] != m1:
        pts.append([m1, *_lat_lon(line, arc, knots, ms, m1)])
    err = [[a[0], b[0], round(abs((b[1] - a[1]) - (b[0] - a[0])) / 2, 1)] for a, b in zip(knots, knots[1:])]
    props = next((f.get("properties") or {} for f in geojson["features"] if (f.get("geometry") or {}).get("type") == "LineString"), {})
    return {"points": pts, "err": err, "from_m": m0, "to_m": m1, "source": props.get("source", "")}


def _lat_lon(line, arc, knots, ms, m) -> List[float]:
    """``[lat, lon]`` of design chainage ``m``: chainage runs in proportion to arc length between two knots."""
    i = max(0, min(len(knots) - 2, bisect.bisect_right(ms, m) - 1))
    (ma, sa), (mb, sb) = knots[i], knots[i + 1]
    s = sa + (m - ma) / ((mb - ma) or 1) * (sb - sa)
    lon, lat = _at(line, arc, s)
    return [round(lat, 6), round(lon, 6)]


def locate(ax: Optional[Dict[str, Any]], m: Optional[float]) -> Optional[Dict[str, Any]]:
    """Position of design chainage ``m`` on the axis: ``{lat, lon, err_m}``; None outside the axis or without one."""
    if not ax or m is None or not (ax["from_m"] <= m <= ax["to_m"]):
        return None
    pts = ax["points"]
    i = max(0, min(len(pts) - 2, bisect.bisect_right([p[0] for p in pts], m) - 1))
    a, b = pts[i], pts[i + 1]
    t = (m - a[0]) / ((b[0] - a[0]) or 1)
    err = next((e[2] for e in ax["err"] if e[0] <= m <= e[1]), None)
    return {"lat": round(a[1] + t * (b[1] - a[1]), 6), "lon": round(a[2] + t * (b[2] - a[2]), 6), "err_m": err}


#: Documents whose printed chainages are design chainages (contract schedules, drawings, curve data, estimate).
#: The main report, presentation, traffic and pavement reports mix existing and design chainage without saying which
#: (observation F-11 of the NH-753B review), and Schedule A lists existing chainages, so their quotes never place an
#: observation.
DESIGN_DOCS = frozenset({"Sch B", "Sch C", "Sch D", "TCS Sch", "TCS", "PnP", "RFD", "Curve Rpt", "BOQ"})
_RANGE_SEP = re.compile(r"^\s*(?:to|-|–)\s*(?:Ch\.\s*|Km\s*)?$", re.I)


def _named(text: str, lo: int, hi: int) -> List[Tuple[int, Optional[int]]]:
    """Design chainages named in ``text`` as ``(from_m, to_m | None)``; ranges ``a to b`` / ``a-b`` kept as one item.

    Skipped: a chainage in an "existing" / "Sch A" context (earlier in the same clause, or "existing" right after it),
    the project extent written as a range, and values outside ``[lo, hi]``.
    """
    hits = list(_CH_TEXT.finditer(text))
    out: List[Tuple[int, Optional[int]]] = []
    i = 0
    while i < len(hits):
        m = hits[i]
        v = int(m.group(1)) * 1000 + int(m.group(2))
        clause = re.split(r"[;:]|\.\s", text[: m.start()])[-1].lower()
        after = text[m.end() : m.end() + 28].lower()
        nxt = hits[i + 1] if i + 1 < len(hits) else None
        end = None
        if nxt and _RANGE_SEP.match(text[m.end() : nxt.start()]):
            end = int(nxt.group(1)) * 1000 + int(nxt.group(2))
            i += 1
        i += 1
        if any(k in clause for k in _EXISTING_CTX) or "existing" in after:
            continue
        if end is not None and v <= lo + 100 and end >= hi - 100:
            continue
        if lo <= v <= hi and (end is None or lo <= end <= hi):
            out.append((v, end))
    return list(dict.fromkeys(out))


def observation_place(obs: Dict[str, Any], lo: int, hi: int) -> Optional[Dict[str, Any]]:
    """Where an observation sits on the corridor, or None ("Not placed"). The one rule used by every screen (B1).

    An observation is placed only when (a) its own words name exactly one design location - one chainage or one
    range - and (b) the verbatim quote of one of its evidence refs, from a document whose chainages are design
    chainages (:data:`DESIGN_DOCS`), states that same chainage (both ends for a range). The ref that states it is
    kept, so every pin opens its source. Nothing is guessed: several locations, an existing chainage, or a chainage
    that no quote states, give None.

    Args:
        obs: Observation with ``title``, ``description`` and ``refs`` (normalised SourceRefs with ``quote``).
        lo: First design chainage of the project (metres).
        hi: Last design chainage of the project (metres).

    Returns:
        ``{design_m, to_m, label, ref, basis}`` (``to_m`` None for a point; ``ref`` the ref id) or None.
    """
    named = _named(f"{obs.get('title', '')}. {obs.get('description', '')}", lo, hi)
    if len(named) != 1:
        return None
    a, b = named[0]
    for ref in obs.get("refs") or []:
        if ref.get("doc_label") not in DESIGN_DOCS:
            continue
        stated = {int(x.group(1)) * 1000 + int(x.group(2)) for x in _CH_TEXT.finditer(str(ref.get("quote") or ""))}
        if a in stated and (b is None or b in stated):
            label = fmt.chainage(a) if b is None else f"{fmt.chainage(a)} to {fmt.chainage(b)}"
            return {"design_m": a, "to_m": b, "label": label, "ref": ref["ref_id"], "basis": f"Stated in {ref.get('label', '')}"}
    return None


def _printed(s: Dict[str, Any]) -> List[str]:
    """Every chainage printed for a structure: its design chainage and each source's raw chainage."""
    out = []
    if s.get("design_ch"):
        out.append(s["design_ch"])
    for src in s.get("sources") or []:
        raw = str(src.get("chainage_raw") or "")
        if re.fullmatch(r"\d{3}\+\d{3}", raw):
            out.append(raw)
        elif re.fullmatch(r"\d{6}", raw):
            out.append(f"{int(raw) // 1000}+{int(raw) % 1000:03d}")
    return list(dict.fromkeys(out))


def links(structures: Sequence[Dict[str, Any]], observations: Sequence[Dict[str, Any]], ids: Sequence[str]) -> Dict[str, List[str]]:
    """Structure id -> observation ids whose title or description names one of the structure's printed chainages.

    Existing-only structures are skipped (their chainage is on the other axis). The match is on the printed text
    (``119+630``) or the metre form a spreadsheet prints (``119630``), as whole numbers only.
    """
    texts = [(o["id"], f"{o.get('title', '')} {o.get('description', '')}") for o in observations]
    out: Dict[str, List[str]] = {}
    for s, sid in zip(structures, ids):
        if (s.get("agreement") or {}).get("state") == "EXISTING_ONLY":
            continue
        pats = []
        for c in _printed(s):
            km, mm = c.split("+")
            pats.append(re.compile(r"(?<![\d.])" + re.escape(c) + r"(?!\d)|(?<!\d)" + km + mm + r"(?!\d)"))
        hit = [oid for oid, t in texts if any(p.search(t) for p in pats)]
        if hit:
            out[sid] = hit
    return out


def neighbours(items: Sequence[Tuple[str, Optional[int]]]) -> Dict[str, List[Optional[str]]]:
    """``id -> [previous id, next id]`` along the design chainage among placed items (``m`` not None)."""
    placed = sorted((m, i) for i, m in items if m is not None)
    out: Dict[str, List[Optional[str]]] = {}
    for k, (_m, i) in enumerate(placed):
        out[i] = [placed[k - 1][1] if k else None, placed[k + 1][1] if k + 1 < len(placed) else None]
    return out
