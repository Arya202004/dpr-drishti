"""Grades: display fields, the officer re-grade rules and the grade used for gates (SEVERITY_FRAMEWORK 4 and 5).

@module   server.severity
@layer    domain
@stability stable

An observation carries two grades and both are always shown (GLO-24, GLO-25):

* the **system grade**, computed by the grading rules (or, for the NH-753B showcase, by the analyst review) and never
  overwritten;
* an optional **officer grade**, recorded with who, when, level, reason code, disputed dimension and reason text.

Rules implemented here (SEVERITY_FRAMEWORK 4.2):

* A reason code and a reason text are required for every change.
* At least 20 characters of reason when the change is two or more grades, or any down-grade of a Critical or Major.
* A down-grade of a Critical or Major is **provisional** until an officer at a later level countersigns it. Until
  then the gates (for example "every Critical has a decision") use the system grade, which is the conservative
  reading; the display grade is the officer grade marked "Provisional until countersigned".

The engine-side context-sensitive grading (materiality, reach, stage lens) is not re-implemented here; observations
from the rule engine keep their engine grade as the system grade with its ``severity_reason`` as the basis.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from . import roles

GRADES = ["Critical", "Major", "Minor", "Advisory"]
RANK = {g: i for i, g in enumerate(GRADES)}  # 0 = most serious
MIN_REASON = 5
MIN_REASON_STRICT = 20

#: One-sentence definitions shown in Help and on hover (GLO-20 .. GLO-23).
DEFINITIONS = {
    "Critical": "If this goes forward uncorrected, the safety basis, the cost or scope, or a statutory pre-condition is "
    "wrong, and correcting it needs re-survey, re-design, re-estimation or a decision by the competent authority.",
    "Major": "A real error or gap in something the next level relies on; the document must be corrected and re-issued, "
    "or the point formally waived, before the next stage, but no redesign is needed.",
    "Minor": "A real defect that would not change any decision at this stage; correct it in the next revision.",
    "Advisory": "Not a proven defect: a point for your judgement, because it depends on context or on a source that "
    "could not be verified.",
}


class GradeError(ValueError):
    """Invalid re-grade request (HTTP 400). ``code``: ``bad_grade``, ``reason_code_required``, ``reason_too_short``."""

    def __init__(self, message: str, code: str) -> None:
        super().__init__(message)
        self.code = code


def steps(a: str, b: str) -> int:
    """Signed number of grade steps from ``a`` to ``b`` (positive = less serious, i.e. a down-grade)."""
    return RANK[b] - RANK[a]


def validate_regrade(current: str, new: str, reason_code: str, reason_text: str, dimension: str = "") -> Dict[str, Any]:
    """Check a re-grade request and say whether it will be provisional.

    Args:
        current: The grade the officer is changing (system grade, or the latest officer grade).
        new: Requested grade.
        reason_code: One of ``RGR-01`` .. ``RGR-06`` (COPY_DECK C2.2).
        reason_text: Free text.
        dimension: Disputed dimension (OBD-34), optional.

    Returns:
        ``{provisional, steps, downgrade}``.

    Raises:
        GradeError: with the COPY_DECK error text (ERR-07, ERR-08).
    """
    if new not in RANK:
        raise GradeError("Choose Critical, Major, Minor or Advisory.", "bad_grade")
    if new == current:
        raise GradeError(f"The grade is already {new}. Choose a different grade.", "bad_grade")
    if reason_code not in roles.REGRADE_REASONS:
        raise GradeError("Select a reason code.", "reason_code_required")
    if dimension and dimension not in roles.REGRADE_DIMENSIONS:
        raise GradeError("Select what you disagree with.", "bad_request")
    n = steps(current, new)
    down_serious = n > 0 and current in ("Critical", "Major")
    need = MIN_REASON_STRICT if (abs(n) >= 2 or down_serious) else MIN_REASON
    if len((reason_text or "").strip()) < need:
        raise GradeError(
            f"Write at least {need} characters. A lowered Critical or Major grade needs a reason the next level can check."
            if need == MIN_REASON_STRICT
            else f"Write at least {need} characters of reason.",
            "reason_too_short",
        )
    return {"provisional": down_serious, "steps": n, "downgrade": n > 0}


def validate_dismiss(reason_code: str, reason_text: str) -> None:
    """Dismiss needs a reason code and text for every grade (ROLES_AND_TRAIL 4.2; COPY_DECK C2.1).

    Raises:
        GradeError: ``reason_code_required`` or ``reason_too_short``.
    """
    meta = roles.DISMISS_REASONS.get(reason_code)
    if not meta:
        raise GradeError("Select a reason code.", "reason_code_required")
    need = int(meta["min_text"])
    if len((reason_text or "").strip()) < need:
        raise GradeError(f"Write at least {need} characters of reason.", "reason_too_short")


def validate_accept(reason_code: str, reason_text: str) -> None:
    """Accepting a Critical observation needs a reason code and a one-line basis (ROLES_AND_TRAIL 4.2).

    Raises:
        GradeError: ``reason_code_required`` or ``reason_too_short``.
    """
    meta = roles.ACCEPT_REASONS.get(reason_code)
    if not meta:
        raise GradeError("Select the basis for accepting a Critical observation.", "reason_code_required")
    need = int(meta["min_text"])
    if len((reason_text or "").strip()) < need:
        raise GradeError(f"Write at least {need} characters of reason.", "reason_too_short")


def grade_view(obs: Dict[str, Any], officer_grade: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Display fields for one observation (SEVERITY_FRAMEWORK 5.1 / 5.2).

    Args:
        obs: v2 observation (``grade`` holds the system grade and its basis).
        officer_grade: Latest officer grade derived from the review record, or None. Shape:
            ``{grade, by, level, at, reason_code, reason_label, reason_text, dimension, provisional, countersigned}``.

    Returns:
        ``{system, officer, display, gate, provisional, provisional_basis, basis, consequence_class, magnitude, why, stage,
        materiality, would_be_higher, would_be_lower, rules}``. ``display`` is what lists show; ``gate`` is what the
        forward checklist uses (the system grade while a down-grade is provisional).
    """
    g = obs.get("grade") or {}
    system = g.get("system") or "Advisory"
    display = system
    gate = system
    provisional = False
    if officer_grade:
        display = officer_grade["grade"]
        provisional = bool(officer_grade.get("provisional")) and not officer_grade.get("countersigned")
        gate = system if provisional and RANK[officer_grade["grade"]] > RANK[system] else officer_grade["grade"]
    return {
        "system": system,
        "officer": officer_grade,
        "display": display,
        "gate": gate,
        "provisional": provisional,
        "basis": g.get("basis", ""),
        "consequence_class": g.get("consequence_class", ""),
        "magnitude": g.get("magnitude", ""),
        "why": g.get("why", ""),
        "stage": g.get("stage", "Appraisal"),
        "materiality": g.get("materiality", ""),
        "materiality_cr": g.get("materiality_cr"),
        "delta_tier": g.get("delta_tier"),
        "provisional_basis": bool(g.get("provisional_basis", True)),
        "would_be_higher": g.get("would_be_higher"),
        "would_be_lower": g.get("would_be_lower"),
        "rules": g.get("rules", "Grading rules: draft, not NHAI policy."),
    }


def counts(items: List[Dict[str, Any]], key: str = "display") -> Dict[str, int]:
    """Count observations by grade (always all four grades, zeros included)."""
    out = {g: 0 for g in GRADES}
    for o in items:
        out[o["grade"][key]] = out.get(o["grade"][key], 0) + 1
    return out
