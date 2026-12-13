"""Desks outside the review chain: Chairman, NHAI (B2.11) and Administrator (B2.13).

@module   server.desks.reserved
@layer    domain
@stability stable

The Chairman's list holds only matters reserved to the Authority (PC 18.92/2023; Land Acquisition Committee items,
PC 7.1.87/2025); on most days it is empty (INB-CHR-02). The Administrator's home is Administration (B13); the desk
carries the record-check and queue figures of :mod:`server.admin`.
"""

from __future__ import annotations

from typing import Any, Dict, List

from .. import fmt
from .base import VERIFIED, Column, Ctx, Desk, Tile, insight
from .common import link, rids, title


def reserved_matters(c: Ctx) -> List[Dict[str, Any]]:
    """Reviews carrying a matter reserved to the Authority."""
    rows = [r for r in c.every if r.snap.reserved]
    if not rows:
        return []
    return [insight(
        "reserved_matters", "Matters reserved to the Authority", len(rows), "reviews",
        f"{fmt.plural(len(rows), 'review')} carry a matter reserved to the Authority: {title(rows[0])}" + (" and others." if len(rows) > 1 else "."),
        "Reviews whose record marks a matter as reserved to the Authority.", ["review record"],
        basis="PC 18.92/2023; PC 7.1.87/2025", status=VERIFIED, review_ids=rids(rows))]


CHAIRMAN = Desk(
    id="chairman", copy_id="B2.11", title="Matters reserved to the Authority", question="Is any matter reserved to the Authority waiting for me?",
    roles=("chairman",), empty_id="INB-CHR-02", only_reserved=True,
    tiles=(Tile("with_you", "INB-CHR-01", "Reserved matters", "matters reserved to the Authority", lambda rv, c: True),),
    insights=(reserved_matters,),
)


def admin_figures(c: Ctx) -> List[Dict[str, Any]]:
    """Record-check and queue figures for the Administrator's home."""
    from .. import admin

    s = admin.status()
    rc = s["record_check"]
    out = [insight(
        "record_check", "Reviews with an altered record entry", len(rc["altered"]), "reviews",
        f"{rc['reviews']} reviews checked; {len(rc['altered'])} with an altered entry.",
        "Every stored review's record re-checked against its signatures and anchor.", ["review record"],
        review_ids=[a["review_id"] for a in rc["altered"]], link=link("admin", section="system"))]
    out.append(insight(
        "checks_waiting", "Reviews waiting for checks", s["jobs"]["queued"], "reviews",
        f"{s['jobs']['queued']} waiting; {s['jobs']['running']} of {s['jobs']['max']} checks running now.",
        "Submissions queued and running in the job pool.", ["job queue"], link=link("admin", section="system")))
    return out


ADMIN = Desk(
    id="admin", copy_id="B2.13", title="Administration", question="Who can do what, and is the system working within its limits?",
    roles=("admin",), insights=(admin_figures,),
)
