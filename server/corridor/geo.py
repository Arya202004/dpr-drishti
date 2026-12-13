"""Chainage geometry and links: positions on the KMZ centreline, observation chainages, structure-observation links.

@module   server.corridor.geo
@layer    domain
@stability stable

Pure functions, run once at import time by :func:`server.corridor.build`.

* :func:`axis` - the design chainage axis: ``[m, lat, lon]`` every ``step`` metres, interpolated along the alignment
  polyline between the KMZ chainage points (VIZ_SPEC 4.2: positions are *derived* from chainage, never surveyed),
  with the per-kilometre position error (difference between the polyline length and the chainage interval);
* :func:`locate` - one chainage to ``(lat, lon, err_m)`` on that axis;
* :func:`observation_chainage` - the design chainage an observation cites in its own words (never guessed);
* :func:`links` - observations that name a structure's printed chainage, both ways;
* :func:`neighbours` - previous and next placed structure for each structure (ENT-07 "Nearby").
"""

from __future__ import annotations

import bisect
import math
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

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


def observation_chainage(obs: Dict[str, Any], lo: int, hi: int, existing: Sequence[int] = (), design: Sequence[int] = ()) -> Optional[int]:
    """Design chainage named by an observation: the first ``km+mmm`` in its title, else in its description.

    Skipped: a chainage in an "existing" or "Sch A" context (earlier in the same clause, or "(existing)" right after
    it), a chainage that is one end of the project extent written as a range ("116+670 to 172+900"), and a value
    outside the design extent ``[lo, hi]``. A value within 20 m of a register structure's *existing* chainage and
    nearer to it than to any structure's design chainage is read as an existing chainage and skipped.
    Never guessed: no chainage in the words -> None.
    """
    if obs.get("chainage") not in (None, ""):
        try:
            return int(obs["chainage"])
        except (TypeError, ValueError):
            pass
    for field in ("title", "description"):
        text = str(obs.get(field) or "")
        for m in _CH_TEXT.finditer(text):
            v = int(m.group(1)) * 1000 + int(m.group(2))
            before = text[: m.start()]
            clause = re.split(r"[;:]|\.\s", before)[-1].lower()
            after = text[m.end() : m.end() + 28].lower()
            if any(k in clause for k in _EXISTING_CTX) or "existing" in after:
                continue
            rng = re.match(r"\s*(?:to|-)\s*(?:Ch\.\s*|Km\s*)?(\d{3})\+(\d{3})", text[m.end() :])
            if rng and v <= lo + 100 and int(rng.group(1)) * 1000 + int(rng.group(2)) >= hi - 100:
                continue
            prev = re.search(r"(\d{3})\+(\d{3})\s*(?:to|-)\s*(?:Ch\.\s*|Km\s*)?$", before)
            if prev and v >= hi - 100 and int(prev.group(1)) * 1000 + int(prev.group(2)) <= lo + 100:
                continue
            near_ex = min((abs(v - e) for e in existing), default=99)
            if near_ex <= 20 and near_ex < min((abs(v - d) for d in design), default=99):
                continue
            if lo <= v <= hi:
                return v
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
