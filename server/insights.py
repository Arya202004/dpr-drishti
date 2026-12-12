"""Derived, read-only views of a run for visual front-end components.

@module   server.insights
@layer    report
@stability beta

* :func:`drawing_pins` - where each observation's evidence sits on a document page (normalised 0-1 box),
so the
  drawing viewer can overlay pins on the page image.
* :func:`chainage_timeline` - observations bucketed by chainage with severity counts, for the heat-strip
chart.

Both are pure functions of the stored run (no extraction, no AI), so they are cheap and deterministic.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from .intel.chainage import all_chainages, fmt

SEVERITIES = ("Critical", "Major", "Minor", "Advisory")


def normalise_box(loc: Optional[Dict[str, Any]]) -> Optional[List[float]]:
    """Convert an evidence location (PDF points) to a normalised ``[x0, y0, x1, y1]`` box in 0..1.

    Args:
        loc: Evidence ``loc`` object ``{box:[x0,y0,x1,y1], page_w, page_h}`` or ``None``.

    Returns:
        The clamped, rounded box, or ``None`` when the evidence carries no usable location.
    """
    if not loc or not loc.get("box") or not loc.get("page_w") or not loc.get("page_h"):
        return None
    x0, y0, x1, y1 = loc["box"]
    w, h = float(loc["page_w"]), float(loc["page_h"])
    c = lambda v: round(min(1.0, max(0.0, v)), 4)
    return [c(x0 / w), c(y0 / h), c(x1 / w), c(y1 / h)]


def drawing_pins(
    run: Dict[str, Any], category: Optional[str] = None, docid: Optional[str] = None
) -> Dict[str, Any]:
    """Group findings by the document page their evidence points to.

    Args:
        run: Stored run.
        category: Only documents of this category (for example ``drawings``).
        docid: Only this document.

    Returns:
        ``{documents:[{docid, name, category, kind, npages, pages:[{page, label, pins:[{finding_id, severity,
        title, role, bbox, quote, value}]}]}], totals:{pins, with_bbox, findings}}``. ``bbox`` is null when the
        evidence has no location (page-level association only). Pages without pins are omitted.
    """
    docs = {d["id"]: d for d in run.get("docs", [])}
    by_doc: Dict[str, Dict[int, Dict[str, Any]]] = {}
    pins = boxed = 0
    seen_f = set()
    for f in run.get("findings", []):
        for e in f.get("evidence") or []:
            did, page = e.get("docid"), e.get("page")
            if did not in docs or not isinstance(page, int):
                continue
            if docid and did != docid:
                continue
            if category and docs[did].get("category", "dpr") != category:
                continue
            pg = by_doc.setdefault(did, {}).setdefault(
                page, {"page": page, "label": e.get("plabel"), "pins": []}
            )
            bbox = normalise_box(e.get("loc"))
            pg["pins"].append(
                {
                    "finding_id": f["id"],
                    "severity": f.get("severity", ""),
                    "title": f.get("title", ""),
                    "role": e.get("role", ""),
                    "bbox": bbox,
                    "quote": (e.get("quote") or "")[:160],
                    "value": e.get("value"),
                }
            )
            pins += 1
            boxed += bbox is not None
            seen_f.add(f["id"])
    out = []
    for did, pages in by_doc.items():
        d = docs[did]
        out.append(
            {
                "docid": did,
                "name": d.get("name", ""),
                "category": d.get("category", "dpr"),
                "kind": d.get("kind", ""),
                "npages": d.get("npages", 0),
                "pages": [pages[n] for n in sorted(pages)],
            }
        )
    out.sort(key=lambda d: (d["category"] != "drawings", d["name"]))
    return {"documents": out, "totals": {"pins": pins, "with_bbox": boxed, "findings": len(seen_f)}}


def _finding_text(f: Dict[str, Any]) -> str:
    """Concatenate the text of a finding in which a chainage may be quoted."""
    bits = [f.get("title", ""), f.get("description", "")]
    for e in f.get("evidence", []) or []:
        if e.get("role") == "reference":
            continue  # a baseline document's own chainages say nothing about where this project's observation is
        bits += [str(e.get("value", "")), str(e.get("quote", ""))[:200]]
    return " ".join(b for b in bits if b)


def chainage_timeline(run: Dict[str, Any], bin_m: int = 500) -> Dict[str, Any]:
    """Bucket observations along the corridor by chainage.

    Args:
        run: Stored run.
        bin_m: Bin width in metres (clamped to 50..10000).

    Returns:
        ``{bin_m, range:[min_m, max_m]|None, bins:[{start_m, end_m, label, counts:{Critical..Advisory}, total,
        ids}], located, unlocated, total}``. An observation is placed at the first chainage mentioned in its
        title, description or evidence; those without one are counted in ``unlocated``. Empty bins between the
        first and last are included so the strip has no gaps.
    """
    bin_m = min(10000, max(50, int(bin_m)))
    buckets: Dict[int, Dict[str, Any]] = {}
    unlocated = 0
    findings = run.get("findings", [])
    for f in findings:
        chs = all_chainages(_finding_text(f))
        if not chs:
            unlocated += 1
            continue
        start = int(chs[0][0] // bin_m * bin_m)
        b = buckets.setdefault(start, {"counts": {s: 0 for s in SEVERITIES}, "ids": []})
        if f.get("severity") in b["counts"]:
            b["counts"][f["severity"]] += 1
        b["ids"].append(f["id"])
    bins: List[Dict[str, Any]] = []
    if buckets:
        lo, hi = min(buckets), max(buckets)
        n = min(2000, (hi - lo) // bin_m + 1)
        for i in range(n):
            s = lo + i * bin_m
            b = buckets.get(s, {"counts": {x: 0 for x in SEVERITIES}, "ids": []})
            bins.append(
                {
                    "start_m": s,
                    "end_m": s + bin_m,
                    "label": f"{fmt(s)} - {fmt(s + bin_m)}",
                    "counts": b["counts"],
                    "total": sum(b["counts"].values()),
                    "ids": b["ids"],
                }
            )
    return {
        "bin_m": bin_m,
        "range": [bins[0]["start_m"], bins[-1]["end_m"]] if bins else None,
        "bins": bins,
        "located": len(findings) - unlocated,
        "unlocated": unlocated,
        "total": len(findings),
    }
