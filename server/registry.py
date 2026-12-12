"""Structures register (chainage-ordered, cross-document) and the review-quality panel.

@module    server.registry
@layer     report
@stability stable

Read-only: derived entirely from data already extracted for the run. Routes are in
:mod:`server.api.structures`.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import re, json, pathlib
from .intel.chainage import parse_ch, fmt
from . import alignment as AL

_RID = re.compile(r"^[0-9a-f]{6,16}$")
SEV = ("Critical", "Major", "Minor", "Advisory")


def build_structures(run: Dict[str, Any], extractions: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Merge structure rows from every document into one register by (type, chainage).

    Args:
        run: Stored run.
        extractions: Output of extract for each document.

    Returns:
        {documents, structures, summary, by_type}.
    """
    docs, entries = [], []
    for e in extractions:
        rows = e.get("structures") or []
        if not rows:
            continue
        docs.append({"id": e["id"], "name": e["doc"], "category": e.get("category", "dpr")})
        for r in rows:
            m = parse_ch(r["chainage"])
            if m is not None:
                entries.append(
                    {
                        "doc": e["doc"],
                        "type": r["type"],
                        "m": m,
                        "page": r.get("page"),
                        "row": r.get("row", ""),
                    }
                )
    clusters = []
    for en in sorted(entries, key=lambda x: (x["type"], x["m"])):
        for c in clusters:
            if c["type"] == en["type"] and abs(c["m"] - en["m"]) <= 250 and en["doc"] not in c["by"]:
                c["by"][en["doc"]] = en
                break
        else:
            clusters.append({"type": en["type"], "m": en["m"], "by": {en["doc"]: en}})
    st = None
    try:
        a = AL.alignment_file(run)
        if a:
            st = AL.parse_alignment(a["path"])["stations"]
    except Exception:
        st = None
    names = [d["name"] for d in docs]
    out = []
    for c in sorted(clusters, key=lambda x: x["m"]):
        ms = [v["m"] for v in c["by"].values()]
        missing = [n for n in names if n not in c["by"]]
        if len(c["by"]) > 1 and max(ms) - min(ms) > 5:
            status, note = (
                "Chainage differs",
                f"{fmt(min(ms))} vs {fmt(max(ms))} ({round(max(ms) - min(ms))} m apart)",
            )
        elif missing:
            status, note = "Not in all documents", "Missing from: " + ", ".join(missing)
        else:
            status, note = "Consistent", ""
        ll = AL._locate(st, c["m"]) if st else None
        out.append(
            {
                "type": c["type"],
                "chainage": fmt(min(ms)),
                "ch_m": min(ms),
                "status": status,
                "note": note,
                "sources": [
                    {"doc": d, "chainage": fmt(v["m"]), "page": v["page"], "row": v["row"]}
                    for d, v in c["by"].items()
                ],
                "lat": round(ll[0], 6) if ll else None,
                "lon": round(ll[1], 6) if ll else None,
            }
        )
    summary = {
        "total": len(out),
        "consistent": sum(o["status"] == "Consistent" for o in out),
        "differs": sum(o["status"] == "Chainage differs" for o in out),
        "partial": sum(o["status"] == "Not in all documents" for o in out),
    }
    by_type = {}
    for o in out:
        by_type[o["type"]] = by_type.get(o["type"], 0) + 1
    return {"documents": docs, "structures": out, "summary": summary, "by_type": by_type}


# Known defects planted in the bundled sample DPR (server/demo). Used only to benchmark the sample run.
_PLANTED = [
    (
        "Design speed: 100 km/h in the summary vs 80 km/h in Chapter 3",
        r"design speed[^:]*: two different values",
    ),
    ("Project length: 12.000 km stated vs 11.200 km by chainage", r"project extent|different chainages"),
    (
        "Carriageway width: 7.5 m in the summary vs 7.0 m in Chapter 3",
        r"carriageway[^:]*: two different values",
    ),
    (
        "Design life: 20 years in the summary vs 15 years for traffic",
        r"design life[^:]*: two different values",
    ),
    ("Subgrade CBR: 8 % adopted vs 6 % in test results", r"\bcbr\b[^:]*: two different values"),
    ("Minor bridge chainage: 15+600 in the DPR vs 15+400 in the schedule", "@differs"),
    ("Box culvert at 20+300 in the schedule but not in the DPR", "@partial"),
    ("Civil cost: Rs 185 crore stated vs Rs 34 crore total", r"civil construction cost|conflicting values"),
    ("Line amount differs from quantity x rate (granular sub-base)", r"quantity . rate|quantity × rate"),
    ("Column total does not equal the sum of items", r"column total"),
    (
        "Widening length does not match the chainage difference (3 reaches)",
        r"length . chainage difference|length ≠",
    ),
]


def build_quality(run: Dict[str, Any], structures: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Review-quality figures: evidence rate, officer decisions and precision, confidence mix and (for the
    sample run) the planted-defect benchmark.

    Args:
        run: Stored run.
        structures: Structures register, needed to score two benchmark items.

    Returns:
        Quality panel payload; benchmark is None for non-sample runs.
    """
    F = run.get("findings", [])
    n = len(F)
    grounded = sum(1 for f in F if f.get("evidence"))
    dec = {"accept": 0, "dismiss": 0, "pending": 0}
    for f in F:
        dec[f.get("decision") if f.get("decision") in ("accept", "dismiss") else "pending"] += 1
    by_conf = {
        "high": sum(1 for f in F if (f.get("confidence") or 0) >= 0.75),
        "medium": sum(1 for f in F if 0.5 <= (f.get("confidence") or 0) < 0.75),
        "low": sum(1 for f in F if (f.get("confidence") or 0) < 0.5),
    }
    decided = dec["accept"] + dec["dismiss"]
    Q = {
        "total": n,
        "with_evidence": grounded,
        "evidence_rate": round(grounded / n * 100) if n else 0,
        "decisions": dec,
        "officer_precision": round(dec["accept"] / decided * 100) if decided else None,
        "confidence": by_conf,
        "benchmark": None,
    }
    first = (run.get("docs") or [{}])[0].get("name", "")
    if first.startswith("Demo DPR"):
        txt = [(f, (f.get("title", "") + " " + f.get("description", "")).lower()) for f in F]
        rows = []
        for label, rx in _PLANTED:
            if rx.startswith("@"):
                sm = (structures or {}).get("summary", {})
                ok = bool(sm.get("differs" if rx == "@differs" else "partial"))
                rows.append({"defect": label, "found": ok, "by": "Structures register" if ok else ""})
                continue
            hit = next((f for f, t in txt if re.search(rx, t, re.I)), None)
            rows.append({"defect": label, "found": bool(hit), "by": hit.get("title", "")[:90] if hit else ""})
        Q["benchmark"] = {"rows": rows, "found": sum(r["found"] for r in rows), "total": len(rows)}
    return Q
