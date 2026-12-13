"""Role lens of a review: what the signed-in role sees first, how it may act and which computed points concern it.

@module   server.lens
@layer    domain
@stability stable

The review screens are the same for every role; the lens adapts their emphasis without the interface naming roles
(BUILD_PLAN_V2 R-ROLE). It is computed from the review bundle (:func:`server.reviews.view`) and the caller's role, so it
always agrees with the counts and permissions in the same response.

Shape (``GET /api/v2/reviews/<rid>`` -> ``lens``)::

    {mode: "decide" | "propose" | "remark" | "read",   # which controls the observation detail shows
     scope: "environment" | None, scope_ids: [...],     # volume-scoped roles (Joint Advisor)
     filter: {status?: "to_decide", volume?: "..."},    # default filter of the Observations list
     first: "tasks" | "brief" | "facts",                # which block the Overview leads with
     level: 1..4 | None, next_level: "RO vetting" | None,
     referred_ids, dismissed_earlier_ids, countersign_ids: [...],
     insights: [{key, text, ids}]}                       # computed sentences that change a decision

An insight is only produced when its list is non-empty; every sentence is built from the counted ids, never typed.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from . import fmt, roles

#: Grades whose earlier dismissal a later level should look at again (OBL-07: "next levels check earlier dismissals").
_HIGH = ("Critical", "Major")


def _mode(actions: List[str]) -> str:
    """Strongest observation act allowed now: decide > propose > remark > read."""
    if "decide" in actions:
        return "decide"
    if "propose" in actions:
        return "propose"
    if "remark" in actions or "raise_observation" in actions:
        return "remark"
    return "read"


def _decision_at(o: Dict[str, Any], level: int) -> Optional[str]:
    """The decision word (accept / dismiss / refer) recorded on ``o`` at ``level``, if any."""
    d = (o.get("decisions") or {}).get(str(level))
    return (d or {}).get("what")


def for_actor(bundle: Dict[str, Any], role: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Compute the lens of ``role`` on one review bundle.

    Args:
        bundle: The review view (``header`` + ``observations`` + ``permissions``) as served to this caller.
        role: Public role entry of the caller (``roles.get(id)``); None for an anonymous reader.

    Returns:
        The lens dict described in the module docstring.
    """
    role = role or {}
    level = role.get("level")
    actions = list((bundle.get("permissions") or {}).get("actions") or [])
    mode = _mode(actions)
    obs = bundle.get("observations") or []
    scope = role.get("scope")
    scope_ids = [o["id"] for o in obs if scope and scope in (o.get("volumes") or [])]

    referred: List[str] = []
    dismissed: List[str] = []
    if level and level > 1:
        for o in obs:
            earlier = [_decision_at(o, lv) for lv in range(1, level)]
            if _decision_at(o, level - 1) == "refer" and not _decision_at(o, level):
                referred.append(o["id"])
            if "dismiss" in earlier and o["grade"]["system"] in _HIGH:
                dismissed.append(o["id"])
    countersign = []
    if "countersign" in actions and level:
        for o in obs:
            og = (o.get("grade") or {}).get("officer") or {}
            if og.get("provisional") and not og.get("countersigned") and (og.get("level") or 0) < level:
                countersign.append(o["id"])

    position = bundle.get("position") or {}
    with_you = bool(position.get("with_you"))
    if "recommend" in actions or "record_outcome" in actions or level == 4:
        first = "brief"
    elif mode != "read" and with_you:
        first = "tasks"
    else:
        first = "facts"

    flt: Dict[str, str] = {}
    if mode in ("decide", "propose") and with_you:
        flt["status"] = "to_decide"
    if scope:
        flt["volume"] = scope

    nxt = roles.LEVELS.get((level or 0) + 1, {}).get("name") if level else None
    insights: List[Dict[str, Any]] = []
    if referred:
        insights.append({"key": "referred", "ids": referred,
                         "text": f"{fmt.plural(len(referred), 'observation')} referred to your level by the previous level {'is' if len(referred) == 1 else 'are'} waiting for your decision."})
    if dismissed:
        insights.append({"key": "dismissed_earlier", "ids": dismissed,
                         "text": f"{fmt.plural(len(dismissed), 'Critical or Major observation')} {'was' if len(dismissed) == 1 else 'were'} dismissed at an earlier level; read the reasons before you forward."})
    if countersign:
        insights.append({"key": "countersign", "ids": countersign,
                         "text": f"{fmt.plural(len(countersign), 'lowered grade')} from an earlier level {'is' if len(countersign) == 1 else 'are'} provisional until you countersign."})
    if scope and scope_ids:
        undecided = [i for i in scope_ids if next((o for o in obs if o["id"] == i), {}).get("status", {}).get("code") == "to_decide"]
        insights.append({"key": "scope", "ids": scope_ids,
                         "text": f"{fmt.plural(len(scope_ids), 'observation')} in the {scope} volume; {len(undecided)} to decide."})
    return {
        "mode": mode,
        "scope": scope,
        "scope_ids": scope_ids,
        "filter": flt,
        "first": first,
        "level": level,
        "next_level": nxt,
        "referred_ids": referred,
        "dismissed_earlier_ids": dismissed,
        "countersign_ids": countersign,
        "insights": insights,
    }
