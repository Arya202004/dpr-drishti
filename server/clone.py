"""Make an owned, editable copy of an analysis (used for read-only showcase runs and the approvals sample).

@module   server.clone
@layer    api
@stability stable

Showcase analyses are read only for everybody, so a visitor who wants to decide, forward or approve first makes
**their own copy**. The copy is a deep copy of the run - findings with evidence and any AI wording, supporting
documents (which still point at the shared, content-addressed uploads), cross-validation results - with a fresh id,
the caller as owner, no pin / showcase flags, a cleared approval record and cleared officer decisions, and a title
starting "Copy of". Nothing is re-analysed and no AI call is made.
"""

from __future__ import annotations

import copy
import json
import time
import uuid
from typing import Any, Dict, Optional

from . import approval

#: Run-level fields that mark a run as a protected showcase snapshot; a copy must not inherit them.
_SHOWCASE_KEYS = ("pinned", "showcase", "showcase_version", "showcase_note", "showcase_title")
#: Per-observation fields written by officer decisions; a copy starts undecided.
_DECISION_KEYS = (
    "decision", "decided_by", "decided_name", "decided_at", "note", "second_look",
    "escalated", "escalated_by", "escalation_note",
)
MAX_COPIES_PER_OWNER = 8


def _independent(src: Dict[str, Any]) -> Dict[str, Any]:
    """An independent copy of ``src``: a parse of the cached text for the shipped showcase, else a JSON round trip.

    ``copy.deepcopy`` of a 2.6 MB review took 80-400 ms of interpreter time per new visitor; a parse takes about 6 ms.
    """
    from . import showcase

    if src is showcase.source():
        fresh = showcase.fresh_source()
        if fresh is not None:
            return fresh
    return json.loads(json.dumps(src, ensure_ascii=False, default=float))


def display_title(run: Dict[str, Any]) -> str:
    """Name of a run as a person would call it (showcase title, else its DPR document names)."""
    t = run.get("copy_title") or run.get("showcase_title")
    if t:
        return str(t)
    names = [d["name"] for d in run.get("docs", []) if d.get("category", "dpr") == "dpr"]
    return ", ".join(names)[:140] or str(run.get("id", ""))


def make_copy(src: Dict[str, Any], oid: Optional[str], key: Optional[str]) -> Dict[str, Any]:
    """Return an editable copy of ``src`` owned by ``oid`` / ``key``.

    Args:
        src: The run to copy (not modified).
        oid: Owner's role id.
        key: Owner's ownership key (visitor id, else the role id).

    Returns:
        A new run dict with a fresh id; it is not saved.
    """
    run = copy.deepcopy(src)
    for k in _SHOWCASE_KEYS + ("seeded", "seeded_for", "approval"):
        run.pop(k, None)
    for f in run.get("findings", []):
        for k in _DECISION_KEYS:
            f.pop(k, None)
        f["status"] = "For officer review"
    run["id"] = uuid.uuid4().hex[:10]
    run["created"] = time.strftime("%Y-%m-%d %H:%M")
    run["owner"], run["owner_key"] = oid, key or oid
    run["cloned_from"] = src.get("id")
    run["content_version"] = src.get("showcase_version")
    title = display_title(src)
    run["copy_title"] = title if title.startswith("Copy of ") else "Copy of " + title
    llm = run.get("llm")
    if isinstance(llm, dict):
        llm["ai_calls"] = 0  # the copy may word further observations within the visitor's own daily allowance
    approval.init(run)
    return run


def make_sample_copy(src: Dict[str, Any], oid: Optional[str], key: Optional[str]) -> Dict[str, Any]:
    """Return an evaluator's own copy of the v2 showcase review, as at receipt (no decisions, a fresh record).

    The copy is owned by ``key`` (the evaluator's visitor id), flagged ``sample_copy`` (so the evaluator may act at
    any level, EVB-01) and starts with a new receipt event dated now, so the review window reads "Day 1".
    """
    from . import reviews

    run = _independent(src)
    for k in _SHOWCASE_KEYS + ("seeded", "seeded_for", "approval", "drafts", "officer_observations"):
        run.pop(k, None)
    run["id"] = uuid.uuid4().hex[:10]
    run["owner"], run["owner_key"] = oid, key or oid
    run["cloned_from"] = src.get("id")
    run["content_version"] = src.get("showcase_version")
    run["sample_copy"] = True
    run["trail"] = []
    run["workflow"] = None
    reviews.init_workflow(run)
    return run


def make_demo_copy(src: Dict[str, Any], key: Optional[str], level: int, evaluator: bool = False) -> Dict[str, Any]:
    """An owned copy of the sample for a visitor who signed in as a role, placed at that role's ``level``.

    Like :func:`make_sample_copy` (as at receipt, no decisions) with labelled demonstration movements up to ``level``
    (:func:`server.reviews.stage_demonstration`). It carries ``demo_level`` so the visitor's evaluator copy and the
    copies of the other levels stay separate; the visitor acts at the level normally (no level waiver).
    """
    from . import reviews

    run = make_sample_copy(src, "demo", key)
    run["demo_level"] = level
    if evaluator:
        run["demo_eval"] = True  # an evaluator's view of that level, not a signed-in role's copy
    reviews.stage_demonstration(run, level)
    return run
