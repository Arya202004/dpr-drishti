"""Level 3 desks: DPR Cell domain expert (B2.5), DPR Cell lead and Principal DPR Expert (B2.6), Technical Division (B2.7).

@module   server.desks.hq
@layer    domain
@stability stable

COPY_DECK rows INB-DE-01 .. INB-DE-03, INB-PDE-01 .. INB-PDE-04 and INB-TD-01 .. INB-TD-04. The volume-to-expert map and
the cost-band authority are Drishti's interpretation and are served with status ``interpreted``.
"""

from __future__ import annotations

import collections
from typing import Any, Dict, List

from .. import fmt, roles, trail
from ..reviews import DIFF_STATES
from . import domains
from .base import COMPUTED, INTERPRETED, VERIFIED, Column, Ctx, Desk, Tile, insight
from .common import HIGH, cert_date, certs, code, decided_at, events, gate, link, rids, select, title, with_you_tile

TD_CERTS = ("pde_certification", "peer_review_report", "rsa_incorporated", "site_inspection_committee")


def _in_domain(o, rv, c: Ctx) -> bool:
    return c.domain in rv.snap.domains_of.get(o["id"], [])


def domain_open(c: Ctx) -> List[Dict[str, Any]]:
    """Observations that cite the expert's domain documents and are still open, by grade."""
    obs = select(c.mine, lambda o, rv: _in_domain(o, rv, c) and code(o) in ("to_decide", "accepted", "referred"))
    if not obs:
        return []
    by = collections.Counter(gate(o) for o in obs)
    label = domains.DOMAINS[c.domain]["label"]
    return [insight(
        "domain_open", f"Open in {label}", len(obs), "observations",
        f"{fmt.plural(len(obs), 'observation')} citing {label.lower()} documents {'is' if len(obs) == 1 else 'are'} open: "
        + ", ".join(f"{by[g]} {g}" for g in ("Critical", "Major", "Minor", "Advisory") if by[g]) + ".",
        "Observations that cite a document of this domain and are To decide, Accepted or Referred. Volume-to-expert map: Drishti's interpretation.",
        ["review record", "observations", "documents"], basis="ROLES_AND_TRAIL R8", status=INTERPRETED,
        review_ids=sorted({o["_rid"] for o in obs}), observation_ids=[o["id"] for o in obs],
        link=link("observations", domain=c.domain))]


def domain_disagreements(c: Ctx) -> List[Dict[str, Any]]:
    """Places in the expert's domain where the documents disagree: cross-document observations and register differences."""
    obs = select(c.mine, lambda o, rv: _in_domain(o, rv, c) and o.get("category") == "Cross-document")
    struct = 0
    if c.domain == "structures":
        struct = sum(n for rv in c.mine for k, n in rv.snap.structure_states.items() if k in DIFF_STATES)  # the one definition of "differ"
    if not (obs or struct):
        return []
    bits = []
    if obs:
        bits.append(fmt.plural(len(obs), "cross-document observation"))
    if struct:
        bits.append(f"{fmt.plural(struct, 'structure')} on which the documents differ")
    return [insight(
        "domain_disagreements", "Documents disagree in your domain", len(obs) + struct, "points",
        "Your domain has " + " and ".join(bits) + ".",
        "Observations of category Cross-document citing this domain's documents, plus (structures) Register rows whose agreement state is not 'All sources agree'.",
        ["review record", "register"], status=INTERPRETED, review_ids=sorted({o["_rid"] for o in obs}),
        observation_ids=[o["id"] for o in obs], link=link("register", differs=1) if struct else link("observations", domain=c.domain, category="Cross-document"))]


def cross_review_patterns(c: Ctx) -> List[Dict[str, Any]]:
    """Checks that raised observations in two or more reviews with the expert (a pattern in the consultant's work)."""
    seen: Dict[str, set] = collections.defaultdict(set)
    for rv in c.every:
        for o in rv.snap.obs:
            if o.get("check") and (not c.domain or c.domain in rv.snap.domains_of.get(o["id"], [])):
                seen[o["check"]].add(rv.snap.rid)
    pats = {k: v for k, v in seen.items() if len(v) >= 2}
    if not pats:
        return []
    top = max(pats, key=lambda k: len(pats[k]))
    return [insight(
        "cross_review_patterns", "Checks raised in more than one review", len(pats), "checks",
        f"{fmt.plural(len(pats), 'check')} raised observations in two or more reviews; the most frequent, {top}, appears in {len(pats[top])} reviews.",
        "Rule-based checks that produced at least one observation in each of two or more reviews you can open.",
        ["observations of every review you can open"], review_ids=sorted(set().union(*pats.values())), link=link("desk", view="all"))]


def _changed_since_remark(rv, c: Ctx) -> bool:
    mine = [e for e in rv.snap.events if e["what"] == "comment" and e["role_id"] == c.actor.role_id]
    last = mine[-1]["seq"] if mine else 0
    return any(e["what"] == "document_replaced" and e["seq"] > last for e in rv.snap.events)


def _volume_status(rv, c: Ctx) -> str:
    ev = events(rv, "put_up", c.actor.role_id)
    return f"Marked complete on {trail.fmt_ist(ev[-1]['at_utc'], False)}" if ev else "In review"


DE = Desk(
    id="domain_expert", copy_id="B2.5", question="What is open in my volume, and what changed since my last remark?", roles=("hq-de",),
    tiles=(
        with_you_tile("Level 3"),
        Tile("open_in_volume", "INB-DE-01", "Open in my volume", "reviews with observations citing documents of your domain, still open",
             lambda rv, c: any(_in_domain(o, rv, c) and code(o) in ("to_decide", "accepted", "referred") for o in rv.snap.obs)),
        Tile("changed", "INB-DE-02", "Changed since my last remark", "reviews whose source documents were replaced after your last remark",
             _changed_since_remark),
    ),
    columns=(Column("INB-DE-03", "volume_status", "Volume status", _volume_status),),
    insights=(domain_open, domain_disagreements, cross_review_patterns),
)


def open_high_accepted(c: Ctx) -> List[Dict[str, Any]]:
    """Critical and Major observations accepted at an earlier level and not complied (they stand against certification)."""
    obs = select(c.mine, lambda o, rv: gate(o) in HIGH and code(o) == "accepted")
    if not obs:
        return []
    cr = sum(1 for o in obs if gate(o) == "Critical")
    return [insight(
        "open_high_accepted", "Accepted and not complied", len(obs), "observations",
        f"{cr} Critical and {len(obs) - cr} Major observations are accepted and not yet complied; they stand against certification.",
        "Observations graded Critical or Major whose status at the review's level is Accepted (not issued to the consultant).",
        ["review record"], review_ids=sorted({o["_rid"] for o in obs}), observation_ids=[o["id"] for o in obs],
        link=link("observations", status="accepted", grade="Critical,Major"))]


def certification_state(c: Ctx) -> List[Dict[str, Any]]:
    """Whether the Principal DPR Expert certification and the RSA incorporation are on file for the reviews with the officer."""
    rows = c.mine
    if not rows:
        return []
    miss = [r for r in rows if "pde_certification" not in certs(r)]
    rsa = [r for r in rows if "rsa_incorporated" not in certs(r)]
    if not (miss or rsa):
        return []
    return [insight(
        "certification_state", "Certificates not yet on file", len(miss) + len(rsa), "certificates",
        f"Principal DPR Expert certification is not recorded in {fmt.plural(len(miss), 'review')}; RSA incorporation is not recorded in {fmt.plural(len(rsa), 'review')}.",
        "Certificates of the reviews with you that are missing from their record.", ["review record"],
        basis="PC 11.63/2024, page 2; PC 12.26/2022, page 3", status=VERIFIED, review_ids=rids(miss + rsa), link=link("decision"))]


def expert_volumes(c: Ctx) -> List[Dict[str, Any]]:
    """Domain experts' put-ups recorded on the reviews with the officer, against the five domains of the map."""
    rows = c.mine
    n = sum(len(events(r, "put_up", "hq-de")) for r in rows)
    if not n:
        return []
    return [insight(
        "expert_volumes", "Expert volumes marked complete", n, "volumes",
        f"{n} expert {'volume is' if n == 1 else 'volumes are'} marked complete in the reviews with you (the domain map has {len(domains.DOMAINS)} domains).",
        "Put-ups by Domain Experts recorded on reviews with you. Volume-to-expert map: Drishti's interpretation.", ["review record"],
        basis="ROLES_AND_TRAIL R8", status=INTERPRETED, review_ids=rids(rows), link=link("history", event="put_up"))]


DPRCELL = Desk(
    id="dpr_cell", copy_id="B2.6", question="Is the DPR suitable for adoption, and which volumes are still open?", roles=("hq-pde", "hq-dprcell"),
    tiles=(with_you_tile("Level 3"),),
    columns=(
        Column("INB-PDE-02", "open_critical_major", "Open Critical / Major",
               lambda rv, c: {g: sum(1 for o in rv.snap.obs if gate(o) == g and code(o) == "accepted") for g in HIGH}),
        Column("INB-PDE-03", "rsa_incorporated", "RSA incorporated",
               lambda rv, c: f"Yes - certified by consultant on {cert_date(rv, 'rsa_incorporated')}" if cert_date(rv, "rsa_incorporated") else "Not recorded"),
        Column("INB-PDE-04", "certification", "Certification",
               lambda rv, c: f"Recorded {cert_date(rv, 'pde_certification')}" if cert_date(rv, "pde_certification") else "Not recorded"),
    ),
    insights=(open_high_accepted, certification_state, expert_volumes, domain_disagreements),
)


def appraisal_authority(c: Ctx) -> List[Dict[str, Any]]:
    """Which technical-appraisal authority applies to the civil cost of each review with the officer (interpreted)."""
    out = []
    for r in c.mine:
        a = roles.appraisal_authority(r.snap.civil_cost_cr)
        if a:
            out.append(insight(
                "appraisal_authority", "Technical appraisal by", a["authority"], "",
                f"{title(r)}: civil cost {fmt.crore(r.snap.civil_cost_cr)}. {a['text']}: {a['authority']}.",
                "The band of the civil construction cost found in the submission. PC 18.21/2017 page 1; Drishti found no later circular, so the reading is interpreted.",
                ["extracted fact: civil cost"], basis=a["basis"], status=INTERPRETED, review_ids=[r.snap.rid], link=link("overview", review=r.snap.rid)))
    return out


def checklist_certifiable(c: Ctx) -> List[Dict[str, Any]]:
    """Certificates still missing before the technical appraisal note can be put up (four on file are needed)."""
    rows = c.mine
    miss = [(r, k) for r in rows for k in TD_CERTS if k not in certs(r)]
    if not miss:
        return []
    return [insight(
        "certificates_missing", "Certificates not yet on file", len(miss), "certificates",
        f"{fmt.plural(len(miss), 'certificate')} still missing across {fmt.plural(len({r.snap.rid for r, _ in miss}), 'review')}: "
        + "; ".join(sorted({roles.CERTIFICATES[k]['label'] for _r, k in miss})) + ".",
        "Of the four certificates the appraisal needs, those not in the record of the reviews with you.", ["review record"],
        basis="PC 11.63/2024, page 2", status=VERIFIED, review_ids=sorted({r.snap.rid for r, _ in miss}), link=link("decision"))]


def materiality(c: Ctx) -> List[Dict[str, Any]]:
    """The materiality level (1 percent of civil cost) the grades of each review were judged against."""
    return [insight(
        "materiality", "Materiality level", round(r.snap.civil_cost_cr / 100, 2), "Rs crore",
        f"{title(r)}: money is judged small or large against {fmt.crore(r.snap.civil_cost_cr / 100)} (1% of the {fmt.crore(r.snap.civil_cost_cr)} civil cost).",
        "1 percent of the civil construction cost found in the submission (Drishti's draft grading rules).", ["extracted fact: civil cost"],
        basis="SEVERITY_FRAMEWORK 2.3", status=INTERPRETED, review_ids=[r.snap.rid]) for r in c.mine if r.snap.civil_cost_cr]


def _civil_cost(rv, c) -> Any:
    return {"cr": rv.snap.civil_cost_cr, "text": fmt.crore(rv.snap.civil_cost_cr), "ref": rv.snap.civil_cost_ref} if rv.snap.civil_cost_cr else None


def _td_by(rv, c) -> Any:
    a = roles.appraisal_authority(rv.snap.civil_cost_cr)
    return {"authority": a["authority"], "hover": a["text"], "basis": a["basis"], "status": "interpreted"} if a else None


TD = Desk(
    id="technical_division", copy_id="B2.7", question="Which technical-appraisal authority applies, and is the checklist certifiable?", roles=("hq-td",),
    tiles=(with_you_tile("Level 3"),),
    columns=(
        Column("INB-TD-02", "civil_cost", "Civil construction cost", _civil_cost),
        Column("INB-TD-03", "appraisal_by", "Technical appraisal by", _td_by),
        Column("INB-TD-04", "certificates", "Certificates on file", lambda rv, c: {"n": sum(1 for k in TD_CERTS if k in certs(rv)), "of": len(TD_CERTS)}),
    ),
    insights=(appraisal_authority, checklist_certifiable, materiality),
)
