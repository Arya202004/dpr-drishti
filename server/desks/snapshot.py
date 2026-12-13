"""Per-review derived data, cached by review version (file signature).

@module   server.desks.snapshot
@layer    domain
@stability stable

Building a review's observations, counts, domains and compact record costs a few milliseconds up to a few hundred for
a large upload; a desk needs it for every review the caller can open. :func:`get` therefore keeps one
:class:`Snapshot` per ``(review id, file signature)`` in a bounded LRU: a change to the review (any saved event) changes
the signature, so a snapshot is never stale, and nothing caller-dependent (window, holder, next move) is cached.
"""

from __future__ import annotations

import collections
import dataclasses
import json
import threading
from typing import Any, Dict, List, Optional, Tuple

from .. import config, reviews
from . import domains

_MAX = 96
_CACHE: "collections.OrderedDict[Tuple[str, int, int], Snapshot]" = collections.OrderedDict()
_LOCK = threading.Lock()
#: Keys of a stored review that :func:`server.reviews.row` and :func:`server.reviews.position` read.
_SLIM_KEYS = ("id", "workflow", "archived", "created", "stage", "draft_final", "sample_copy", "owner_key", "showcase", "pinned")


@dataclasses.dataclass(frozen=True)
class Snapshot:
    """Derived, caller-independent data of one review version."""

    rid: str
    sig: Tuple[int, int]
    slim: Dict[str, Any]
    static: Dict[str, Any]
    obs: List[Dict[str, Any]]
    counts: Dict[str, Any]
    project: Dict[str, Any]
    docs: Dict[str, Dict[str, Any]]
    domains_of: Dict[str, List[str]]
    events: List[Dict[str, Any]]
    civil_cost_cr: Optional[float]
    civil_cost_ref: Optional[Dict[str, Any]]
    extent: str
    structure_states: Dict[str, int]
    signs: Dict[str, Any]
    reserved: bool


def _compact(ev: Dict[str, Any]) -> Dict[str, Any]:
    who, to = ev.get("who") or {}, ev.get("to_whom") or {}
    cert = ((ev.get("extra") or {}).get("certificate") or {}).get("kind")
    return {
        "seq": ev["seq"], "what": ev["what"], "role_id": who.get("role_id", ""), "level": who.get("level"),
        "at_utc": ev["at_utc"], "to_role": to.get("role_id", ""), "object_id": (ev.get("on") or {}).get("object_id", ""),
        "certificate": cert, "conditions": (ev.get("extra") or {}).get("conditions") or [],
        "after": ev.get("after"),
    }


def _build(rid: str, sig: Tuple[int, int], run: Dict[str, Any]) -> Snapshot:
    v = reviews.adapt(run)
    obs = reviews.observations(run)
    docs = {d["id"]: d for d in v.get("documents") or []}
    slim = {k: run[k] for k in _SLIM_KEYS if k in run}
    slim["approval"] = {k: (run.get("approval") or {}).get(k) for k in ("current", "state")}
    project = v.get("project") or {}
    civil = project.get("civil_cost_cr")
    fact = next((f for f in v.get("facts") or [] if f.get("key") == "civil_cost"), None)
    ext = next((f for f in v.get("facts") or [] if f.get("key") == "design_extent"), None)
    c = reviews.counts(run, obs)
    wf = run.get("workflow") or {}
    return Snapshot(
        rid=rid, sig=sig, slim=slim, static=reviews.row_static(run), obs=obs, counts=c, project=project, docs=docs,
        domains_of={o["id"]: sorted(domains.of_observation(o, docs)) for o in obs},
        events=[_compact(e) for e in run.get("trail") or []],
        civil_cost_cr=float(civil) if civil else None,
        civil_cost_ref=((fact or {}).get("refs") or [None])[0],
        extent=(ext or {}).get("value", ""),
        structure_states=c["structure_states"],
        signs=_signs(run.get("signs") or {}),
        reserved=bool(wf.get("reserved")),
    )


def _signs(s: Dict[str, Any]) -> Dict[str, Any]:
    return {"types": s.get("per_type_state_counts") or {},
            "rules": [{"rule": r.get("rule"), "state": r.get("state"), "given": r.get("given"), "applicable": r.get("applicable"),
                       "ref": (r.get("refs") or [None])[0]} for r in s.get("rule_checks") or []]}


def signature(rid: str) -> Optional[Tuple[int, int]]:
    """``(mtime_ns, size)`` of the stored review, or None when it does not exist."""
    try:
        st = (config.STORE / "runs" / f"{rid}.json").stat()
    except OSError:
        return None
    return (st.st_mtime_ns, st.st_size)


def get(rid: str) -> Optional[Snapshot]:
    """The snapshot of review ``rid`` at its current version (None when the review is missing or unreadable)."""
    sig = signature(rid)
    if sig is None:
        return None
    key = (rid, *sig)
    with _LOCK:
        hit = _CACHE.get(key)
        if hit:
            _CACHE.move_to_end(key)
            return hit
    try:
        run = json.loads((config.STORE / "runs" / f"{rid}.json").read_text(encoding="utf-8"))
        snap = _build(rid, sig, run)
    except (OSError, ValueError, KeyError):
        return None
    with _LOCK:
        for k in [k for k in _CACHE if k[0] == rid]:
            del _CACHE[k]
        _CACHE[key] = snap
        while len(_CACHE) > _MAX:
            _CACHE.popitem(last=False)
    return snap


def clear() -> None:
    """Drop every snapshot (tests)."""
    with _LOCK:
        _CACHE.clear()
