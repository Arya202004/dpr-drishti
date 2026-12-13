"""Helpers shared by the desk definitions: observation selectors, certificate lookups, the generic tiles.

@module   server.desks.common
@layer    domain
@stability stable
"""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Sequence

from .. import fmt, trail
from .base import RV, Ctx, Tile

HIGH = ("Critical", "Major")


def gate(o: Dict[str, Any]) -> str:
    """The grade used for gating (the system grade while an officer's down-grade is provisional)."""
    return o["grade"]["gate"]


def code(o: Dict[str, Any]) -> str:
    """Status code of an observation at the review's level (``to_decide``, ``accepted`` ...)."""
    return o["status"]["code"]


def decided_at(o: Dict[str, Any], level: int) -> str:
    """The decision word recorded at ``level`` (``accept`` / ``dismiss`` / ``refer``) or ``""``."""
    return (o.get("decisions") or {}).get(str(level), {}).get("what", "")


def select(rvs: Sequence[RV], pred: Callable[[Dict[str, Any], RV], bool]) -> List[Dict[str, Any]]:
    """Observations of ``rvs`` for which ``pred(observation, rv)`` holds (each with ``_rid`` added on a copy)."""
    return [{**o, "_rid": rv.snap.rid} for rv in rvs for o in rv.snap.obs if pred(o, rv)]


def rids(rvs: Sequence[RV]) -> List[str]:
    """Review ids of ``rvs``."""
    return [r.snap.rid for r in rvs]


def title(rv: RV) -> str:
    """Short title of a review."""
    return rv.snap.static.get("title") or rv.snap.rid


def certs(rv: RV) -> Dict[str, Any]:
    """Certificates recorded on the review (``kind -> record``)."""
    return (rv.snap.slim.get("workflow") or {}).get("certificates") or {}


def cert_date(rv: RV, kind: str) -> str:
    """Date a certificate was recorded (``13 Dec 2026``) or ``""``."""
    c = certs(rv).get(kind)
    return trail.fmt_ist(c["at_utc"], False) if c else ""


def events(rv: RV, what: str, role_id: str = "") -> List[Dict[str, Any]]:
    """Compact record events of one type (optionally by one role), oldest first."""
    return [e for e in rv.snap.events if e["what"] == what and (not role_id or e["role_id"] == role_id)]


def window_sentence(rv: RV) -> str:
    """``9 Jan 2027 (27 days left)`` or ``overdue by 3 days`` for the review's current window."""
    r = rv.row
    if r.get("days_left") is None:
        return ""
    if r["overdue_days"]:
        return f"overdue by {fmt.plural(r['overdue_days'], 'day')}"
    return f"due {r['due']} ({fmt.plural(r['days_left'], 'day')} left)"


def with_you_tile(level_text: str) -> Tile:
    """The tile every desk starts with: reviews with the caller (INB-xx-02)."""
    return Tile("with_you", "INB-02", "With you", f"reviews at {level_text} with you", lambda rv, c: True)


def due_tile() -> Tile:
    """Reviews due within 7 days of the caller's Inbox (INB-PD-03)."""
    return Tile("due_7", "INB-PD-03", "Due within 7 days", "of the reviews with you",
                lambda rv, c: rv.row["days_left"] is not None and rv.row["days_left"] <= 7)


def critical_tile() -> Tile:
    """Reviews with at least one Critical observation to decide."""
    return Tile("critical", "INB-PD-07", "Critical observations to decide",
                "reviews with at least 1 Critical observation to decide, of those with you",
                lambda rv, c: bool(rv.row["critical_to_decide"]))


def link(screen: str, **params: Any) -> Dict[str, Any]:
    """Interface link ``{screen, params}``."""
    return {"screen": screen, "params": params}
