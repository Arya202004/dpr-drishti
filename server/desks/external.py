"""External reviewer desks: Peer Review Consultant (B2.8) and Road Safety Consultant (B2.9).

@module   server.desks.external
@layer    domain
@stability stable

COPY_DECK rows INB-PRC-01 .. INB-PRC-03 and INB-RSC-01 .. INB-RSC-03. External reviewers remark and raise observations;
they never decide. Windows and limits are those of PC 10.2.24/2020 page 2 (15 days, at most 2 DPRs) and PC 12.26/2022.
"""

from __future__ import annotations

from typing import Any, Dict, List

from .. import fmt
from .base import COMPUTED, VERIFIED, Column, Ctx, Desk, Tile, insight
from .common import cert_date, certs, code, link, rids, select, title, with_you_tile

PEER_WINDOW_DAYS = 15
PEER_MAX_ASSIGNED = 2
PEER_BASIS = "PC 10.2.24/2020, page 2"


def _peer_day(rv) -> int:
    from .. import trail

    start = trail.parse_utc(rv.row["since_utc"] if "since_utc" in rv.row else (rv.snap.slim.get("workflow") or {}).get("since_utc", ""))
    return 1 if not start else (trail.now_utc().astimezone(trail.IST).date() - start.astimezone(trail.IST).date()).days + 1


def peer_assignment(c: Ctx) -> List[Dict[str, Any]]:
    """Reviews assigned to the Peer Review Consultant against the limit of two at a time."""
    n = len(c.mine)
    if not n:
        return []
    return [insight(
        "peer_assigned", "DPRs assigned to you", n, f"of a maximum of {PEER_MAX_ASSIGNED}",
        f"{n} of {PEER_MAX_ASSIGNED} DPRs assigned." + (" You are over the limit; tell the Technical Division." if n > PEER_MAX_ASSIGNED else ""),
        "Reviews at Level 3 with you; a reviewer may hold at most 2 DPRs at a time.", ["review record"], basis=PEER_BASIS,
        status=VERIFIED, review_ids=rids(c.mine))]


def peer_window(c: Ctx) -> List[Dict[str, Any]]:
    """Day of the 15-day peer review window for the review nearest its end."""
    rows = c.mine
    if not rows:
        return []
    r = max(rows, key=_peer_day)
    d = _peer_day(r)
    return [insight(
        "peer_window", "Day of the peer review window", d, f"of {PEER_WINDOW_DAYS}",
        f"{title(r)}: day {d} of {PEER_WINDOW_DAYS}" + (f"; {d - PEER_WINDOW_DAYS} days past the expected time." if d > PEER_WINDOW_DAYS else f"; {PEER_WINDOW_DAYS - d} days left."),
        "Days since the review reached Level 3, counting that day as day 1, against the 15 days expected for a peer review.",
        ["movement record"], basis=PEER_BASIS, status=VERIFIED, review_ids=[r.snap.rid])]


def conflict_certificate_missing(c: Ctx) -> List[Dict[str, Any]]:
    """Reviews for which the conflict-of-interest certificate is not recorded (required before the review)."""
    rows = [r for r in c.mine if "peer_conflict_certificate" not in certs(r)]
    if not rows:
        return []
    return [insight(
        "conflict_missing", "Conflict certificate not recorded", len(rows), "reviews",
        f"The conflict certificate is not recorded in {fmt.plural(len(rows), 'review')}; record it before you review.",
        "Reviews with you whose record has no peer review conflict certificate.", ["review record"], basis=PEER_BASIS,
        status=VERIFIED, review_ids=rids(rows), link=link("decision"))]


def structures_open(c: Ctx) -> List[Dict[str, Any]]:
    """Open observations on structures (the peer reviewer's focus: design of bridges and structures)."""
    obs = select(c.mine, lambda o, rv: "structures" in rv.snap.domains_of.get(o["id"], []) and code(o) in ("to_decide", "accepted", "referred"))
    if not obs:
        return []
    return [insight(
        "structures_open", "Open observations on structures", len(obs), "observations",
        f"{fmt.plural(len(obs), 'open observation')} cite structure documents; you may add remarks to them.",
        "Observations that cite a structures document and are still open. Volume map: Drishti's interpretation.",
        ["review record", "documents"], status="interpreted", review_ids=sorted({o["_rid"] for o in obs}),
        observation_ids=[o["id"] for o in obs], link=link("observations", domain="structures"))]


PRC = Desk(
    id="peer_review", copy_id="B2.8", question="Have I covered my assignment within 15 days?", roles=("ext-prc",),
    tiles=(Tile("with_you", "INB-PRC-01", "Assigned to you", "DPRs assigned by Member (Projects) through CGM(T)", lambda rv, c: True),),
    columns=(
        Column("INB-PRC-02", "day", "Day", lambda rv, c: {"day": _peer_day(rv), "of": PEER_WINDOW_DAYS, "basis": PEER_BASIS}),
        Column("INB-PRC-03", "conflict_certificate", "Conflict certificate",
               lambda rv, c: f"Recorded {cert_date(rv, 'peer_conflict_certificate')}" if cert_date(rv, "peer_conflict_certificate") else "Not recorded"),
    ),
    insights=(peer_assignment, peer_window, conflict_certificate_missing, structures_open),
)


def sign_checks(c: Ctx) -> List[Dict[str, Any]]:
    """Sign types whose counts differ between Schedule C and the cost estimate, and the placement rules that do not match."""
    differs = sum(rv.snap.signs.get("types", {}).get("DIFFERS", 0) for rv in c.every)
    total = sum(sum(rv.snap.signs.get("types", {}).values()) for rv in c.every)
    rules = [(rv, r) for rv in c.every for r in rv.snap.signs.get("rules", []) if r.get("state") not in (None, "AS_RULE", "MATCHES_RULE")]
    if not (differs or rules):
        return []
    rv0 = next(rv for rv in c.every if rv.snap.signs.get("types") or rv.snap.signs.get("rules"))
    return [insight(
        "sign_checks", "Sign counts that differ", differs, "sign types",
        f"{differs} of {total} sign types have different counts in Schedule C and the cost estimate; {fmt.plural(len(rules), 'placement rule')} "
        f"{'does' if len(rules) == 1 else 'do'} not match the number given.",
        "Sign types compared between Schedule C and the cost estimate (same / differs / one source), and placement rules (for example curve warning signs for radius under 300 m) tested against the number of signs given.",
        ["register: signs"], review_ids=[rv0.snap.rid], link=link("register", tab="signs"))]


def road_safety_open(c: Ctx) -> List[Dict[str, Any]]:
    """Open observations on traffic and safety documents (road furniture, facilities, traffic survey)."""
    obs = select(c.mine, lambda o, rv: "traffic" in rv.snap.domains_of.get(o["id"], []) and code(o) in ("to_decide", "accepted", "referred"))
    if not obs:
        return []
    return [insight(
        "safety_open", "Open observations on safety documents", len(obs), "observations",
        f"{fmt.plural(len(obs), 'open observation')} cite traffic and road furniture documents.",
        "Observations that cite a traffic or road-furniture document and are still open. Volume map: Drishti's interpretation.",
        ["review record", "documents"], status="interpreted", review_ids=sorted({o["_rid"] for o in obs}),
        observation_ids=[o["id"] for o in obs], link=link("observations", domain="traffic"))]


def _rsa_report(rv, c) -> str:
    d = cert_date(rv, "rsa_report")
    return f"Submitted {d}" if d else "Not submitted"


def _rsa_response(rv, c) -> str:
    if not cert_date(rv, "rsa_report"):
        return "-"
    d = cert_date(rv, "rsa_incorporated")
    return f"Recorded {d}" if d else "Awaited"


RSC = Desk(
    id="road_safety", copy_id="B2.9", question="Which draft DPRs await my road safety audit?", roles=("ext-rsc",),
    tiles=(Tile("with_you", "INB-RSC-01", "Assigned to you", "draft DPRs for Stage 2 road safety audit", lambda rv, c: True),),
    columns=(
        Column("INB-RSC-02", "report_status", "Report status", _rsa_report),
        Column("INB-RSC-03", "response_by_pd", "Response by PD", _rsa_response),
    ),
    insights=(sign_checks, road_safety_open),
)
