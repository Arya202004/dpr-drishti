"""Level 1 desks: Project Director (B2.1) and PIU Technical Officer (B2.2).

@module   server.desks.piu
@layer    domain
@stability stable

COPY_DECK rows INB-PD-01 .. INB-PD-09 and INB-PTO-01 .. INB-PTO-05. Windows are the 30 / 7 day review windows of RFP
2017 page 125 (:data:`server.roles.REVIEW_WINDOWS`); certificates are those of :data:`server.roles.CERTIFICATES`.
"""

from __future__ import annotations

from typing import Any, Dict, List

from .. import fmt, roles
from .base import COMPUTED, VERIFIED, Column, Ctx, Desk, Tile, insight
from .common import certs, code, critical_tile, due_tile, events, gate, link, rids, select, title, window_sentence, with_you_tile

PD_CERTS = ("test_check_5pct", "inspection_report")


def critical_undecided(c: Ctx) -> List[Dict[str, Any]]:
    """Critical observations with no decision in the reviews with the Project Director (they block forwarding)."""
    obs = select(c.mine, lambda o, rv: gate(o) == "Critical" and code(o) == "to_decide")
    if not obs:
        return []
    n_rev = len({o["_rid"] for o in obs})
    return [insight(
        "critical_undecided", "Critical observations without a decision", len(obs), "observations",
        f"{fmt.plural(len(obs), 'Critical observation')} in {fmt.plural(n_rev, 'review')} {'has' if len(obs) == 1 else 'have'} no decision; "
        "forwarding is blocked until each one has one.",
        "Observations whose grade for gating is Critical and whose status at your level is To decide.",
        ["review record", "observations"], review_ids=sorted({o["_rid"] for o in obs}),
        observation_ids=[o["id"] for o in obs], link=link("observations", status="to_decide", grade="Critical"))]


def window_left(c: Ctx) -> List[Dict[str, Any]]:
    """Days left of the review window of the review closest to its due date (30 days for a draft DPR, 7 for a final)."""
    rows = [r for r in c.mine if r.row["days_left"] is not None]
    if not rows:
        return []
    r = min(rows, key=lambda x: x.row["days_left"])
    left = r.row["days_left"]
    return [insight(
        "window_left", "Days left in the review window", left, "days",
        f"{title(r)}: {window_sentence(r)}. The window is {r.row['window_days']} days from receipt.",
        "Days from today to the due date: receipt date plus the window of the stage (draft or final), counting the receipt day as day 1.",
        ["review record", "movement record"], basis=r.row["window_basis"], status=VERIFIED, review_ids=[r.snap.rid],
        link=link("overview", review=r.snap.rid))]


def certificates_missing(c: Ctx) -> List[Dict[str, Any]]:
    """Certificates the Project Director must record before forwarding (5% test check, inspection report)."""
    missing = [(r, k) for r in c.mine for k in PD_CERTS if k not in certs(r)]
    if not missing:
        return []
    labels = sorted({roles.CERTIFICATES[k]["label"] for _r, k in missing})
    return [insight(
        "certificates_missing", "Certificates not yet recorded", len(missing), "certificates",
        f"{fmt.plural(len(missing), 'certificate')} not recorded in {fmt.plural(len({r.snap.rid for r, _ in missing}), 'review')}: "
        + "; ".join(labels) + ".",
        "For each review with you, the 5% test-check certificate and the inspection report that are not in its record.",
        ["review record"], basis="RFP 2017, page 199; PC 18.55/2020, page 2", status=VERIFIED,
        review_ids=sorted({r.snap.rid for r, _ in missing}), link=link("decision"))]


def proposals_waiting(c: Ctx) -> List[Dict[str, Any]]:
    """Observations on which a PIU Technical Officer has proposed a decision that the Project Director has not confirmed."""
    obs = select(c.mine, lambda o, rv: code(o) == "to_decide" and (o["status"].get("proposal") or {}))
    if not obs:
        return []
    return [insight(
        "proposals_waiting", "Proposals waiting for your confirmation", len(obs), "observations",
        f"{fmt.plural(len(obs), 'observation')} {'has' if len(obs) == 1 else 'have'} a proposal from a PIU officer that you have not confirmed.",
        "Observations at your level with status To decide and a proposed decision or grade from the PIU Technical Officer.",
        ["review record"], status=COMPUTED, review_ids=sorted({o["_rid"] for o in obs}),
        observation_ids=[o["id"] for o in obs], link=link("observations", status="to_decide", proposed=1))]


def compliance_received(c: Ctx) -> List[Dict[str, Any]]:
    """Reviews where the consultant's revised documents were recorded and still need the re-check."""
    rv = [r for r in c.mine if events(r, "document_replaced")]
    if not rv:
        return []
    return [insight(
        "compliance_received", "Revised documents to re-check", len(rv), "reviews",
        f"{fmt.plural(len(rv), 'review')} came back from the consultant with revised documents; re-check them before forwarding.",
        "Reviews with you whose record holds a receipt of revised documents.", ["review record"],
        basis="RFP 2017, page 125", status=VERIFIED, review_ids=rids(rv), link=link("history", event="document_replaced"))]


PD = Desk(
    id="pd", copy_id="B2.1", question="Which submission must I accept or return, and by which date?", roles=("piu-pd",),
    primary_action={"id": "record_receipt", "label": "Record receipt of a submission", "path": "/reviews/new"},
    tiles=(
        with_you_tile("Level 1"), due_tile(), critical_tile(),
        Tile("compliance_received", "INB-PD-04", "Compliance received", "revised documents from the consultant, to re-check",
             lambda rv, c: bool(events(rv, "document_replaced"))),
        Tile("put_up_by_piu", "INB-PD-05", "Put up by PIU officers", "reviews with proposals waiting for your confirmation",
             lambda rv, c: any(code(o) == "to_decide" and o["status"].get("proposal") for o in rv.snap.obs)),
    ),
    columns=(
        Column("INB-PD-06", "to_decide", "Observations to decide", lambda rv, c: {"to_decide": rv.row["to_decide"], "total": rv.row["observations"]}),
        Column("INB-PD-07", "critical_to_decide", "Critical to decide", lambda rv, c: rv.row["critical_to_decide"]),
        Column("INB-PD-08", "certificates", "Certificates",
               lambda rv, c: {"n": sum(1 for k in PD_CERTS if k in certs(rv)), "of": len(PD_CERTS)}),
    ),
    insights=(critical_undecided, window_left, certificates_missing, proposals_waiting, compliance_received),
)


def pd_window(c: Ctx) -> List[Dict[str, Any]]:
    """Days left of the Project Director's window on the review marked to the PIU Technical Officer."""
    return window_left(c)


def my_proposals(c: Ctx) -> List[Dict[str, Any]]:
    """Observations the PIU Technical Officers have proposed on, and those still without a proposal."""
    rows = c.mine
    prop = select(rows, lambda o, rv: code(o) == "to_decide" and (o["status"].get("proposal") or {}))
    todo = select(rows, lambda o, rv: code(o) == "to_decide" and not o["status"].get("proposal"))
    if not (prop or todo):
        return []
    return [insight(
        "my_proposals", "Observations with a proposal", len(prop), "observations",
        f"{len(prop)} of {len(prop) + len(todo)} undecided observations have a proposal; {len(todo)} still need one before you put the review up.",
        "Undecided observations in the reviews marked to you, with and without a proposed decision or grade.",
        ["review record", "observations"], review_ids=rids(rows), observation_ids=[o["id"] for o in todo],
        link=link("observations", status="to_decide", proposed=0))]


def chainage_range(c: Ctx) -> List[Dict[str, Any]]:
    """The design chainage range of each review marked to the officer (the stretch to work through)."""
    rows = [r for r in c.mine if r.snap.extent]
    if not rows:
        return []
    r = rows[0]
    return [insight(
        "chainage_range", "Design chainage range", r.snap.extent, "",
        f"{title(r)}: {r.snap.extent} (design chainage).", "Design chainage range stated in the submission (a SourceRef opens the page).",
        ["extracted fact"], review_ids=[r.snap.rid], link=link("corridor", review=r.snap.rid))]


PTO = Desk(
    id="piu_officer", copy_id="B2.2", question="What must I check before the Project Director sees this?", roles=("piu-to",),
    tiles=(
        Tile("with_you", "INB-PTO-02", "Marked to you", "reviews the PD has marked to you", lambda rv, c: True),
        due_tile(),
    ),
    columns=(
        Column("INB-PTO-04", "your_proposals", "Your proposals",
               lambda rv, c: sum(1 for o in rv.snap.obs if o["status"].get("proposal"))),
        Column("INB-PTO-05", "chainage_range", "Chainage range", lambda rv, c: rv.snap.extent),
    ),
    insights=(pd_window, my_proposals, chainage_range),
)
