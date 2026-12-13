"""Role lens: what the signed-in role sees first, how it may act and which computed points concern it (R-ROLE).

@module   server.lens
@layer    domain
@stability stable

One lens per request, for every screen. The screens are the same for every role; the lens adapts their emphasis
without the interface (or this module) naming roles: everything is driven by the role catalogue entry
(:mod:`server.roles` - ``level``, ``scope``, ``focus``) and the caller's permissions on the review.

:func:`review` builds the core, served in the review bundle (``GET /api/v2/reviews/<rid>`` -> ``lens``)::

    {id: "structures" | "safety" | "land" | "appraisal" | "all",   # the role's focus (catalogue)
     role: <role id>,                                              # who the lens was built for (cache key, B3)
     mode: "decide" | "propose" | "remark" | "read",               # which controls the observation detail shows
     scope: "environment" | None,                                  # volume-scoped roles (Joint Advisor)
     filter: {status?: "to_decide", volume?: "..."},               # default filter of the Observations list
     first: "tasks" | "brief" | "facts",                           # which block the Overview leads with
     blocks: ["states"?, "counts", "corridor"],                    # the blocks under it, in this role's order
     tab: "observations" | "overview",                             # the tab a review opens on
     level: 1..4 | None, next_level: "RO vetting" | None,
     countersign_ids: [...],                                       # provisional down-grades this role may countersign
     insights: [{key, text, ids}]}                                 # computed sentences that change a decision

:func:`corridor` projects the same core onto the Corridor and Register (``GET .../corridor`` -> ``lens``)::

    {id, role, label_id, note_id,                                  # COPY_DECK ids (ui features/corridor/strings.js)
     tracks: {cross, structures, observations, sheets, signs, land},
     diff_only: bool,                                              # Register / map open on "differs" rows
     structures: [id, ...] | None, observations: [id, ...] | None} # None = all

Both projections read one id set per rule (:func:`_ids`) and one grade accessor (:func:`effective_grade`), so the
Overview, the Observations list and the Corridor always agree on which observations a role is pointed at. An insight
is only produced when its list is non-empty; every sentence is built from the counted ids, never typed.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from . import fmt, roles

#: Grades whose earlier dismissal a later level should look at again (OBL-07), and that the appraisal focus keeps.
HIGH = ("Critical", "Major")

#: Observation states still open at the Appraisal desk (not dismissed).
_OPEN = ("to_decide", "accepted", "referred", "issued")

_TRACKS = {"cross": True, "structures": True, "observations": True, "sheets": True, "signs": False, "land": False}

#: Corridor and Register emphasis per focus. ``keep`` names the id set (:func:`_ids`) the screens pre-filter to.
FOCUS: Dict[str, Dict[str, Any]] = {
    "all": {},
    "structures": {"label_id": "LNS-01", "note_id": "LNS-01n", "diff_only": True},
    "safety": {"label_id": "LNS-02", "note_id": "LNS-02n", "tracks": {"signs": True}},
    "land": {"label_id": "LNS-03", "note_id": "LNS-03n", "tracks": {"land": True, "sheets": False}, "keep": "in_scope"},
    "appraisal": {"label_id": "LNS-04", "note_id": "LNS-04n", "keep": "open_high", "linked_structures": True},
}


def effective_grade(o: Dict[str, Any]) -> str:
    """The grade a list shows for an observation (officer grade when recorded, else the system grade)."""
    g = o.get("grade") or {}
    return g.get("display") or g.get("system") or "Advisory"


def focus_of(role: Optional[Dict[str, Any]]) -> str:
    """The role's focus from the catalogue (``"all"`` when the role has none or there is no role)."""
    f = (role or {}).get("focus") or "all"
    return f if f in FOCUS else "all"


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


def _ids(observations: List[Dict[str, Any]], role: Dict[str, Any], actions: List[str]) -> Dict[str, List[str]]:
    """Every named id set a lens uses, computed once: ``referred``, ``dismissed_earlier``, ``countersign``,
    ``in_scope``, ``open_high``."""
    level = role.get("level")
    scope = role.get("scope")
    out: Dict[str, List[str]] = {k: [] for k in ("referred", "dismissed_earlier", "countersign", "in_scope", "open_high")}
    for o in observations:
        oid = o["id"]
        if scope and scope in (o.get("volumes") or []):
            out["in_scope"].append(oid)
        if effective_grade(o) in HIGH and (o.get("status") or {}).get("code", "to_decide") in _OPEN:
            out["open_high"].append(oid)
        if level and level > 1:
            if _decision_at(o, level - 1) == "refer" and not _decision_at(o, level):
                out["referred"].append(oid)
            if any(_decision_at(o, lv) == "dismiss" for lv in range(1, level)) and effective_grade(o) in HIGH:
                out["dismissed_earlier"].append(oid)
        og = (o.get("grade") or {}).get("officer") or {}
        if "countersign" in actions and level and og.get("provisional") and not og.get("countersigned") and (og.get("level") or 0) < level:
            out["countersign"].append(oid)
    return out


def _insights(ids: Dict[str, List[str]], observations: List[Dict[str, Any]], scope: Optional[str]) -> List[Dict[str, Any]]:
    """Computed sentences for the non-empty id sets (OVR insights)."""
    out: List[Dict[str, Any]] = []
    n = {k: len(v) for k, v in ids.items()}
    if n["referred"]:
        out.append({"key": "referred", "ids": ids["referred"],
                    "text": f"{fmt.plural(n['referred'], 'observation')} referred to your level by the previous level {'is' if n['referred'] == 1 else 'are'} waiting for your decision."})
    if n["dismissed_earlier"]:
        out.append({"key": "dismissed_earlier", "ids": ids["dismissed_earlier"],
                    "text": f"{fmt.plural(n['dismissed_earlier'], 'Critical or Major observation')} {'was' if n['dismissed_earlier'] == 1 else 'were'} dismissed at an earlier level; read the reasons before you forward."})
    if n["countersign"]:
        out.append({"key": "countersign", "ids": ids["countersign"],
                    "text": f"{fmt.plural(n['countersign'], 'lowered grade')} from an earlier level {'is' if n['countersign'] == 1 else 'are'} provisional until you countersign."})
    if scope and n["in_scope"]:
        status = {o["id"]: (o.get("status") or {}).get("code") for o in observations}
        undecided = sum(1 for i in ids["in_scope"] if status.get(i) == "to_decide")
        out.append({"key": "scope", "ids": ids["in_scope"],
                    "text": f"{fmt.plural(n['in_scope'], 'observation')} in the {scope} volume; {undecided} to decide."})
    return out


def _blocks(role: Dict[str, Any], actions: List[str], first: str) -> List[str]:
    """The blocks under the Overview's lead block, in the order this role's own work needs them.

    ``states`` (how the structures compare between documents), ``counts`` (observations by grade and decision) and ``corridor``
    (where the observations sit along the road). Driven by the catalogue (focus, level, actions), never by a role name: a domain
    expert reads the register differences first, a road-safety or land role reads the corridor first, the level that vets what the
    level below decided reads the decisions first, the level that raises the file reads the corridor first.
    """
    focus, level = focus_of(role), role.get("level")
    if first == "brief":
        return ["counts", "corridor"]
    if focus == "structures":
        return ["states", "counts", "corridor"]
    if focus in ("safety", "land"):
        return ["corridor", "counts"]
    if "put_up" in actions and "forward" not in actions:  # raises the file for the officer above
        return ["corridor", "counts"]
    return ["counts", "corridor"]


def review(bundle: Dict[str, Any], role: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """The lens core of ``role`` on one review bundle (see module docstring).

    Args:
        bundle: The review view (``observations``, ``permissions``, ``position``) as served to this caller.
        role: Catalogue entry (or its public view) of the caller - the "act as" role for an evaluator; None for an
            anonymous reader.

    Returns:
        The core lens dict; it also carries the private ``_ids`` used by :func:`corridor` (removed by :func:`public`).
    """
    role = role or {}
    level = role.get("level")
    scope = role.get("scope")
    actions = list((bundle.get("permissions") or {}).get("actions") or [])
    mode = _mode(actions)
    obs = bundle.get("observations") or []
    ids = _ids(obs, role, actions)
    with_you = bool((bundle.get("position") or {}).get("with_you"))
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
    return {
        "id": focus_of(role),
        "role": role.get("id"),
        "mode": mode,
        "scope": scope,
        "filter": flt,
        "first": first,
        "blocks": _blocks(role, actions, first),
        "tab": "observations" if first == "tasks" and level in (1, 2) else "overview",
        "level": level,
        "next_level": roles.LEVELS.get((level or 0) + 1, {}).get("name") if level else None,
        "countersign_ids": ids["countersign"],
        "insights": _insights(ids, obs, scope),
        "_ids": ids,
    }


def public(core: Dict[str, Any]) -> Dict[str, Any]:
    """The core as served (private id sets removed)."""
    return {k: v for k, v in core.items() if not k.startswith("_")}


def corridor(core: Dict[str, Any], structures: List[Dict[str, Any]], links: Dict[str, List[str]]) -> Dict[str, Any]:
    """Corridor and Register projection of a lens core.

    Args:
        core: Result of :func:`review` for the caller.
        structures: Register structures of the review (``id``).
        links: Structure id -> linked observation ids (:func:`server.corridor.geo.links`).

    Returns:
        ``{id, role, label_id, note_id, tracks, diff_only, structures, observations}`` (see module docstring).
    """
    spec = FOCUS.get(core.get("id", "all"), {})
    keep = core.get("_ids", {}).get(spec["keep"], []) if spec.get("keep") else None
    sids = None
    if keep is not None and spec.get("linked_structures"):
        wanted = set(keep)
        sids = [s["id"] for s in structures if wanted.intersection(links.get(s["id"], []))]
    return {
        "id": core.get("id", "all"),
        "role": core.get("role"),
        "label_id": spec.get("label_id", ""),
        "note_id": spec.get("note_id", ""),
        "tracks": {**_TRACKS, **spec.get("tracks", {})},
        "diff_only": bool(spec.get("diff_only")),
        "structures": sids,
        "observations": keep,
    }
