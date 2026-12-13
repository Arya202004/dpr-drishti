"""Role desks: the role-scoped home payload of ``GET /api/v2/me/desk`` (R-ROLE, COPY_DECK B2).

@module   server.desks
@layer    domain
@stability stable

:func:`build` assembles the payload for one caller:

1. the reviews the caller may open (:func:`server.access.visible_ids`, no parsing), each as a cached
   :class:`server.desks.snapshot.Snapshot` plus the caller-dependent inbox row (:func:`server.reviews.row`);
2. the Inbox / Sent / Closed / All views and their counts (:func:`server.reviews.bucket`, one rule shared with
   ``GET /api/v2/reviews``);
3. the desk of the acting role (:mod:`server.desks.registry`): tiles (value = rows the tile filters), role columns, insights.

Nothing is hard-coded: every number comes from the reviews' own records, and each insight carries its definition and
sources. The whole payload is cached per (role, caller, query, versions of the reviews, day); any saved change to a
review changes its version and so the key. The route adds a weak ETag per role.
"""

from __future__ import annotations

import collections
import datetime as _dt
import threading
from typing import Any, Dict, List, Optional

from .. import access, catalog, fmt, reviews, roles, trail
from . import domains, evaluator, registry, snapshot
from .base import RV, Ctx, Desk

_VIEWS = ("inbox", "sent", "closed", "all")
_CACHE: "collections.OrderedDict[Any, Dict[str, Any]]" = collections.OrderedDict()
_LOCK = threading.Lock()
_CACHE_MAX = 128
_EMPTY = {"inbox": "EMP-01", "sent": "EMP-02", "closed": "EMP-03"}


class DeskError(ValueError):
    """An unknown ``view``, ``tile`` or ``domain`` in the request (HTTP 400 ``bad_request``)."""


def who_line(role: Dict[str, Any]) -> Dict[str, str]:
    """One line saying who the role is and what it does, from the role catalogue (R-EVAL 3)."""
    entry = catalog.duties_of(role.get("rid"))
    if not entry:
        return {"text": {"admin": "Manages users, roles and rule packs. Has no decision power in a review.",
                         "evaluator": "Looks at the whole review chain and acts as any role on a copy of the sample."}.get(role["kind"], role["designation"]),
                "basis": ""}
    duties = entry.get("duties") or []
    cite = (entry.get("citations") or [{}])[0]
    text = f"{role['designation']}. " + "; ".join(duties[:2]).capitalize() + "."
    return {"text": text, "basis": f"{cite.get('circular', '')}, {cite.get('where', '')}".strip(", ")}


def _reviews_of(actor: reviews.Actor, principal: Optional[access.Principal], role: Dict[str, Any], desk: Desk) -> List[RV]:
    if role["kind"] == "admin" or principal is None:
        return []
    out = []
    for rid in access.visible_ids(principal, 200, v2=True):
        snap = snapshot.get(rid)
        if not snap or snap.static["showcase"] or snap.slim.get("archived"):
            continue
        if desk.only_reserved and not snap.reserved:
            continue
        out.append(RV(snap, reviews.row(snap.slim, actor, snap.static)))
    return out


def _tile_view(desk: Desk, ctx: Ctx, inbox: List[RV], now: str) -> List[Dict[str, Any]]:
    tiles = []
    for t in desk.tiles:
        n = sum(1 for rv in inbox if t.pred(rv, ctx))
        if n:
            tiles.append({"id": t.id, "copy_id": t.copy_id, "label": t.label, "value": n, "scope": t.scope, "as_of": now, "filter": {"tile": t.id}})
    return tiles


def build(
    actor: reviews.Actor,
    principal: Optional[access.Principal],
    *,
    view: str = "inbox",
    tile: Optional[str] = None,
    stage: Optional[str] = None,
    nh: Optional[str] = None,
    domain: Optional[str] = None,
) -> Dict[str, Any]:
    """The desk payload for ``actor`` (see docs/API.md, "GET /api/v2/me/desk").

    Raises:
        DeskError: for an unknown view, tile or domain.
    """
    role = roles.get(actor.role_id) or {}
    desk = registry.for_role(actor.role_id)
    if desk is None:
        raise DeskError("This role has no desk.")
    if view not in _VIEWS:
        raise DeskError("Choose Inbox, Sent, Closed or All.")
    if tile and tile not in {t.id for t in desk.tiles}:
        raise DeskError("That tile does not exist on your desk.")
    if domain and domain not in domains.DOMAINS:
        raise DeskError("That domain does not exist.")
    dom = (domain or domains.default_for(role.get("focus", ""))) if desk.id == "domain_expert" else None
    rvs = _reviews_of(actor, principal, role, desk)
    today = trail.now_utc().astimezone(trail.IST).date()
    key = (actor.role_id, actor.key, actor.evaluator, view, tile, stage, nh, dom, today, tuple((r.snap.rid, r.snap.sig) for r in rvs))
    with _LOCK:
        hit = _CACHE.get(key)
        if hit is not None:
            _CACHE.move_to_end(key)
    if hit is None:
        hit = _assemble(actor, role, desk, rvs, today, view, tile, stage, nh, dom)
        with _LOCK:
            _CACHE[key] = hit
            while len(_CACHE) > _CACHE_MAX:
                _CACHE.popitem(last=False)
    return {**hit, "as_of": trail.fmt_ist(trail.iso_utc(trail.now_utc()))}


def _assemble(actor, role, desk: Desk, rvs: List[RV], today, view, tile, stage, nh, dom) -> Dict[str, Any]:
    ctx = Ctx(actor, role, rvs, dom, today)
    now = trail.fmt_ist(trail.iso_utc(trail.now_utc()))
    buckets: Dict[str, List[RV]] = {"inbox": [], "sent": [], "closed": [], "all": list(rvs)}
    for rv in rvs:
        b = reviews.bucket(rv.snap.slim, rv.row, actor)
        if b:
            buckets[b].append(rv)
            if b == "sent":
                rv.row["can_pull_back"] = not rv.row["opened"]
    rows = buckets[view]
    if stage:
        rows = [r for r in rows if r.snap.static["stage"] == stage]
    if nh:
        rows = [r for r in rows if r.snap.static["nh"] == nh]
    if tile:
        t = next(t for t in desk.tiles if t.id == tile)
        rows = [r for r in rows if t.pred(r, ctx)]
    rows = sorted(rows, key=lambda r: (r.row["due_utc"] or "9999", r.row["title"] or ""))
    items = [{**r.row, "cells": {c.key: c.cell(r, ctx) for c in desk.columns}} for r in rows]
    empty = None
    if not items:
        eid = desk.empty_id if (desk.empty_id and view == "inbox" and not (stage or nh or tile)) else ("EMP-04" if (stage or nh or tile) else _EMPTY.get(view, "EMP-01"))
        empty = {"id": eid}
    insights = [i for fn in desk.insights for i in fn(ctx)]
    who = who_line(role)
    return {
        "request": {"view": view, "tile": tile, "stage": stage, "nh": nh, "domain": dom},
        "role": roles.public_role(role),
        "desk": {
            "id": desk.id, "copy_id": desk.copy_id, "title": desk.title, "question": desk.question, "who": who["text"], "who_basis": who["basis"],
            "primary_action": desk.primary_action if "record_receipt" in role["actions"] else None, "note_id": desk.note_id if "recommend" not in role["actions"] else None,
            "domains": domains.listing() if desk.id == "domain_expert" else None,
        },
        "counts": {k: len(v) for k, v in buckets.items()},
        "filters": {"stages": sorted({r.snap.static["stage"] for r in rvs if r.snap.static.get("stage")}),
                    "nhs": sorted({r.snap.static["nh"] for r in rvs if r.snap.static.get("nh")})},
        "tiles": _tile_view(desk, ctx, buckets["inbox"], now),
        "columns": [{"id": c.id, "key": c.key, "label": c.label} for c in desk.columns],
        "table": {"caption_n": len(items), "view": view, "items": items},
        "insights": insights,
        "empty": empty,
        "evaluator": evaluator.flow(access.sample_id(actor.key), actor.role_id) if actor.evaluator else None,
    }
