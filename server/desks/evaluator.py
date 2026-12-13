"""Evaluator mode: the guided route through the four levels and the "where is the file" flow (R-EVAL).

@module   server.desks.evaluator
@layer    domain
@stability stable

The route is the order in which an evaluator can follow one DPR through the review chain (COPY_DECK A2.7 levels, B10
primary actions). Labels are built from level names, role titles and screen names only - no explanatory text. The file's
current level is read from the evaluator's own copy of the sample.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from .. import config, reviews, roles

#: (role, screen, tab). ``screen`` is ``desk``, ``review`` or ``decision``; ``tab`` is the review tab to open.
ROUTE = (
    ("piu-pd", "desk", None),
    ("piu-pd", "review", "observations"),
    ("piu-pd", "decision", None),
    ("ro-ro", "review", "overview"),
    ("ro-ro", "decision", None),
    ("hq-dprcell", "review", "corridor"),
    ("hq-dprcell", "decision", None),
    ("hq-td", "decision", None),
    ("l4-member", "review", "overview"),
    ("l4-member", "decision", None),
    ("l4-secy", "decision", None),
)
_TABS = {"overview": "Overview", "observations": "Observations", "corridor": "Corridor"}


def _label(role_id: str, screen: str, tab: Optional[str]) -> str:
    r = roles.get(role_id)
    lv = roles.LEVELS[r["level"]]["label"]
    what = {"desk": "Reviews", "review": _TABS.get(tab or "", "Overview"), "decision": reviews.PRIMARY[role_id][1]}[screen]
    return f"{lv}: {r['title']} - {what}"


def current_level(sample_id: Optional[str]) -> Optional[int]:
    """Level the evaluator's copy is at (None when there is no copy; 4 once the file is closed)."""
    if not sample_id:
        return None
    run = json.loads((config.STORE / "runs" / f"{sample_id}.json").read_text(encoding="utf-8"))
    return 4 if reviews.closed(run) else reviews.wf_of(run)["level"]


def route(sample_id: Optional[str]) -> Dict[str, Any]:
    """The guided route: ordered steps, the file's current level and the step to resume at."""
    level = current_level(sample_id)
    steps: List[Dict[str, Any]] = []
    for n, (rid, screen, tab) in enumerate(ROUTE, 1):
        r = roles.get(rid)
        steps.append({"n": n, "level": r["level"], "level_label": roles.LEVELS[r["level"]]["label"], "role_id": rid, "role_title": r["title"],
                      "screen": screen, "tab": tab, "label": _label(rid, screen, tab)})
    cur = next((s["n"] for s in steps if level is not None and s["level"] == level), None)
    return {"title_id": "EVB-05", "steps": steps, "total": len(steps), "current_level": level, "current_step": cur, "sample_id": sample_id}


def flow(sample_id: Optional[str], act_as: str) -> Dict[str, Any]:
    """The evaluator block of the desk: acting role, sample id and the four levels with their state."""
    level = current_level(sample_id)
    return {
        "act_as": act_as, "sample_id": sample_id, "level": level,
        "flow": [{"level": n, "label": v["label"], "state": "done" if level and n < level else ("current" if n == level else "next")}
                 for n, v in roles.LEVELS.items()],
    }
