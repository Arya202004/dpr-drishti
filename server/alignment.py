"""Alignment map data and Google Earth (KMZ) export for a review run.

@module    server.alignment
@layer     report
@stability stable

Reads the alignment KML/KMZ attached as a supporting document, places the run's observations on it by
chainage, and returns JSON for the map tab or a KMZ for Google Earth. Pure logic; the HTTP routes are in
:mod:`server.api.alignment`.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple, Union

import io, re, json, math, zipfile, pathlib
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape
from .intel.chainage import all_chainages, fmt
from . import config

_RID = re.compile(r"^[0-9a-f]{6,16}$")
_CH = re.compile(r"^\s*(?:CH\.?\s*)?(\d{1,3})\s*\+\s*(\d{1,3}(?:\.\d+)?)\s*$", re.I)
_cache = {}
SEV_COL = {"Critical": "#d62f2f", "Major": "#f58c1e", "Minor": "#e6b800", "Advisory": "#3a8fd9"}
SEV_KML = {
    "Critical": "ff2f2fd6",
    "Major": "ff1e8cf5",
    "Minor": "ff00b8e6",
    "Advisory": "ffd98f3a",
}  # aabbggrr


def _strip(t):
    return t.split("}")[-1]


def _rdp(pts, eps):
    """Douglas-Peucker on [lat, lon] points (iterative, eps in degrees)."""
    if len(pts) < 3:
        return pts
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        (ax, ay), (bx, by) = pts[a], pts[b]
        dx, dy = bx - ax, by - ay
        n = math.hypot(dx, dy) or 1e-12
        far, idx = 0.0, -1
        for i in range(a + 1, b):
            d = abs(dy * (pts[i][0] - ax) - dx * (pts[i][1] - ay)) / n
            if d > far:
                far, idx = d, i
        if far > eps and idx > 0:
            keep[idx] = True
            stack += [(a, idx), (idx, b)]
    return [p for p, k in zip(pts, keep) if k]


def _km(a, b):
    R = 6371008.8
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dl = math.radians(b[1] - a[1])
    dp = p2 - p1
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))


def parse_alignment(path: Union[str, pathlib.Path]) -> Dict[str, Any]:
    """Read chainage markers and long design lines from a KML/KMZ file (cached by path and mtime).

    Args:
        path: KML or KMZ file.

    Returns:
        {'stations': [(chainage_m, lat, lon, label)], 'lines': [[[lat, lon], ...]]}.
    """
    p = pathlib.Path(path)
    key = (str(p), p.stat().st_mtime)
    if key in _cache:
        return _cache[key]
    raw = p.read_bytes()
    if p.suffix.lower() == ".kmz":
        z = zipfile.ZipFile(io.BytesIO(raw))
        raw = z.read(next(n for n in z.namelist() if n.lower().endswith(".kml")))
    root = ET.fromstring(raw.lstrip(b"\xef\xbb\xbf"))
    stations, lines = {}, []
    for pm in root.iter():
        if _strip(pm.tag) != "Placemark":
            continue
        nm = next((e.text or "" for e in pm if _strip(e.tag) == "name"), "").strip()
        for e in pm.iter():
            if _strip(e.tag) != "coordinates" or not (e.text or "").strip():
                continue
            pts = []
            for tok in e.text.split():
                q = tok.split(",")
                if len(q) < 2:
                    continue
                try:
                    lon, lat = float(q[0]), float(q[1])
                except ValueError:
                    continue
                if abs(lon) > 1e-6 or abs(lat) > 1e-6:
                    pts.append([lat, lon])  # CAD exports pad with a 0,0 vertex
            if not pts:
                continue
            m = _CH.match(nm)
            if m and len(pts) == 1:
                stations.setdefault(int(m.group(1)) * 1000 + float(m.group(2)), (pts[0][0], pts[0][1], nm))
            elif len(pts) > 1:
                lines.append(pts)
    st = sorted((c, v[0], v[1], v[2]) for c, v in stations.items())
    # Long design lines only (carriageway edges, centre line); thousands of short CAD ticks are dropped. Thinned to keep the payload small.
    long_lines = sorted(
        ((sum(_km(l[i], l[i + 1]) for i in range(len(l) - 1)), l) for l in lines), key=lambda x: -x[0]
    )
    out = [_rdp(l, 2.5e-5) for L, l in long_lines[:40] if L > 500]
    res = {"stations": st, "lines": out}
    _cache.clear()
    _cache[key] = res
    return res


def _locate(st, ch):
    """Interpolate a chainage (metres) onto the marker polyline -> (lat, lon) or None if outside the surveyed range."""
    if not st or ch < st[0][0] - 1 or ch > st[-1][0] + 1:
        return None
    lo, hi = 0, len(st) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if st[mid][0] <= ch:
            lo = mid
        else:
            hi = mid
    a, b = st[lo], st[min(lo + 1, len(st) - 1)]
    if b[0] == a[0] or b[0] - a[0] > 500:
        return (a[1], a[2])  # gap in the survey data: do not interpolate across it
    t = (ch - a[0]) / (b[0] - a[0])
    return (a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def _finding_text(f):
    bits = [f.get("title", ""), f.get("description", "")]
    for e in f.get("evidence", []) or []:
        if e.get("role") == "reference":
            continue  # a baseline document's own chainages say nothing about where this project's observation is
        bits += [str(e.get("value", "")), str(e.get("loc", "")), str(e.get("quote", ""))[:200]]
    return " ".join(b for b in bits if b)


def pins_for(run: Dict[str, Any], st: List[tuple]) -> Tuple[List[Dict[str, Any]], int]:
    """Place observations on the alignment by the first chainage they mention.

    Args:
        run: Stored run.
        st: Stations from parse_alignment.

    Returns:
        (pins, number of observations that could not be placed).
    """
    pins, unmapped = [], 0
    for f in run.get("findings", []):
        hit = None
        for ch, _ in all_chainages(_finding_text(f)):
            ll = _locate(st, ch)
            if ll:
                hit = (ch, ll)
                break
        if not hit:
            unmapped += 1
            continue
        pins.append(
            {
                "id": f["id"],
                "sev": f.get("severity", ""),
                "title": f.get("title", ""),
                "category": f.get("category", ""),
                "scope": f.get("scope", "dpr"),
                "ch": fmt(hit[0]),
                "ch_m": hit[0],
                "lat": round(hit[1][0], 6),
                "lon": round(hit[1][1], 6),
                "status": f.get("status", ""),
            }
        )
    return pins, unmapped


def alignment_file(run: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The alignment KML/KMZ attached to the run, if any.

    Args:
        run: Stored run.

    Returns:
        Support entry or None.
    """
    for s in run.get("support", []) or []:
        if (
            s.get("kind") == "geo"
            and str(s.get("path", "")).lower().endswith((".kml", ".kmz"))
            and pathlib.Path(s["path"]).exists()
        ):
            return s
    return None


def build_payload(run: Dict[str, Any]) -> Dict[str, Any]:
    """Everything the map tab needs: alignment, design lines, bounds and pins.

    Args:
        run: Stored run.

    Returns:
        {available: False[, reason]} or the full payload.
    """
    s = alignment_file(run)
    if not s:
        return {"available": False}
    g = parse_alignment(s["path"])
    st = g["stations"]
    if not st:
        return {
            "available": False,
            "reason": "The alignment file has no chainage markers (names like 120+400) to place observations on.",
        }
    pins, unmapped = pins_for(run, st)
    lat = [x[1] for x in st]
    lon = [x[2] for x in st]
    return {
        "available": True,
        "source": s.get("name", ""),
        "range": [st[0][0], st[-1][0]],
        "range_label": [fmt(st[0][0]), fmt(st[-1][0])],
        "bounds": [[min(lat), min(lon)], [max(lat), max(lon)]],
        "alignment": [[round(a, 6), round(b, 6), c] for c, a, b, _ in st],
        "lines": [[[round(a, 6), round(b, 6)] for a, b in l] for l in g["lines"]],
        "pins": pins,
        "unmapped": unmapped,
        "total": len(run.get("findings", [])),
    }


def build_kmz(run: Dict[str, Any], rid: str) -> Optional[io.BytesIO]:
    """Build a KMZ of the alignment and observations for Google Earth.

    Args:
        run: Stored run.
        rid: Run id (used in the document name).

    Returns:
        KMZ bytes, or None when no alignment file is attached.
    """
    P = build_payload(run)
    if not P.get("available"):
        return None
    f_by = {f["id"]: f for f in run.get("findings", [])}
    css = "".join(
        f'<Style id="s{k}"><IconStyle><color>{c}</color><scale>1.1</scale><Icon><href>http://maps.google.com/mapfiles/kml/shapes/placemark_circle.png</href></Icon></IconStyle><LabelStyle><scale>0.8</scale></LabelStyle></Style>'
        for k, c in SEV_KML.items()
    )
    css += (
        "<Style "
        'id="aln"><LineStyle><color>ff1e8cf5</color><width>3</width></LineStyle></Style><Style '
        'id="ln"><LineStyle><color>b0ffffff</color><width>1</width></LineStyle></Style>'
    )
    folders = []
    for sev in SEV_KML:
        pm = []
        for p in sorted((x for x in P["pins"] if x["sev"] == sev), key=lambda x: x["ch_m"]):
            f = f_by.get(p["id"], {})
            ev = (f.get("evidence") or [{}])[0]
            desc = (
                f"<b>{escape(sev)}</b> · {escape(p['category'])} · chainage {escape(p['ch'])}<br/><br/>{escape(f.get('description', ''))}<br/><br/>"
                f"<b>Evidence:</b> {escape(str(ev.get('doc', '')))} p.{escape(str(ev.get('page', '')))} · {escape(str(ev.get('value', ''))[:160])}<br/>"
                f"<b>Suggested action:</b> {escape(str(f.get('action', '')))}<br/><b>Status:</b> {escape(p['status'])}<br/><i>Generated by DPR Drishti; for officer review.</i>"
            )
            pm.append(
                f'<Placemark><name>{escape(p["ch"] + " " + p["title"][:70])}</name><styleUrl>#s{sev}</styleUrl><description><![CDATA[{desc}]]></description><Point><coordinates>{p["lon"]},{p["lat"]},0</coordinates></Point></Placemark>'
            )
        folders.append(f'<Folder><name>{sev} ({len(pm)})</name>{"".join(pm)}</Folder>')
    ln = "".join(
        f'<Placemark><name>Design line {i + 1}</name><styleUrl>#ln</styleUrl><LineString><tessellate>1</tessellate><coordinates>{" ".join(f"{b},{a},0" for a, b in l)}</coordinates></LineString></Placemark>'
        for i, l in enumerate(P["lines"][:20])
    )
    al = f'<Placemark><name>Alignment {P["range_label"][0]} to {P["range_label"][1]}</name><styleUrl>#aln</styleUrl><LineString><tessellate>1</tessellate><coordinates>{" ".join(f"{b},{a},0" for a, b, _ in P["alignment"])}</coordinates></LineString></Placemark>'
    kml = (
        f'<?xml version="1.0" encoding="UTF-8"?><kml xmlns="http://www.opengis.net/kml/2.2"><Document><name>DPR Drishti observations ({escape(rid)})</name>'
        f'<description>{P["total"] - P["unmapped"]} of {P["total"]} observations carry a chainage inside the surveyed alignment and are shown here.</description>{css}'
        f'<Folder><name>Alignment</name>{al}{ln}</Folder>{"".join(folders)}</Document></kml>'
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("doc.kml", kml)
    buf.seek(0)
    return buf
