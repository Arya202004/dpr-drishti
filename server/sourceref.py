"""SourceRef: the one data shape for "where a fact comes from" (R-SRC; COPY_DECK A4).

@module   server.sourceref
@layer    domain
@stability stable

Every fact shown as text - observation evidence, structure sources, project facts, sign counts - points at one or more
refs. A ref is enough for the interface to show ``Document - page N`` and to open the shared source pane at that page
with the quoted text boxed::

    {
      "ref_id": "r_0001",              # stable inside a review
      "doc_id": "d_dpr",               # document of the review (GET /api/v2/reviews/<rid>/documents)
      "doc_label": "DPR",              # short name (DOC-01 .. DOC-15)
      "doc_title": "NH 753B Draft DPR (Main Report)-R1.pdf",
      "kind": "pdf" | "xlsx" | "pptx" | "kmz" | "derived",
      "page": 40,                      # PDF page (or slide number for pptx); null for xlsx / kmz
      "printed_page": null,            # when known and different (REF-02)
      "locator": {"sheet": "Forest-LA", "range": "B5:J5"} | {"slide": 12} | {"chainage": "117+300"} | {},
      "bbox": [x0, y0, x1, y1],        # PDF points, rotation applied, origin top-left; null when not located
      "page_size": [w, h],
      "quote": "approximately 45.2631 Ha of reserved forest land needs to be diverted",
      "quote_verified": true,          # SRC-06 evidence line
      "evidence_line": "Quote found on the cited page.",
      "value": "45.2631 ha RF",        # what the ref supports, as the analyst wrote it
      "label": "DPR - page 40",        # visible text (REF-01 .. REF-06)
      "aria": "Open NH 753B Draft DPR (Main Report)-R1.pdf, page 40"
    }

:func:`label_for` is the only place the visible text is composed, so the source pane, print and exports agree.
"""

from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Optional

EVIDENCE_LINES = {
    True: "Quote found on the cited page.",
    False: "Quote not matched on the page; read the page before deciding.",
    None: "Value recomputed from the cited figures.",
}

#: Order of authority when several sources support one fact (REF-08): Sch B, then BOQ, then drawings, then DPR.
AUTHORITY = ["Sch B", "BOQ", "PnP", "RFD", "TCS", "TCS Sch", "Sch A", "Sch C", "Sch D", "DPR", "Pavement", "Traffic", "Curve Rpt", "PPT", "KMZ"]


def _range_text(rng: str) -> str:
    """``B5:J5`` -> ``cells B5 to J5``; ``C21`` -> ``cell C21`` (REF-03)."""
    parts = [p for p in str(rng).replace("$", "").split(":") if p]
    if len(parts) == 2 and parts[0] != parts[1]:
        return f"cells {parts[0]} to {parts[1]}"
    return f"cell {parts[0]}" if parts else ""


def label_for(ref: Dict[str, Any]) -> Dict[str, str]:
    """Visible text and accessible name of a ref (COPY_DECK A4).

    Returns:
        ``{label, aria}``.
    """
    lab = ref.get("doc_label") or "Document"
    title = ref.get("doc_title") or lab
    kind = ref.get("kind")
    loc = ref.get("locator") or {}
    if kind == "xlsx":
        sheet = re.sub(r"\s*\(hidden sheet\)\s*$", "", str(loc.get("sheet", ""))).strip()
        rng = _range_text(loc.get("range", ""))
        return {"label": f"{lab} - sheet {sheet}, {rng}".rstrip(", "), "aria": f"Open {title}, sheet {sheet}, {rng}"}
    if kind == "pptx":
        n = loc.get("slide") or ref.get("page")
        return {"label": f"{lab} - slide {n}", "aria": f"Open {title}, slide {n}"}
    if kind == "kmz":
        ch = loc.get("chainage", "")
        return {"label": f"{lab} - point Km {ch}", "aria": f"Show {lab} point Km {ch} on the Corridor Map"}
    if kind == "derived":
        return {"label": f"Derived from {ref.get('derived_from', lab)}", "aria": "Open the inputs of this value"}
    n = ref.get("page")
    if loc.get("sheet_no"):
        return {"label": f"{lab} - sheet {loc['sheet_no']} (page {n})", "aria": f"Open {title}, sheet {loc['sheet_no']}, PDF page {n}"}
    return {"label": f"{lab} - page {n}", "aria": f"Open {title}, page {n}"}


def make(raw: Dict[str, Any], docs: Dict[str, Dict[str, Any]], ref_id: str) -> Dict[str, Any]:
    """Normalise one evidence / source record of FINAL_ANALYSIS.json (or a mapped engine evidence) into a ref.

    Args:
        raw: Record with ``doc_id``, ``page`` and/or ``locator``, ``quote``, ``bbox`` ...
        docs: Documents of the review by id (for title and kind).
        ref_id: Id to assign.

    Returns:
        A ref (see module docstring).
    """
    d = docs.get(raw.get("doc_id", ""), {})
    kind = d.get("kind") or raw.get("kind") or "pdf"
    loc = {k: v for k, v in (raw.get("locator") or {}).items() if k in ("sheet", "range", "slide", "chainage", "sheet_no", "pages", "what")}
    page = raw.get("page")
    if kind == "pptx" and not loc.get("slide") and page:
        loc["slide"] = page
    if kind == "xlsx":
        page = None
    qv = raw.get("quote_verified")
    ref = {
        "ref_id": ref_id,
        "doc_id": raw.get("doc_id", ""),
        "doc_label": d.get("label") or raw.get("doc_label", ""),
        "doc_title": d.get("name") or raw.get("doc", ""),
        "kind": kind,
        "page": int(page) if isinstance(page, (int, float)) or (isinstance(page, str) and page.isdigit()) else None,
        "printed_page": raw.get("printed_page"),
        "locator": loc,
        "bbox": raw.get("bbox"),
        "page_size": raw.get("page_size"),
        "quote": raw.get("quote", ""),
        "quote_verified": qv if qv is not None else None,
        "evidence_line": EVIDENCE_LINES.get(qv if isinstance(qv, bool) else None),
        "value": raw.get("value"),
    }
    if raw.get("quote_as_cited"):
        ref["quote_as_cited"] = raw["quote_as_cited"]
    if raw.get("value_basis"):  # "derived" (computed from the quote) or "page" (printed on the page outside the quote)
        ref["value_basis"] = raw["value_basis"]
        ref["value_note"] = raw.get("value_note", "")
    ref.update(label_for(ref))
    return ref


def order(refs: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Refs ordered by documentary authority (REF-08), stable within one document."""
    rank = {lab: i for i, lab in enumerate(AUTHORITY)}
    return sorted(refs, key=lambda r: rank.get(r.get("doc_label", ""), len(rank)))


def resolvable(ref: Dict[str, Any]) -> Optional[str]:
    """Why a ref cannot be opened, or ``None`` when it has what the viewer needs (used by tests and the importer)."""
    if not ref.get("doc_id"):
        return "no document"
    k = ref.get("kind")
    if k == "pdf" and not ref.get("page"):
        return "no page"
    if k == "xlsx" and not ((ref.get("locator") or {}).get("sheet") and (ref.get("locator") or {}).get("range")):
        return "no sheet or range"
    if k == "pptx" and not (ref.get("locator") or {}).get("slide"):
        return "no slide"
    return None
