"""Shared check infrastructure: context object, evidence builder, finding factory and severity calibration.

@module    server.verify.common
@layer     verify
@stability stable

Every check receives a :class:`Ctx` and appends findings through :func:`add`. Severity ceilings cap checks
that compare against a reference project (not an official clause) or are heuristic, so the tool never
over-claims.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import re, itertools
from ..intel.textutil import sim, norm_tokens

_ctr = itertools.count(1)
STATUS = "For officer review"
_RANK = {"Critical": 0, "Major": 1, "Minor": 2, "Advisory": 3}
# Cost, length, extent and chainage-arithmetic conflicts are deliberately not capped here: they change the
# approval basis, so an officer must see them at Major or above.
# Calibration: ceilings for checks that compare against a *reference project* (not an official clause) or whose signal is heuristic.
SEV_CEIL_EXACT = {
    "table.values": "Advisory",
    "table.missing": "Advisory",
    "structure.missing_items": "Minor",
    "chainage.outside_extent": "Minor",
    "cross.chainage_outside": "Minor",
    "xlsx.external": "Minor",
    "visual.hidden_text": "Minor",
    "visual.unreadable": "Minor",
    "geo.length_vs_dpr": "Minor",
    "register.count": "Minor",
    "contamination.nh": "Minor",
    "drawing.not_in_schedule": "Minor",
    "cross.fact.design_speed": "Advisory",
}
SEV_CEIL_PREFIX = (("rule.", "Advisory"), ("param.", "Advisory"))


def _ceil(check):
    if check in SEV_CEIL_EXACT:
        return SEV_CEIL_EXACT[check]
    if check == "param.not_stated":
        return None
    return next((v for k, v in SEV_CEIL_PREFIX if check.startswith(k)), None)


class Ctx:
    """Everything a check needs: profile (benchmark), target documents and their derived intel."""

    def __init__(self, profile, docs, intel):
        self.profile, self.docs, self.intel = profile, docs, intel
        self.primary = max(docs, key=lambda d: d["npages"] if d["kind"] == "pdf" else d["npages"] * 0.5)
        self.findings = []

    def by_id(self, did: str) -> Dict[str, Any]:
        """Return the context document with the given id.

        Args:
            did: Document id.

        Returns:
            The document.

        Raises:
            StopIteration: If no document has that id.
        """
        return next(d for d in self.docs if d["id"] == did)


def locate(doc: Dict[str, Any], page_n: Optional[int], needle: str) -> Optional[Dict[str, Any]]:
    """Find the best-matching line box for a quote on a page (cheap, line level, page-space points).

    Args:
        doc: Ingested document.
        page_n: 1-based page.
        needle: Quote to find.

    Returns:
        {page_w, page_h, box} or None when no line matches well enough.
    """
    if not needle or page_n is None or page_n < 1 or page_n > len(doc["pages"]):
        return None
    p = doc["pages"][page_n - 1]
    nt = set(norm_tokens(needle))
    if not nt:
        return None
    best, bs, bcov = None, 0.0, 0.0
    for l in p["lines"]:
        lt = set(norm_tokens(l["t"]))
        if not lt:
            continue
        both = len(nt & lt)
        if not both:
            continue
        # Share of the quote the line covers, with a small bonus for lines that hold little else. Dividing by the
        # shorter side instead would let a one-token fragment ("14+200") outrank the real row.
        cov = both / len(nt)
        s = cov + 0.25 * both / len(lt)
        if s > bs:
            best, bs, bcov = l, s, cov
    if best and bcov >= 0.34:
        return {"page_w": p["w"], "page_h": p["h"], "box": best["b"]}
    return None


def ev(
    doc: Optional[Dict[str, Any]],
    page: Optional[int],
    quote: str,
    role: str = "target",
    value: Any = None,
    label: Optional[str] = None,
    table: Optional[str] = None,
) -> Dict[str, Any]:
    """Build one evidence item for a finding.

    Args:
        doc: Document the evidence is on.
        page: 1-based page.
        quote: Text quoted from the page.
        role: 'target', 'reference', 'support' or 'other'.
        value: Extracted value.
        label: Printed page label.
        table: Table caption.

    Returns:
        Evidence with doc, docid, page, plabel, quote, value, table and loc (box in PDF points).
    """
    pg = doc["pages"][page - 1] if doc and page and page <= len(doc["pages"]) else {}
    return {
        "role": role,
        "doc": doc["name"] if doc else "",
        "docid": doc.get("id") if doc else None,
        "page": page,
        "plabel": label or pg.get("label"),
        "quote": (quote or "")[:380],
        "value": value,
        "table": table,
        "loc": locate(doc, page, quote) if doc and doc["kind"] == "pdf" else None,
    }


def add(
    ctx: Ctx,
    check: str,
    category: str,
    severity: str,
    title: str,
    desc: str,
    evidence: List[Dict[str, Any]],
    requirement: Optional[Dict[str, Any]] = None,
    action: str = "",
    conf: float = 0.8,
    tags: Optional[List[str]] = None,
    weak: Optional[str] = None,
) -> Dict[str, Any]:
    """Create a finding, apply severity calibration and officer overrides, and append it to the context.

    Args:
        ctx: Check context.
        check: Check id such as 'estimate.line_amount'.
        category: Category shown to officers.
        severity: Critical, Major, Minor or Advisory (may be capped).
        title: Short headline.
        desc: Explanation with the figures.
        evidence: Evidence items from :func:`ev`.
        requirement: Basis relied on (defaults to the built-in baseline).
        action: Suggested action.
        conf: Confidence 0..1.
        tags: Free tags.
        weak: When the extraction behind the finding is weak (a table block that may be mis-read, an existing
            versus proposed register that may be mixed up), the reason in one sentence. The severity is then
            capped at ``WEAK_CAP``, the confidence is lowered, the finding is tagged ``needs-officer-check`` and
            the reason is added to the description, so the finding is shown as a question and not as a claim.

    Returns:
        The finding that was appended.
    """
    if weak:
        if _RANK[severity] < _RANK[WEAK_CAP]:
            severity = WEAK_CAP
        conf = min(conf, 0.4)
        tags = list(tags or []) + ["needs-officer-check"]
        desc = f"{desc} Needs officer check: {weak}"
    f = {
        "id": f"F{next(_ctr):04d}",
        "check": check,
        "category": category,
        "severity": severity,
        "title": title,
        "description": desc,
        "evidence": evidence,
        "requirement": requirement
        or {
            "text": "IRC / MoRTH-based standards baseline (built-in)",
            "source": "baseline-profile",
            "status": "from baseline",
        },
        "action": action,
        "confidence": conf,
        "status": STATUS,
        "tags": tags or [],
    }
    if weak:
        f["weak_reason"] = weak
    c = _ceil(check)
    if c and _RANK[f["severity"]] < _RANK[c]:
        f["severity"] = c
        f["tags"] = (f.get("tags") or []) + ["calibrated"]
        f["description"] += (
            " (Severity capped: this check compares against a reference project or is heuristic; "
            "officer to confirm applicability.)"
        )
    ov = (ctx.profile.get("severity_overrides") or {}).get(check)
    if ov:
        f["severity"] = ov
    ctx.findings.append(f)
    return f


WEAK_CAP = "Minor"  # highest severity a finding with a weak extraction may carry


def numclose(a: float, b: float, rel: float = 0.02, abs_: float = 1e-06) -> bool:
    """Relative closeness of two numbers.

    Args:
        a: First value.
        b: Second value.
        rel: Allowed relative difference.
        abs_: Allowed absolute difference.

    Returns:
        True when they agree within tolerance.
    """
    return abs(a - b) <= max(abs_, rel * max(abs(a), abs(b)))
