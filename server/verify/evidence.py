"""Evidence linking: every observation to document, chapter/section, page, table reference, value and
requirement.

@module    server.verify.evidence
@layer     verify
@stability stable

Also the provenance guard: a quote that cannot be found on its cited page marks the observation as unverified.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from ..intel.structure import section_of, chapter_of


def enrich(
    findings: List[Dict[str, Any]],
    docs: List[Dict[str, Any]],
    intel: Dict[str, Any],
    cat_of: Optional[Dict[str, str]] = None,
) -> None:
    """Add chapter, section and document category to every evidence item.

    Args:
        findings: Findings (modified in place).
        docs: Documents.
        intel: Analysis per document id.
        cat_of: Category per document id.

    Returns:
        None
    """
    byid = {d["id"]: d for d in docs}
    for f in findings:
        for e in f["evidence"]:
            d = byid.get(e.get("docid"))
            if not d:
                continue
            e["doc_category"] = (cat_of or {}).get(d["id"], e.get("doc_category", "dpr"))
            pg = e.get("page")
            ol = (intel.get(d["id"]) or {}).get("outline")
            if ol and pg and d["kind"] in ("pdf", "docx"):
                c, s = chapter_of(ol, pg), section_of(ol, pg)
                if c:
                    e["chapter"] = f"{c['num']} {c['title']}".strip()
                if s and (not c or s is not c):
                    e["section"] = f"{s['num']} {s['title']}".strip()
            elif d["kind"] in ("xlsx", "pptx") and pg and pg <= len(d["pages"]):
                e["chapter"] = (
                    d["pages"][pg - 1].get("label")
                    or ("sheet" if d["kind"] == "xlsx" else "slide") + f" {pg}"
                )
            if pg and pg <= len(d["pages"]):
                dr = d["pages"][pg - 1].get("drawing")
                if dr:
                    e["drawing_ref"] = " · ".join(f"{k.replace('_', ' ')} {v}" for k, v in dr.items())
    return findings


import re
from ..intel.textutil import norm_tokens
from ..intel.codes import extract_codes

SYNTH = re.compile(r"^(recomputed sum|\d+ headings scanned|calculated|page \d+ has)", re.I)


def value_in_quote(value: float, quote: str) -> bool:
    """True when ``value`` is written in ``quote`` (allowing a unit rescale such as rupees shown in crore).

    Why: an observation that cites a figure must show it. A value that cannot be found in its own quote means
    the extraction or the comparison picked the wrong number, and the officer should not rely on it.

    Args:
        value: Number the finding relies on.
        quote: Evidence text.

    Returns:
        True when some number in the quote equals the value, or equals it times a power of ten.
    """
    nums = []
    for m in re.finditer(r"(?<![\d\.])\d[\d,]*(?:\.\d+)?", quote or ""):
        try:
            nums.append(float(m.group(0).replace(",", "")))
        except ValueError:
            pass
    for n in nums:
        for k in (1, 10, 100, 1e3, 1e5, 1e6, 1e7, 1e-1, 1e-2, 1e-3, 1e-5, 1e-6, 1e-7):
            if abs(n * k - value) <= max(0.006 * abs(value), 1e-6):
                return True
    return False


def verify_quotes(findings: List[Dict[str, Any]], docs: List[Dict[str, Any]]) -> None:
    """Provenance guard: every quoted evidence string must be found on the cited page, otherwise the
    finding is tagged unverified.

    Args:
        findings: Findings (modified in place).
        docs: Documents.

    Returns:
        None
    """
    byid = {d["id"]: d for d in docs}
    cache = {}
    for f in findings:
        ok_all = True
        value_bad = False
        checked = 0
        for e in f["evidence"]:
            d = byid.get(e.get("docid"))
            q = (e.get("quote") or "").strip()
            if not d or not e.get("page") or not q or SYNTH.match(q) or e.get("role") == "other":
                e["verified"] = None
                continue
            k = (d["id"], e["page"])
            if k not in cache:
                cache[k] = set(norm_tokens(d["pages"][e["page"] - 1].get("text", "")))
            qt = [t for t in norm_tokens(q)]
            if len(qt) < 3:
                e["verified"] = None
                continue
            ok = bool(qt) and sum(1 for t in qt if t in cache[k]) / len(qt) >= 0.6
            e["verified"] = ok
            checked += 1
            ok_all &= ok
            if isinstance(e.get("value"), (int, float)) and not isinstance(e.get("value"), bool):
                e["value_in_quote"] = value_in_quote(e["value"], q)
                if not e["value_in_quote"]:
                    value_bad = True
        f["grounded"] = (True if ok_all else False) if checked else None
        if value_bad:  # a requirement or finding must quote the number it relies on
            f["confidence"] = round(f["confidence"] * 0.85, 2)
            f.setdefault("tags", []).append("value-not-in-quote")
        if checked and not ok_all:
            f["confidence"] = round(f["confidence"] * 0.8, 2)
            f.setdefault("tags", []).append("evidence-unverified")
    return findings


REASON = {
    "Critical": (
        "Affects approval: a figure or fact that changes the project's financial or technical "
        "basis (e.g. a stated total, cost, length or lane configuration that disagrees with its "
        "source)."
    ),
    "Major": (
        "Material deviation or inconsistency that must be resolved before the DPR can be accepted, "
        "but does not by itself change the sanctioned basis."
    ),
    "Minor": "Presentation, completeness or hygiene issue that should be corrected in the next revision.",
    "Advisory": "For the reviewer's awareness; depends on context or on a source that could not be verified officially.",
}
CHECK_REASON = {
    "arith.column_total": "A total that disagrees with its items changes quantities / costs used for sanction.",
    "chainage.length_mismatch": "Length and chainages must agree; schedules and quantities are derived from them.",
    "chainage.extent_conflict": (
        "The project extent defines scope and cost; conflicting extents put the whole package "
        "basis in doubt."
    ),
    "chainage.extent_vs_length": (
        "The stated project length drives cost per km and scope; it must equal the end minus start "
        "chainage."
    ),
    "contamination.nh": "Text from another project suggests copied content; its data may not apply to this corridor.",
    "geometry.curve_length": "Curve geometry feeds alignment, quantities and design-speed checks.",
    "structure.missing_items": "Content the reference outline expects may be absent; the list is a prompt, not a verdict.",
    "consistency.cost_unit_slip": "A cost that is exactly a power of ten away from another is almost always a unit written wrongly; it changes the sanctioned amount.",
    "consistency.civil_cost": "Two different civil costs put the sanctioned amount in doubt.",
    "consistency.project_cost": "Two different project costs put the sanctioned amount in doubt.",
    "consistency.structure_count": "The number of structures drives quantities, cost and the inspection list.",
    "schedule.missing": "Structures in the schedule that the DPR does not carry are not designed or costed.",
    "schedule.extra": "Structures the schedule does not list may be unapproved scope.",
    "schedule.chainage_shift": "A structure at two chainages cannot be located, designed or costed reliably.",
    "schedule.type_mismatch": "The structure type decides design, quantities and cost.",
    "schedule.span_mismatch": "The span decides the structure cost and the waterway provided.",
    "code.mixed_edition": "Design basis may combine incompatible editions of a code.",
}


def attach_reason(findings: List[Dict[str, Any]]) -> None:
    """Attach the plain-language reason for each finding's severity.

    Args:
        findings: Findings (modified in place).

    Returns:
        None
    """
    for f in findings:
        base = REASON.get(f["severity"], "")
        f["severity_reason"] = (
            CHECK_REASON.get(f["check"], "") + (" " if CHECK_REASON.get(f["check"]) else "") + base
        )
    return findings


def attach_clauses(findings: List[Dict[str, Any]], ref_doc: Dict[str, Any]) -> None:
    """Record the codes the reference itself cites on a page, as the basis relied upon.

    Args:
        findings: Findings (modified in place).
        ref_doc: Reference document.

    Returns:
        None
    """
    by_page = {}
    if ref_doc.get("code_pages"):
        for pg, L in ref_doc["code_pages"].items():
            by_page[int(pg)] = L
    else:
        for c in extract_codes(ref_doc):
            by_page.setdefault(c["page"], []).append(c)
    for f in findings:
        for e in f["evidence"]:
            if e.get("role") == "reference" and e.get("page") in by_page:
                cs = by_page[e["page"]]
                names = sorted({f"{c['code']}" + (f":{c['edition']}" if c["edition"] else "") for c in cs})[
                    :4
                ]
                r = f["requirement"]
                r["cited_codes"] = names
                r["clause_note"] = (
                    f"The IRC / MoRTH baseline cites {', '.join(names)} on p. {e.get('plabel') or e['page']} where this requirement appears."
                )
                break
    return findings
