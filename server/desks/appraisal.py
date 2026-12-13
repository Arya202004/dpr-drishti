"""Level 4 desk: Member (Chair of PATSC/IAC) and the committee members (B2.10).

@module   server.desks.appraisal
@layer    domain
@stability stable

COPY_DECK rows INB-MEM-01 .. INB-MEM-06. The insights are the appraisal desk's decision package: grades by decision, the
open Critical observations with their trail, the technical-appraisal authority of the cost band (PC 18.21/2017, shown as
interpreted) and the conditions proposed.
"""

from __future__ import annotations

import collections
from typing import Any, Dict, List

from .. import fmt, roles, trail
from .base import COMPUTED, INTERPRETED, VERIFIED, Column, Ctx, Desk, Tile, insight
from .common import HIGH, cert_date, certs, code, events, gate, link, rids, select, title, with_you_tile
from .hq import TD_CERTS, appraisal_authority

FILE_CERTS = TD_CERTS + ("technical_appraisal_note",)


def decision_package(c: Ctx) -> List[Dict[str, Any]]:
    """The package put up to the committee: observations by decision for each review with the officer."""
    out = []
    for r in c.mine:
        by = collections.Counter(code(o) for o in r.snap.obs)
        out.append(insight(
            "decision_package", "Decision package", len(r.snap.obs), "observations",
            f"{title(r)}: {len(r.snap.obs)} observations; {by['accepted']} accepted, {by['dismissed']} dismissed, {by['referred']} referred, {by['to_decide']} still to decide.",
            "Observations of the review counted by their status at the review's level.", ["review record"],
            review_ids=[r.snap.rid], link=link("decision", review=r.snap.rid)))
    return out


def _last_event(rv, oid: str) -> str:
    evs = [e for e in rv.snap.events if e["object_id"] == oid and e["what"] in ("accept", "dismiss", "refer", "grade_change", "countersign", "proposed")]
    if not evs:
        return "no decision recorded"
    e = evs[-1]
    who = (roles.get(e["role_id"]) or {}).get("title", e["role_id"])
    return f"{trail.EVENT_TYPES[e['what']]['label'].lower()} by {who} on {trail.fmt_ist(e['at_utc'], False)}"


def open_critical_with_trail(c: Ctx) -> List[Dict[str, Any]]:
    """Critical observations that are not dismissed and not complied, each with the last decision on its trail."""
    rows = []
    for r in c.mine:
        for o in r.snap.obs:
            if gate(o) == "Critical" and code(o) in ("to_decide", "accepted", "referred"):
                rows.append((r, o))
    if not rows:
        return []
    detail = "; ".join(f"{o['id']}: {_last_event(r, o['id'])}" for r, o in rows[:5])
    return [insight(
        "open_critical", "Critical observations still open", len(rows), "observations",
        f"{fmt.plural(len(rows), 'Critical observation')} {'is' if len(rows) == 1 else 'are'} open. {detail}.",
        "Observations graded Critical (for gating) that are To decide, Accepted or Referred, with the last decision in the record.",
        ["review record"], review_ids=sorted({r.snap.rid for r, _ in rows}), observation_ids=[o["id"] for _, o in rows],
        link=link("observations", grade="Critical"))]


def conditions_proposed(c: Ctx) -> List[Dict[str, Any]]:
    """Conditions recorded with a recommendation or added by the committee."""
    n = sum(len(e["conditions"]) for r in c.mine for e in r.snap.events if e["what"] in ("recommend", "condition_added"))
    n += sum(1 for r in c.mine for e in r.snap.events if e["what"] == "condition_added" and not e["conditions"])
    if not n:
        return []
    return [insight(
        "conditions_proposed", "Conditions proposed", n, "conditions",
        f"{fmt.plural(n, 'condition')} {'is' if n == 1 else 'are'} recorded with the recommendation. Conditions are Drishti's wording; no circular names conditions for DPRs.",
        "Conditions in the record of the reviews with you (recommendation and condition events).", ["review record"],
        status=INTERPRETED, review_ids=rids(c.mine), link=link("decision"))]


NOT_YET = "Not yet at this level"
LEVEL = 4


def _at_level(rv) -> bool:
    """True when the file has reached this desk's level (it is "put up" only from then on)."""
    return rv.row.get("level") == LEVEL


def _put_up_by(rv, c) -> Any:
    """Who put the file up, or "Not yet at this level" while it is still at a lower level."""
    if not _at_level(rv):
        return NOT_YET
    sb = rv.row.get("sent_by")
    if not sb:
        return None
    who = sb.get("who") or {}
    return {"text": f"{who.get('name', '')}, {who.get('role_title', '')} - {sb.get('at', '')}".strip(", -")}


def _readiness(rv, c) -> str:
    """Critical observations by decision, undecided first; never reads as ready while one is still to decide."""
    if not _at_level(rv):
        return NOT_YET
    crit = collections.Counter(code(o) for o in rv.snap.obs if gate(o) == "Critical")
    parts = []
    if crit["to_decide"]:
        parts.append(f"{crit['to_decide']} Critical to decide")
    if crit["accepted"]:
        parts.append(f"{crit['accepted']} Critical accepted, not complied")
    if crit["referred"]:
        parts.append(f"{crit['referred']} Critical referred")
    return "; ".join(parts) if parts else "No Critical observation open"


def _outcome(rv, c) -> str:
    o = (rv.snap.slim.get("workflow") or {}).get("outcome")
    return f"Recorded {trail.fmt_ist(o['at_utc'], False)}" if isinstance(o, dict) and o.get("at_utc") else ("Recorded" if o else "Not recorded")


APPRAISAL = Desk(
    id="appraisal", copy_id="B2.10", question="Which projects are ready for the committee's recommendation?",
    roles=("l4-member", "l4-secy", "l4-fin", "l4-advisor"), note_id="INB-MEM-06",
    tiles=(Tile("with_you", "INB-MEM-01", "Put up for recommendation", "reviews put up to the PATSC/IAC", lambda rv, c: _at_level(rv)),),
    columns=(
        Column("INB-MEM-02", "put_up_by", "Put up by", _put_up_by),
        Column("INB-MEM-03", "readiness", "Readiness", _readiness),
        Column("INB-MEM-04", "certificates", "Certificates on file", lambda rv, c: {"n": sum(1 for k in FILE_CERTS if k in certs(rv)), "of": len(FILE_CERTS)}),
        Column("INB-MEM-05", "external_outcome", "External outcome", _outcome),
    ),
    insights=(decision_package, open_critical_with_trail, appraisal_authority, conditions_proposed),
)
