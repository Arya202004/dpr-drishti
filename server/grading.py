"""Grading hooks for uploaded reviews: project materiality and the provisional grade basis (SEVERITY_FRAMEWORK 2.3).

@module   server.grading
@layer    domain
@stability stable

Materiality is 1 percent of the project's civil construction cost (the project cost when no civil cost is found). The
cut points of the delta tiers (0.05, 0.25 and 1 of materiality) and the 1 percent are Drishti's draft rules, not NHAI
figures, so every grade built here carries ``provisional_basis: true`` and the footer of a printed review says so.
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, Optional

from . import fmt
from .intel.params import to_crore

PCT = 1
#: Share of materiality at which a tier starts (SEVERITY_FRAMEWORK 2.3).
TIERS = (("Gross", 1.0), ("Material", 0.25), ("Small", 0.05), ("Trivial", 0.0))
BASIS_NOTE = "Grading rules: draft, not NHAI policy."


def cost_of(facts: Iterable[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """The project cost found among extracted facts: ``{cr, key, page, doc_id}`` (civil cost first), or None.

    Args:
        facts: Facts of the form ``{key, value, unit, page, ...}`` (:func:`server.intel.analyze.analyze_cached`).
    """
    found: Dict[str, Dict[str, Any]] = {}
    for f in facts:
        if f.get("key") in ("civil_cost", "project_cost") and f.get("value") is not None and f["key"] not in found:
            cr = to_crore(float(f["value"]), "crore" if "crore" in str(f.get("unit", "")).lower() else f.get("unit"))
            if cr:
                found[f["key"]] = {"cr": round(cr, 4), "key": f["key"], "page": f.get("page"), "doc_id": f.get("doc_id")}
    return found.get("civil_cost") or found.get("project_cost")


def materiality_cr(cost_cr: Optional[float]) -> Optional[float]:
    """1 percent of ``cost_cr`` in Rs crore (rounded to 2 places), or None when the cost is unknown."""
    return round(cost_cr * PCT / 100, 2) if cost_cr else None


def tier(delta_cr: float, materiality: float) -> str:
    """Size tier of an amount in doubt: Trivial, Small, Material or Gross."""
    share = abs(delta_cr) / materiality if materiality else 0.0
    return next(name for name, lo in TIERS if share >= lo)


def project_record(nh: str, section: str, cost: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """The ``project`` block of an uploaded review: NH, section, cost and materiality when found."""
    out: Dict[str, Any] = {"nh": nh, "section": section}
    if cost:
        out.update({"civil_cost_cr": cost["cr"] if cost["key"] == "civil_cost" else None, "cost_basis": cost["key"],
                    "materiality_cr": materiality_cr(cost["cr"])})
    return out


def grade_extras(project: Dict[str, Any], finding: Dict[str, Any]) -> Dict[str, Any]:
    """Extra keys for an observation's ``grade``: provisional basis, and materiality when the cost is known."""
    out: Dict[str, Any] = {"provisional_basis": True, "rules": BASIS_NOTE}
    mat = project.get("materiality_cr")
    if mat:
        of = "civil cost" if project.get("cost_basis", "civil_cost") == "civil_cost" else "project cost"
        text = f"Materiality is {fmt.crore(mat)} ({PCT}% of the {of})"
        out["materiality_cr"] = mat
        if finding.get("delta_cr") is not None:
            text += f"; the amount in doubt, {fmt.crore(finding['delta_cr'])}, is {tier(finding['delta_cr'], mat)}"
            out["delta_tier"] = tier(finding["delta_cr"], mat)
        out["materiality"] = text + "."
    return out
