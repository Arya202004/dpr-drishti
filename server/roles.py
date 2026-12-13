"""Role catalogue, review levels, permission matrix and reason codes (v2).

@module   server.roles
@layer    domain
@stability stable

This module is the single source of truth for *who may do what* in a review. It follows the NHAI-grounded role
model in the redesign brief (ROLES_AND_TRAIL 2.3 and 2.4, COPY_DECK A2.7 and C2):

* Four review levels: ``Level 1 - PIU scrutiny``, ``Level 2 - RO vetting``, ``Level 3 - HQ technical scrutiny`` and
  ``Level 4 - Appraisal desk``. Drishti records a *review chain*; sanction of the project cost happens outside
  Drishti and is only recorded as an external outcome.
* Officer roles carry NHAI titles. External reviewers (Peer Review Consultant, Road Safety Consultant) are assigned
  at Level 3 and may remark and raise observations but never accept, dismiss or re-grade.
* The Chairman acts only on matters reserved to the Authority. The Administrator manages users and rule packs and
  has no decision power in a review. The Evaluator acts *as* any role on their own copy of the sample review.

Every mutating API route asks :func:`check` (or :func:`can`) before it changes anything, so the matrix below is
enforced on the server and not merely reflected in the interface.

Cells in the matrix marked "R" in ROLES_AND_TRAIL (allowed with a mandatory reason) are enforced by the validation
helpers in :mod:`server.severity` and :mod:`server.reviews`; this module answers only "is the role allowed at all".
"""

from __future__ import annotations

from typing import Any, Dict, FrozenSet, List, Optional

# --------------------------------------------------------------------------------------------------- levels

#: The four review levels (GLO-80 .. GLO-83). ``n`` is 1-based; the legacy approval engine uses ``n - 1``.
LEVELS: Dict[int, Dict[str, str]] = {
    1: {
        "id": "piu",
        "label": "Level 1 - PIU scrutiny",
        "short": "L1 PIU",
        "name": "PIU scrutiny",
        "office": "Project Implementation Unit (PIU)",
        "hi": "स्तर 1 - पीआईयू संवीक्षा",
    },
    2: {
        "id": "ro",
        "label": "Level 2 - RO vetting",
        "short": "L2 RO",
        "name": "RO vetting",
        "office": "Regional Office (RO)",
        "hi": "स्तर 2 - क्षेत्रीय कार्यालय जाँच",
    },
    3: {
        "id": "hq",
        "label": "Level 3 - HQ technical scrutiny",
        "short": "L3 HQ",
        "name": "HQ technical scrutiny",
        "office": "Technical Division and DPR Cell (HQ)",
        "hi": "स्तर 3 - मुख्यालय तकनीकी संवीक्षा",
    },
    4: {
        "id": "appraisal",
        "label": "Level 4 - Appraisal desk",
        "short": "L4 Appraisal",
        "name": "Appraisal desk",
        "office": "PATSC / IAC (HQ)",
        "hi": "स्तर 4 - मूल्यांकन डेस्क",
    },
}

# --------------------------------------------------------------------------------------------------- actions

#: Every action a role can be granted. Names are used verbatim in API errors and in ``/api/v2/roles``.
ACTIONS = (
    "view",  # read reviews in scope
    "export",  # print / download
    "remark",  # add a remark to an observation or the review (GLO-11)
    "propose",  # propose accept / dismiss / grade for the Project Director (PIU Technical Officer only)
    "decide",  # accept or dismiss an observation (dismiss needs reason code + text)
    "regrade",  # record an officer grade (reason code + text; down-grades of Critical/Major are provisional)
    "countersign",  # countersign a provisional down-grade made at an earlier level
    "refer",  # refer an observation to the next level (GLO-44)
    "raise_observation",  # raise a new observation with its source (OF-n)
    "put_up",  # send upward for a decision (GLO-90)
    "forward",  # hand the review to the next office (GLO-91)
    "return_to_level",  # send back one level with a reason code (GLO-92)
    "return_for_compliance",  # return to the consultant with accepted observations (GLO-93)
    "record_receipt",  # record receipt of a submission or of revised documents (Project Director)
    "record_certificate",  # record a certificate (GLO-97); allowed kinds are per role, see CERTIFICATES
    "recommend",  # record the committee recommendation (GLO-95)
    "record_outcome",  # record an external outcome (GLO-96)
    "reserved_decision",  # decide a matter reserved to the Authority (Chairman)
    "administer",  # users, roles, rule packs, system status
)

#: Actions that change a review and therefore need the review to be at the actor's level (and not closed).
LEVEL_BOUND = frozenset(
    {
        "propose",
        "decide",
        "regrade",
        "refer",
        "put_up",
        "forward",
        "return_to_level",
        "return_for_compliance",
        "record_certificate",
        "recommend",
        "record_outcome",
    }
)

_OFFICER_BASE = frozenset({"view", "export", "remark", "raise_observation"})
_DECIDER = _OFFICER_BASE | {"decide", "regrade", "refer"}

# --------------------------------------------------------------------------------------------------- roles

#: Role catalogue. ``rid`` links the entry to ``roles_catalog.json`` (R1..R17). ``scope`` limits decisions to a
#: volume ("environment") for roles whose circulars give them one volume only. ``focus`` is the role's domain on the
#: Corridor and Register (:data:`server.lens.FOCUS`): "structures" for the DPR Cell experts and the Peer Review
#: Consultant (R8, R9 duties), "safety" for the Road Safety Consultant (R10), "land" for the environment volume (R5),
#: "appraisal" for Level 4 (R11, R12); roles without one see everything.
ROLES: List[Dict[str, Any]] = [
    {
        "id": "piu-pd",
        "title": "Project Director",
        "designation": "Project Director, PIU",
        "office": "PIU",
        "level": 1,
        "kind": "officer",
        "rid": "R2",
        "actions": _DECIDER
        | {"forward", "return_for_compliance", "record_receipt", "record_certificate"},
    },
    {
        "id": "piu-to",
        "title": "PIU Technical Officer",
        "designation": "Dy. Manager / Manager / DGM, PIU",
        "office": "PIU",
        "level": 1,
        "kind": "officer",
        "rid": "R3",
        # PC 18.55/2020 p.1: PIU staff report with the PD's prior approval; they propose, the PD decides.
        "actions": _OFFICER_BASE | {"propose", "put_up"},
    },
    {
        "id": "ro-ro",
        "title": "Regional Officer",
        "designation": "Regional Officer (GM/CGM)",
        "office": "Regional Office",
        "level": 2,
        "kind": "officer",
        "rid": "R4",
        "actions": _DECIDER
        | {"countersign", "forward", "return_to_level", "return_for_compliance", "record_certificate"},
    },
    {
        "id": "ro-gm",
        "title": "GM/DGM (RO)",
        "designation": "GM/DGM, Regional Office",
        "office": "Regional Office",
        "level": 2,
        "kind": "officer",
        "rid": "R4",
        "actions": _DECIDER | {"countersign", "forward", "return_to_level", "return_for_compliance"},
    },
    {
        "id": "ro-ja",
        "title": "Joint Advisor (Environment and Plantation)",
        "designation": "Joint Advisor (Environment and Plantation), RO",
        "office": "Regional Office",
        "level": 2,
        "kind": "officer",
        "rid": "R5",
        "focus": "land",
        "scope": "environment",
        # PC 7.4.12/2023: scrutiny of forest, wildlife and environment proposals; advisory, no approval clause.
        "actions": _OFFICER_BASE | {"decide", "regrade", "put_up"},
    },
    {
        "id": "hq-pde",
        "title": "Principal DPR Expert",
        "designation": "Principal DPR Expert, DPR Cell",
        "office": "DPR Cell (HQ)",
        "level": 3,
        "kind": "officer",
        "rid": "R8",
        "focus": "structures",
        "actions": _DECIDER
        | {"countersign", "forward", "return_to_level", "return_for_compliance", "record_certificate"},
    },
    {
        "id": "hq-de",
        "title": "Domain Expert (DPR Cell)",
        "designation": "Domain Expert, DPR Cell",
        "office": "DPR Cell (HQ)",
        "level": 3,
        "kind": "officer",
        "rid": "R8",
        "focus": "structures",
        "actions": _OFFICER_BASE | {"decide", "regrade", "put_up"},
    },
    {
        "id": "hq-dprcell",
        "title": "CGM/GM (DPR Cell)",
        "designation": "CGM/GM, DPR Cell",
        "office": "DPR Cell (HQ)",
        "level": 3,
        "kind": "officer",
        "rid": "R7",
        "actions": _DECIDER
        | {"countersign", "forward", "return_to_level", "return_for_compliance", "record_certificate"},
    },
    {
        "id": "hq-td",
        "title": "CGM(T)/GM(T), Technical Division",
        "designation": "CGM(T)/GM(T), Technical Division",
        "office": "Technical Division (HQ)",
        "level": 3,
        "kind": "officer",
        "rid": "R6",
        "actions": _DECIDER
        | {"countersign", "put_up", "return_to_level", "return_for_compliance", "record_certificate"},
    },
    {
        "id": "ext-prc",
        "title": "Peer Review Consultant",
        "designation": "Peer Review Consultant (external, assigned)",
        "office": "External (assigned by Member (Projects))",
        "level": 3,
        "kind": "external",
        "rid": "R9",
        "focus": "structures",
        "actions": _OFFICER_BASE | {"record_certificate"},
    },
    {
        "id": "ext-rsc",
        "title": "Road Safety Consultant",
        "designation": "Road Safety Consultant (external, assigned)",
        "office": "External (appointed by the RO)",
        "level": 3,
        "kind": "external",
        "rid": "R10",
        "focus": "safety",
        "actions": _OFFICER_BASE | {"record_certificate"},
    },
    {
        "id": "l4-member",
        "title": "Member (Chair, PATSC/IAC)",
        "designation": "Member (Projects), Chair of PATSC/IAC",
        "office": "NHAI HQ",
        "level": 4,
        "kind": "officer",
        "rid": "R11",
        "focus": "appraisal",
        "actions": _DECIDER | {"countersign", "return_to_level", "return_for_compliance", "recommend"},
    },
    {
        "id": "l4-secy",
        "title": "Member Secretary",
        "designation": "Member Secretary (CGM(T)/GM(T)), PATSC",
        "office": "NHAI HQ",
        "level": 4,
        "kind": "officer",
        "rid": "R12",
        "focus": "appraisal",
        "actions": frozenset({"view", "export", "remark", "record_outcome"}),
    },
    {
        "id": "l4-fin",
        "title": "CGM (Finance)",
        "designation": "CGM (Finance), PATSC member",
        "office": "NHAI HQ",
        "level": 4,
        "kind": "officer",
        "rid": "R12",
        "focus": "appraisal",
        "actions": frozenset({"view", "export", "remark"}),
    },
    {
        "id": "l4-advisor",
        "title": "Advisor (Tech)",
        "designation": "Advisor (Tech), PATSC member",
        "office": "NHAI HQ",
        "level": 4,
        "kind": "officer",
        "rid": "R12",
        "focus": "appraisal",
        "actions": frozenset({"view", "export", "remark"}),
    },
    {
        "id": "chairman",
        "title": "Chairman, NHAI",
        "designation": "Chairman, NHAI",
        "office": "NHAI HQ",
        "level": None,
        "kind": "reserved",
        "rid": "R14",
        "actions": frozenset({"view", "export", "remark", "reserved_decision"}),
    },
    {
        "id": "admin",
        "title": "Administrator",
        "designation": "Administrator",
        "office": "DPR Drishti",
        "level": None,
        "kind": "admin",
        "rid": None,
        "actions": frozenset({"administer"}),
    },
    {
        "id": "evaluator",
        "title": "Evaluator",
        "designation": "Evaluator",
        "office": "Evaluator mode",
        "level": None,
        "kind": "evaluator",
        "rid": None,
        # An evaluator always acts *as* another role; these are the rights before a role is chosen.
        "actions": frozenset({"view", "export"}),
    },
]

_BY_ID: Dict[str, Dict[str, Any]] = {r["id"]: r for r in ROLES}

#: Roles a signed-in evaluator may act as (EVB-02): every review-chain role plus the Chairman.
ACTABLE = [r["id"] for r in ROLES if r["kind"] in ("officer", "external", "reserved")]

#: Default "act as" role for an evaluator who has not chosen one.
EVALUATOR_DEFAULT_ROLE = "piu-pd"

#: Where a "put up" goes: role -> (recipient role, level after the move). GLO-90.
PUT_UP_TO = {
    "piu-to": ("piu-pd", 1),
    "ro-ja": ("ro-ro", 2),
    "hq-de": ("hq-pde", 3),
    "hq-td": ("l4-member", 4),  # CGM(T)/GM(T) puts the review up to PATSC: the review moves to Level 4
}
#: Where a "forward" goes: role -> (recipient role, level after the move). GLO-91.
FORWARD_TO = {
    "piu-pd": ("ro-ro", 2),
    "ro-ro": ("hq-dprcell", 3),
    "ro-gm": ("hq-dprcell", 3),
    "hq-pde": ("hq-td", 3),  # DPR Cell forwards to the Technical Division inside Level 3
    "hq-dprcell": ("hq-td", 3),
}
#: Who receives a review returned to a level (the officer who forwarded it from that level).
LEVEL_HOLDER = {1: "piu-pd", 2: "ro-ro", 3: "hq-td", 4: "l4-member"}

# --------------------------------------------------------------------------------------------------- certificates

#: Certificates (GLO-13 / GLO-97) with the roles allowed to record them and their basis.
CERTIFICATES: Dict[str, Dict[str, Any]] = {
    "test_check_5pct": {
        "label": "5% test-check certificate",
        "roles": {"piu-pd"},
        "basis": "RFP 2017, page 199",
    },
    "inspection_report": {
        "label": "Inspection report",
        "roles": {"piu-pd"},
        "basis": "PC 18.55/2020, page 2",
    },
    "rsa_incorporated": {
        "label": "RSA recommendations incorporated",
        "roles": {"piu-pd"},
        "basis": "PC 12.26/2022, page 3",
    },
    "rsa_arranged": {
        "label": "Road safety audit arranged",
        "roles": {"ro-ro"},
        "basis": "PC 12.26/2022, page 6",
    },
    "pde_certification": {
        "label": "Principal DPR Expert certification",
        "roles": {"hq-pde", "hq-dprcell"},
        "basis": "PC 11.63/2024, page 2",
    },
    "technical_appraisal_note": {
        "label": "Technical appraisal note",
        "roles": {"hq-td"},
        "basis": "PC 18.21/2017, page 1",
    },
    "site_inspection_committee": {
        "label": "Site inspection committee report",
        "roles": {"hq-td"},
        "basis": "PC 10.2.31/2022",
    },
    "peer_conflict_certificate": {
        "label": "Peer review conflict certificate",
        "roles": {"ext-prc"},
        "basis": "PC 10.2.24/2020, page 2",
    },
    "peer_review_report": {
        "label": "Peer review report",
        "roles": {"ext-prc"},
        "basis": "PC 10.2.24/2020, page 2",
    },
    "rsa_report": {
        "label": "Road safety audit report",
        "roles": {"ext-rsc"},
        "basis": "PC 12.26/2022, page 2",
    },
}

# --------------------------------------------------------------------------------------------------- reason codes

#: Dismiss reasons (COPY_DECK C2.1). ``min_text`` is the minimum reason length for that code.
DISMISS_REASONS = {
    "DIS-01": {"label": "The check misread the document", "min_text": 5},
    "DIS-02": {"label": "Not applicable to this project or stage", "min_text": 5},
    "DIS-03": {"label": "Addressed elsewhere in the submission", "min_text": 5},
    "DIS-04": {"label": "Same as another observation", "min_text": 5},
    "DIS-05": {"label": "Basis does not apply (standard or edition)", "min_text": 5},
    "DIS-06": {"label": "Other", "min_text": 20},
}
#: Accept reasons: a Critical observation is accepted with a code and a one-line basis (ROLES_AND_TRAIL 4.2, Gate 2A M4).
ACCEPT_REASONS = {
    "ACC-01": {"label": "Confirmed against the cited page", "min_text": 5},
    "ACC-02": {"label": "Confirmed by site or field verification", "min_text": 5},
    "ACC-03": {"label": "Confirmed with the consultant", "min_text": 5},
    "ACC-04": {"label": "Other", "min_text": 20},
}
#: Change-grade reasons (COPY_DECK C2.2 / SEVERITY_FRAMEWORK 4.2).
REGRADE_REASONS = {
    "RGR-01": {"label": "Context the checks could not see"},
    "RGR-02": {"label": "The size is different from what the document shows"},
    "RGR-03": {"label": "Already resolved in another document"},
    "RGR-04": {"label": "Waived or condition accepted by the competent authority"},
    "RGR-05": {"label": "Impact is larger than the checks saw"},
    "RGR-06": {"label": "Other"},
}
#: Dimensions an officer may dispute when re-grading (OBD-34).
REGRADE_DIMENSIONS = {
    "consequence": "Consequence",
    "size": "Size",
    "reach": "Reach",
    "fix": "Fix needed",
    "stage": "Stage",
    "basis": "Basis",
    "whole": "The whole judgement",
}
#: Return reasons (COPY_DECK C2.3, roles_catalog ``reason_codes``) with their basis.
RETURN_REASONS = {
    "RC-RSA-NC": {"label": "Road safety audit recommendations not incorporated", "basis": "PC 12.26/2022, page 3"},
    "RC-CHK-INC": {"label": "Stage checklist incomplete", "basis": "RFP 2017, page 125"},
    "RC-ALN": {"label": "Alignment not as per the approved option", "basis": "PC 11.63/2024, page 2"},
    "RC-COST": {"label": "Cost estimate or rate analysis", "basis": "PC 11.63/2024, page 2"},
    "RC-PRECON": {"label": "Pre-construction cost not revised", "basis": "PC 7.1.73/2021"},
    "RC-LAND-UTIL-TREE": {"label": "Land, utilities or trees", "basis": "PC 11.63/2024, page 3"},
    "RC-TESTFREQ": {"label": "Testing frequency", "basis": "PC 11.63/2024, page 2"},
    "RC-SCH-BC": {"label": "Schedule B or C deviates from IRC", "basis": "PC 11.63/2024, page 2"},
    "RC-DATA": {
        "label": "Traffic, hydraulic, topographic, geotechnical or geometric data",
        "basis": "PC 11.63/2024, page 4",
    },
    "RC-GAD": {"label": "GAD or ROB/RUB drawing not approved", "basis": "PC 11.63/2024, page 4"},
    "RC-FACILITY-INSPECTION": {"label": "Project facilities not inspected", "basis": "PC 10.2.31/2022"},
    "RC-PEER": {"label": "Peer review observation not complied", "basis": "RFP 2017, page 93"},
    "RC-OUT-OF-DELEGATION": {
        "label": "Above the authority's delegation",
        "basis": "PC 18.21/2017; PC 7.1.87/2025",
    },
    "RC-OTHER": {"label": "Other", "basis": ""},
}
#: Conditions that may accompany a recommendation (COPY_DECK C2.4; interpreted by Drishti).
CONDITIONS = {
    "CON-01": "Obtain {clearance} before the Appointed Date",
    "CON-02": "Reconcile {quantity} across the DPR, schedules and estimate before bid",
    "CON-03": "Revise the cost estimate to the current Schedule of Rates",
    "CON-04": "Incorporate road safety audit recommendations in the final DPR",
    "CON-05": "Align Schedule D with the applicable edition of MoRTH Specifications",
    "CON-06": "Other condition",
}
#: Reasons for "Not recommended" (COPY_DECK C2.5).
NOT_RECOMMENDED_REASONS = {
    "NRC-01": "Design basis not established",
    "NRC-02": "Cost not reconciled with quantities",
    "NRC-03": "Statutory pre-condition not demonstrated",
    "NRC-04": "Economic justification not demonstrated",
    "NRC-05": "Other",
}
#: Recommendation values (GLO-95).
RECOMMENDATIONS = {
    "recommended": "Recommended",
    "recommended_with_conditions": "Recommended with conditions",
    "returned_for_revision": "Returned for revision",
    "not_recommended": "Not recommended",
}

#: Review windows in days by stage and draft/final (roles_catalog ``review_windows_days``; RFP 2017 page 125).
REVIEW_WINDOWS = {
    ("Inception", "draft"): 7,
    ("Feasibility", "draft"): 15,
    ("Feasibility", "final"): 7,
    ("LA and Clearances I", "draft"): 15,
    ("LA and Clearances I", "final"): 7,
    ("DPR", "draft"): 30,
    ("DPR", "final"): 7,
    ("Technical Schedules", "draft"): 30,
    ("Technical Schedules", "final"): 7,
}
WINDOW_BASIS = "RFP 2017, page 125"
COMPLIANCE_WINDOW_DAYS = 7

#: Cost bands for technical appraisal (PC 18.21/2017 page 1; interpreted as still in force).
APPRAISAL_BANDS = [
    {"max_cr": 100.0, "authority": "GM(T)", "text": "Up to Rs 100 crore of civil cost"},
    {"max_cr": 1000.0, "authority": "CGM(T)", "text": "Above Rs 100 crore up to Rs 1,000 crore of civil cost"},
    {"max_cr": None, "authority": "Member concerned", "text": "Above Rs 1,000 crore of civil cost"},
]


# --------------------------------------------------------------------------------------------------- helpers


class PermissionDenied(Exception):
    """Raised when a role may not perform an action (HTTP 403 ``forbidden``).

    Attributes:
        code: Machine-readable code (``forbidden``, ``wrong_level``, ``out_of_scope``, ``review_closed``).
        message: Sentence for the officer: what happened and what to do (COPY_DECK PAT-05 / C4).
    """

    def __init__(self, message: str, code: str = "forbidden") -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def get(role_id: Optional[str]) -> Optional[Dict[str, Any]]:
    """Return the catalogue entry for ``role_id`` (``None`` for an unknown id)."""
    return _BY_ID.get(role_id or "")


def level_of(role_id: Optional[str]) -> Optional[int]:
    """Return the 1-based level of a role, or ``None`` for roles outside the chain (Chairman, admin, evaluator)."""
    r = get(role_id)
    return r["level"] if r else None


def can(role_id: Optional[str], action: str) -> bool:
    """True when the role holds ``action`` in the permission matrix (ignores level and scope)."""
    r = get(role_id)
    return bool(r) and action in r["actions"]


def certificate_allowed(role_id: str, kind: str) -> bool:
    """True when ``role_id`` may record certificate ``kind``."""
    c = CERTIFICATES.get(kind)
    return bool(c) and role_id in c["roles"]


def in_scope(role_id: str, observation: Dict[str, Any]) -> bool:
    """Volume scope: the Joint Advisor decides only on environment, forest, wildlife and tree observations.

    Args:
        role_id: Acting role.
        observation: v2 observation record (``volume`` field set by the importer / adapter).

    Returns:
        True when the role has no scope or the observation lies in it.
    """
    r = get(role_id)
    scope = (r or {}).get("scope")
    if not scope:
        return True
    return scope in (observation.get("volumes") or [])


def check(
    role_id: Optional[str],
    action: str,
    *,
    review_level: Optional[int] = None,
    closed: bool = False,
    level_waived: bool = False,
    observation: Optional[Dict[str, Any]] = None,
) -> None:
    """Raise :class:`PermissionDenied` unless ``role_id`` may perform ``action`` now.

    Args:
        role_id: Acting role id (for an evaluator: the role chosen in "Act as").
        action: One of :data:`ACTIONS`.
        review_level: The review's current level (1-4); ``None`` skips the level test.
        closed: True when no further move is expected on the review.
        level_waived: True for an evaluator acting on their own sample copy (the sample is in every role's inbox).
        observation: The observation being acted on, for volume scope checks.

    Raises:
        PermissionDenied: with a sentence that names the reason (COPY_DECK PAT-05).
    """
    r = get(role_id)
    if not r:
        raise PermissionDenied("Sign in with a role to do this.", "auth_required")
    if action not in r["actions"]:
        raise PermissionDenied(f"{r['title']} cannot {_VERB.get(action, action)} in DPR Drishti.", "forbidden")
    if action in LEVEL_BOUND or action in ("countersign", "reserved_decision", "record_receipt"):
        if closed:
            raise PermissionDenied("This review is closed. You can read and print it.", "review_closed")
    if action in LEVEL_BOUND and review_level is not None and not level_waived:
        if r["level"] != review_level:
            lv = LEVELS.get(review_level, {}).get("label", f"Level {review_level}")
            raise PermissionDenied(
                f"Read only: this review is at {lv}. You can read and print it.", "wrong_level"
            )
    if observation is not None and action in ("decide", "regrade", "propose") and not in_scope(role_id or "", observation):
        raise PermissionDenied(
            f"{r['title']} decides only observations in the {r.get('scope')} volume.", "out_of_scope"
        )


_VERB = {
    "view": "open this review",
    "export": "print or export this review",
    "remark": "add a remark",
    "propose": "propose a decision",
    "decide": "accept or dismiss observations",
    "regrade": "change the grade of an observation",
    "countersign": "countersign a grade",
    "refer": "refer an observation to the next level",
    "raise_observation": "raise an observation",
    "put_up": "put up this review",
    "forward": "forward this review",
    "return_to_level": "return this review to a previous level",
    "return_for_compliance": "return this review to the consultant",
    "record_receipt": "record receipt of a submission",
    "record_certificate": "record a certificate",
    "recommend": "record the committee recommendation",
    "record_outcome": "record an external outcome",
    "reserved_decision": "decide a reserved matter",
    "administer": "use Administration",
}


#: Hindi titles for the entry screen and Help (the only screens with a Hindi version); keyed by role id.
TITLE_HI: Dict[str, str] = {
    "piu-pd": "परियोजना निदेशक",
    "piu-to": "पीआईयू तकनीकी अधिकारी",
    "ro-ro": "क्षेत्रीय अधिकारी",
    "ro-gm": "महाप्रबंधक/उप महाप्रबंधक (क्षे.का.)",
    "ro-ja": "संयुक्त सलाहकार (पर्यावरण एवं वृक्षारोपण)",
    "hq-pde": "प्रधान डीपीआर विशेषज्ञ",
    "hq-de": "डोमेन विशेषज्ञ (डीपीआर प्रकोष्ठ)",
    "hq-dprcell": "मुख्य महाप्रबंधक/महाप्रबंधक (डीपीआर प्रकोष्ठ)",
    "hq-td": "मुख्य महाप्रबंधक (तकनीकी)/महाप्रबंधक (तकनीकी), तकनीकी प्रभाग",
    "ext-prc": "समकक्ष समीक्षा सलाहकार",
    "ext-rsc": "सड़क सुरक्षा सलाहकार",
    "l4-member": "सदस्य (अध्यक्ष, पीएटीएससी/आईएसी)",
    "l4-secy": "सदस्य सचिव",
    "l4-fin": "मुख्य महाप्रबंधक (वित्त)",
    "l4-advisor": "सलाहकार (तकनीकी)",
    "chairman": "अध्यक्ष, एनएचएआई",
    "admin": "प्रशासक",
    "evaluator": "मूल्यांकनकर्ता",
}


def public_role(r: Dict[str, Any]) -> Dict[str, Any]:
    """JSON-safe view of a catalogue entry (actions as a sorted list, level label attached)."""
    lv = LEVELS.get(r["level"]) if r.get("level") else None
    return {
        "id": r["id"],
        "title": r["title"],
        "title_hi": TITLE_HI.get(r["id"], r["title"]),
        "designation": r["designation"],
        "office": r["office"],
        "level": r["level"],
        "level_label": lv["label"] if lv else ("Matters reserved to the Authority" if r["kind"] == "reserved" else ""),
        "level_short": lv["short"] if lv else "",
        "kind": r["kind"],
        "rid": r["rid"],
        "scope": r.get("scope"),
        "focus": r.get("focus", "all"),
        "actions": sorted(r["actions"]),
        "put_up_to": PUT_UP_TO.get(r["id"], (None,))[0],
        "forward_to": FORWARD_TO.get(r["id"], (None,))[0],
    }


def matrix() -> List[Dict[str, Any]]:
    """Read-only permission table (ADM-06): one row per action, one boolean per role."""
    return [{"action": a, "roles": {r["id"]: a in r["actions"] for r in ROLES}} for a in ACTIONS]


def catalogue() -> Dict[str, Any]:
    """Everything the interface needs to label roles, levels, reasons and certificates (``GET /api/v2/roles``)."""
    return {
        "levels": [{"n": n, **v} for n, v in LEVELS.items()],
        "roles": [public_role(r) for r in ROLES],
        "actable": ACTABLE,
        "matrix": matrix(),
        "reasons": {
            "dismiss": [{"code": k, **v} for k, v in DISMISS_REASONS.items()],
            "accept": [{"code": k, **v} for k, v in ACCEPT_REASONS.items()],
            "regrade": [{"code": k, **v} for k, v in REGRADE_REASONS.items()],
            "regrade_dimensions": [{"code": k, "label": v} for k, v in REGRADE_DIMENSIONS.items()],
            "return": [{"code": k, **v} for k, v in RETURN_REASONS.items()],
            "conditions": [{"code": k, "label": v} for k, v in CONDITIONS.items()],
            "not_recommended": [{"code": k, "label": v} for k, v in NOT_RECOMMENDED_REASONS.items()],
        },
        "recommendations": [{"code": k, "label": v} for k, v in RECOMMENDATIONS.items()],
        "certificates": [
            {"kind": k, "label": v["label"], "roles": sorted(v["roles"]), "basis": v["basis"]}
            for k, v in CERTIFICATES.items()
        ],
        "appraisal_bands": APPRAISAL_BANDS,
    }


def appraisal_authority(civil_cost_cr: Optional[float]) -> Optional[Dict[str, Any]]:
    """Technical-appraisal authority for a civil cost (INB-TD-03). Interpreted by Drishti (PC 18.21/2017)."""
    if civil_cost_cr is None:
        return None
    for b in APPRAISAL_BANDS:
        if b["max_cr"] is None or civil_cost_cr <= b["max_cr"]:
            return {**b, "basis": "PC 18.21/2017, page 1", "status": "INFERRED"}
    return None
