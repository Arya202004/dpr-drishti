"""Level 2 desks: Regional Officer and GM/DGM (B2.3), Joint Advisor Environment and Plantation (B2.4).

@module   server.desks.ro
@layer    domain
@stability stable

COPY_DECK rows INB-RO-01 .. INB-RO-08 and INB-JA-01 .. INB-JA-03. A tile counts reviews (rows of the table); the
observation counts behind it are the insights.
"""

from __future__ import annotations

from typing import Any, Dict, List

from .. import fmt, trail
from .base import COMPUTED, INTERPRETED, VERIFIED, Column, Ctx, Desk, Tile, insight
from .common import HIGH, cert_date, certs, code, decided_at, due_tile, events, gate, link, rids, select, title, with_you_tile


def _referred(o, rv) -> bool:
    return decided_at(o, 1) == "refer" and not decided_at(o, 2)


def _env_waiting(rv) -> bool:
    return any("environment" in (o.get("volumes") or []) for o in rv.snap.obs) and not events(rv, "put_up", "ro-ja")


def _forwarded_by(rv, c) -> Any:
    """Who at the PIU forwarded the file, as a text cell (None until it has been forwarded)."""
    sb = rv.row.get("sent_by")
    if not sb:
        return None
    who = sb.get("who") or {}
    return {"text": f"{who.get('name', '')}, {who.get('role_title', '')} - {sb.get('at', '')}".strip(", -")}


def incoming_from_piu(c: Ctx) -> List[Dict[str, Any]]:
    """Reviews forwarded by the PIU that are now with the Regional Office."""
    rows = [r for r in c.mine if r.row.get("sent_by")]
    if not rows:
        return []
    oldest = min(rows, key=lambda r: r.row["received_utc"] or "")
    return [insight(
        "incoming_from_piu", "Reviews forwarded by the PIU", len(rows), "reviews",
        f"{fmt.plural(len(rows), 'review')} forwarded by the PIU {'is' if len(rows) == 1 else 'are'} with you; the oldest, {title(oldest)}, "
        f"reached you on {oldest.row['received']}.",
        "Reviews with you whose last movement is a forward from Level 1.", ["movement record"],
        basis="RFP 2017, page 125", status=VERIFIED, review_ids=rids(rows), link=link("desk", tile="with_you"))]


def referred_to_ro(c: Ctx) -> List[Dict[str, Any]]:
    """Observations the PIU referred to the Regional Officer and that have no decision at Level 2."""
    obs = select(c.mine, _referred)
    if not obs:
        return []
    return [insight(
        "referred_to_ro", "Observations referred to you by the PIU", len(obs), "observations",
        f"{fmt.plural(len(obs), 'observation')} {'was' if len(obs) == 1 else 'were'} referred to you by the PIU and {'has' if len(obs) == 1 else 'have'} no decision yet.",
        "Observations whose decision at Level 1 is Refer and that have no decision at Level 2.", ["review record"],
        review_ids=sorted({o["_rid"] for o in obs}), observation_ids=[o["id"] for o in obs],
        link=link("observations", status="referred_in"))]


def dismissed_by_piu(c: Ctx) -> List[Dict[str, Any]]:
    """Critical and Major observations the PIU dismissed (dismissals are where automation bias hides)."""
    obs = select(c.mine, lambda o, rv: decided_at(o, 1) == "dismiss" and gate(o) in HIGH)
    if not obs:
        return []
    return [insight(
        "dismissed_by_piu", "Critical or Major dismissed by the PIU", len(obs), "observations",
        f"{fmt.plural(len(obs), 'Critical or Major observation')} {'was' if len(obs) == 1 else 'were'} dismissed at Level 1; read the reasons before you forward.",
        "Observations graded Critical or Major whose Level 1 decision is Dismiss.", ["review record"],
        review_ids=sorted({o["_rid"] for o in obs}), observation_ids=[o["id"] for o in obs],
        link=link("observations", dismissed_at=1, grade="Critical,Major"))]


def compliance_status(c: Ctx) -> List[Dict[str, Any]]:
    """Where each review stands on compliance: with the consultant, or revised documents received at Level 1."""
    back = [r for r in c.every if r.row["status"] == "returned_to_consultant"]
    rows = [r for r in c.every if events(r, "return_for_compliance")]
    if not rows and not back:
        return []
    n_back = len(back)
    return [insight(
        "compliance_status", "Reviews returned to the consultant", len(rows), "reviews",
        f"{fmt.plural(len(rows), 'review')} {'has' if len(rows) == 1 else 'have'} been returned to the consultant for compliance; {n_back} {'is' if n_back == 1 else 'are'} with the consultant now.",
        "Reviews in your list whose record holds a return to the consultant, and those whose status is Returned to consultant.",
        ["review record"], basis="RFP 2017, page 125", status=VERIFIED, review_ids=rids(rows), link=link("history", event="return_for_compliance"))]


def environment_note(c: Ctx) -> List[Dict[str, Any]]:
    """Reviews with environment observations for which the Joint Advisor has not sent a note."""
    rows = [r for r in c.mine if _env_waiting(r)]
    if not rows:
        return []
    return [insight(
        "environment_note", "Environment note awaited", len(rows), "reviews",
        f"{fmt.plural(len(rows), 'review')} with environment observations {'has' if len(rows) == 1 else 'have'} no note from the Joint Advisor (Environment and Plantation).",
        "Reviews with you that have observations in the environment volume and no 'put up' by the Joint Advisor in their record.",
        ["review record"], basis="PC 7.4.12/2023, page 2", status=VERIFIED, review_ids=rids(rows), link=link("desk", tile="environment_note"))]


def _rsa(rv, c) -> str:
    if cert_date(rv, "rsa_report"):
        return f"Report received {cert_date(rv, 'rsa_report')}"
    if cert_date(rv, "rsa_arranged"):
        return f"Arranged on {cert_date(rv, 'rsa_arranged')}"
    return "Not arranged"


def _accepted_high(rv, c) -> Dict[str, int]:
    return {g: sum(1 for o in rv.snap.obs if decided_at(o, 1) == "accept" and gate(o) == g) for g in HIGH}


RO = Desk(
    id="ro", copy_id="B2.3", question="Is this fit to leave my region, and what did the PIU decide?", roles=("ro-ro", "ro-gm"),
    tiles=(
        with_you_tile("Level 2"), due_tile(),
        Tile("referred", "INB-RO-03", "Referred to RO by PIU", "reviews with observations the PD asked you to decide",
             lambda rv, c: any(_referred(o, rv) for o in rv.snap.obs)),
        Tile("environment_note", "INB-RO-04", "Environment note awaited", "reviews where the Joint Advisor (Environment) has not sent a note",
             lambda rv, c: _env_waiting(rv)),
    ),
    columns=(
        Column("INB-RO-05", "forwarded_by", "Forwarded by PIU", _forwarded_by),
        Column("INB-RO-06", "dismissed_by_piu", "Dismissed by PIU", lambda rv, c: sum(1 for o in rv.snap.obs if decided_at(o, 1) == "dismiss")),
        Column("INB-RO-07", "accepted_by_piu", "Accepted by PIU (Critical / Major)", _accepted_high),
        Column("INB-RO-08", "rsa", "RSA", _rsa),
    ),
    insights=(incoming_from_piu, referred_to_ro, dismissed_by_piu, compliance_status, environment_note),
)


def env_open(c: Ctx) -> List[Dict[str, Any]]:
    """Environment-volume observations still to decide, with the Critical and Major among them."""
    obs = select(c.mine, lambda o, rv: "environment" in (o.get("volumes") or []) and code(o) == "to_decide")
    if not obs:
        return []
    high = [o for o in obs if gate(o) in HIGH]
    return [insight(
        "env_open", "Environment observations to decide", len(obs), "observations",
        f"{fmt.plural(len(obs), 'observation')} on forest, wildlife, environment and trees {'is' if len(obs) == 1 else 'are'} to decide; {len(high)} {'is' if len(high) == 1 else 'are'} Critical or Major.",
        "Observations in the environment volume (your scope) with status To decide.", ["review record", "observations"],
        basis="PC 7.4.12/2023, page 2", status=VERIFIED, review_ids=sorted({o["_rid"] for o in obs}),
        observation_ids=[o["id"] for o in obs], link=link("observations", status="to_decide", volume="environment"))]


def note_not_sent(c: Ctx) -> List[Dict[str, Any]]:
    """Reviews with environment observations for which the note to the Regional Officer is not yet sent."""
    rows = [r for r in c.mine if _env_waiting(r)]
    if not rows:
        return []
    return [insight(
        "note_not_sent", "Note to the Regional Officer not sent", len(rows), "reviews",
        f"{fmt.plural(len(rows), 'review')} {'has' if len(rows) == 1 else 'have'} environment observations and no note from you to the Regional Officer.",
        "Reviews with you in which you have not yet put up your environment note.", ["review record"],
        review_ids=rids(rows), link=link("decision"))]


def _note_date(rv, c) -> str:
    ev = events(rv, "put_up", "ro-ja")
    return trail.fmt_ist(ev[-1]["at_utc"], False) if ev else "Not sent"


JA = Desk(
    id="joint_advisor", copy_id="B2.4", question="Are forest, wildlife, tree and environment items complete?", roles=("ro-ja",),
    tiles=(Tile("env_to_decide", "INB-JA-01", "Environment observations to decide",
                "reviews with observations on forest, wildlife, environment and trees to decide",
                lambda rv, c: any("environment" in (o.get("volumes") or []) and code(o) == "to_decide" for o in rv.snap.obs)),),
    columns=(
        Column("INB-JA-02", "volume", "Volume", lambda rv, c: "Environment, forest and trees"),
        Column("INB-JA-03", "note_to_ro", "Note to RO", _note_date),
    ),
    insights=(env_open, note_not_sent),
)
