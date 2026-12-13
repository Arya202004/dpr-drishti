"""Building blocks of a desk: tiles, columns, insights, and the context an insight function receives.

@module   server.desks.base
@layer    domain
@stability stable

A **desk** (COPY_DECK B2) is the home of one kind of role. It is declared once as a :class:`Desk` (question, who the role
is, tiles, columns, insight functions) and registered in :mod:`server.desks.registry`, which maps every role of
:mod:`server.roles` to its desk. An **insight** is a labelled, sourced statement computed from the reviews the caller can
open (:func:`insight`); an insight function returns ``[]`` when its list is empty, so nothing decorative is ever shown.
"""

from __future__ import annotations

import dataclasses
import datetime as _dt
from typing import Any, Callable, Dict, List, Optional, Sequence

from .. import reviews
from .snapshot import Snapshot

COMPUTED, VERIFIED, INTERPRETED = "computed", "verified", "interpreted"


@dataclasses.dataclass
class RV:
    """One review as the caller sees it: cached snapshot plus the caller-dependent row (window, holder, next move)."""

    snap: Snapshot
    row: Dict[str, Any]

    @property
    def mine(self) -> bool:
        """True when the review is with the caller."""
        return bool(self.row["with_you"])


@dataclasses.dataclass
class Ctx:
    """What an insight, tile or column function may read.

    Attributes:
        actor: The caller (the "act as" role for an evaluator).
        role: Catalogue entry of the acting role.
        every: Every open review the caller can see.
        domain: Selected domain of a DPR Cell expert (``None`` for other desks).
        today: Today's date in IST.
    """

    actor: reviews.Actor
    role: Dict[str, Any]
    every: List[RV]
    domain: Optional[str]
    today: _dt.date

    @property
    def mine(self) -> List[RV]:
        """Reviews with the caller (the Inbox)."""
        return [r for r in self.every if r.mine]


@dataclasses.dataclass(frozen=True)
class Tile:
    """A filter tile (NAVIGATION_IA 8.1): ``pred`` decides which Inbox rows it counts and filters."""

    id: str
    copy_id: str
    label: str
    scope: str
    pred: Callable[[RV, Ctx], bool]


@dataclasses.dataclass(frozen=True)
class Column:
    """A role-specific table column: ``cell`` returns the JSON value shown in the row's ``cells[key]``."""

    id: str
    key: str
    label: str
    cell: Callable[[RV, Ctx], Any]


@dataclasses.dataclass(frozen=True)
class Desk:
    """One desk (see module docstring)."""

    id: str
    copy_id: str
    question: str
    roles: Sequence[str]
    tiles: Sequence[Tile] = ()
    columns: Sequence[Column] = ()
    insights: Sequence[Callable[[Ctx], List[Dict[str, Any]]]] = ()
    title: str = "Reviews"
    primary_action: Optional[Dict[str, str]] = None
    note_id: Optional[str] = None
    empty_id: Optional[str] = None
    only_reserved: bool = False


def insight(
    key: str,
    label: str,
    value: Any,
    unit: str,
    text: str,
    definition: str,
    data: Sequence[str],
    *,
    basis: str = "",
    status: str = COMPUTED,
    review_ids: Sequence[str] = (),
    observation_ids: Sequence[str] = (),
    link: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Build one insight in the served shape (docs/API.md, "GET /api/v2/me/desk").

    Args:
        key: Stable id of the insight.
        label: What the number is.
        value: The computed number (or short value).
        unit: Unit word(s) of ``value``.
        text: One sentence built from the counted data.
        definition: How the number is defined (shown with the insight).
        data: Which records it is computed from.
        basis: The circular and page the rule rests on, when there is one.
        status: ``computed``, ``verified`` (the rule is a verified clause) or ``interpreted`` (Drishti's reading).
        review_ids: Reviews the insight is about.
        observation_ids: Observations the insight counts.
        link: Where the interface sends the officer (``{screen, params}``).
    """
    return {
        "key": key,
        "label": label,
        "value": value,
        "unit": unit,
        "text": text,
        "review_ids": list(review_ids),
        "observation_ids": list(observation_ids)[:50],
        "source": {"definition": definition, "data": list(data), "basis": basis, "status": status},
        "link": link,
    }
