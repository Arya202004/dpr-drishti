"""Printable A4 artefacts: decision note, decision record, review summary and observation list (COPY_DECK B17).

@module   server.printing
@layer    domain
@stability stable

Each artefact is rendered on the server as one self-contained HTML document with print CSS: the header (PRT-10 ..
PRT-13) says what it is, which review, who printed it and when, and what the filters were; the footer (PRT-15 ..
PRT-17) carries the page count, the standing grading disclaimer with the provisional-basis wording, and the result of
the record check at print time. A page printed alone must stand alone (GIGW 5.1.2), so every source is written out as
text and no link is needed. A note that has not been sent is watermarked (PRT-18).
"""

from __future__ import annotations

import collections
import pathlib
from typing import Any, Dict, List, Optional

import jinja2

from . import fmt, provenance, reviews, roles, severity, trail

ARTEFACTS = {
    "observation-list": {"name": "Observation list", "orientation": "landscape"},
    "decision-note": {"name": "Note for file", "orientation": "portrait"},
    "decision-record": {"name": "Decision record", "orientation": "portrait"},
    "review-summary": {"name": "Review summary", "orientation": "portrait"},
}
SECTIONS = ["What was decided", "By whom and when", "Conditions", "Conditions blocking at the time",
            "Observations by grade and decision", "Certificates on file", "Record check", "Movements (summary)"]
FOOTER = ("Grades are computed by Drishti's draft grading rules, not NHAI policy. Decisions shown are the officers'. "
          "Page numbers are PDF pages.")
PROVISIONAL = "The basis of every grade is provisional."
MOVEMENTS = ("receipt_recorded", "forward", "return_to_level", "return_for_compliance", "put_up", "pull_back", "recommend", "external_outcome",
             "reserved_decision")
_ENV = jinja2.Environment(loader=jinja2.FileSystemLoader(str(pathlib.Path(__file__).parent / "templates")), autoescape=True, trim_blocks=True,
                          lstrip_blocks=True)


class UnknownArtefact(KeyError):
    """The requested artefact is not one of :data:`ARTEFACTS` (HTTP 404)."""


def _sources(o: Dict[str, Any]) -> str:
    labels = [r.get("label") or sourceref_label(r) for r in sorted(o.get("refs") or [], key=lambda r: (r.get("doc_label", ""), r.get("page") or 0))]
    return "; ".join(dict.fromkeys(labels)) or "No source"


def sourceref_label(ref: Dict[str, Any]) -> str:
    """Fallback source text when a ref has no ready label."""
    from . import sourceref

    return sourceref.label_for(ref)["label"]


def _chainage(o: Dict[str, Any]) -> str:
    c = o.get("chainage")
    return (c.get("label") if isinstance(c, dict) else str(c or "")) or "Not stated"


def _decisions(o: Dict[str, Any]) -> str:
    word = {"accept": "Accepted", "dismiss": "Dismissed", "refer": "Referred"}
    out = []
    for lv, d in sorted((o.get("decisions") or {}).items(), key=lambda kv: int(kv[0])):
        who = (d.get("by") or {}).get("role_title", "")
        out.append(f"Level {lv}: {word.get(d['what'], d['what'])}" + (f" by {who}" if who else "") + f" on {d['at']}")
    return "; ".join(out) or "No decision yet"


def _filters(args: Dict[str, str]) -> str:
    parts = []
    if args.get("grade"):
        parts.append("grade " + ", ".join(g for g in args["grade"].split(",") if g in severity.GRADES))
    if args.get("status"):
        parts.append("status " + args["status"].replace("_", " "))
    return "; ".join(parts) or "none"


def _who_line(actor: reviews.Actor) -> str:
    """"Name, designation, office" without repeating the office when the designation already ends with it ("Project Director, PIU")."""
    des, off = actor.role.get("designation", ""), actor.role.get("office", "")
    parts = [actor.name, des] + ([off] if off and not des.endswith(off) else [])
    return ", ".join(p for p in parts if p)


def _check(rc: Dict[str, Any]) -> str:
    when = rc.get("checked_at", "")
    if rc.get("ok"):
        return f"Record check: {rc['entries']} entries, none altered, {when}"
    return f"Record check: entry {rc.get('broken_at')} does not match its fingerprint, {when}"


def _certs(run: Dict[str, Any]) -> List[Dict[str, str]]:
    out = []
    for kind, c in (reviews.wf_of(run).get("certificates") or {}).items():
        meta = roles.CERTIFICATES.get(kind, {})
        out.append({"label": meta.get("label", kind), "on": trail.fmt_ist(c.get("at_utc", ""), False), "by": (c.get("by") or {}).get("role_title", "")})
    return out


def _table(obs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    cols = ("accepted", "dismissed", "referred", "issued", "to_decide")
    rows = []
    for g in severity.GRADES:
        c = collections.Counter(o["status"]["code"] for o in obs if o["grade"]["display"] == g)
        rows.append({"grade": g, "total": sum(c.values()), **{k: c[k] for k in cols}})
    return rows


def _movements(run: Dict[str, Any]) -> List[str]:
    return [trail.sentence(e) for e in trail.events(run) if e["what"] in MOVEMENTS]


def build(run: Dict[str, Any], actor: reviews.Actor, artefact: str, args: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """The data of one printout (what the template shows).

    Raises:
        UnknownArtefact: when ``artefact`` is not printable.
    """
    if artefact not in ARTEFACTS:
        raise UnknownArtefact(artefact)
    args = args or {}
    v = reviews.adapt(run)
    obs = reviews.observations(run)
    total = len(obs)
    if artefact == "observation-list":
        grades = [g for g in args.get("grade", "").split(",") if g in severity.GRADES]
        obs = [o for o in obs if (not grades or o["grade"]["display"] in grades) and (not args.get("status") or o["status"]["code"] == args["status"])]
    rc = trail.verify(run)
    ext = next((f for f in (v.get("facts") or []) if f.get("key") == "design_extent"), None)
    prj = v.get("project") or {}
    stage = f"{v.get('stage_label', '')} {v.get('revision', '')}".strip()
    base_title = str(v.get("title", run["id"]))
    title = base_title if not stage or stage in base_title else f"{base_title} - {stage}"  # the title often already ends with the stage
    now = trail.iso_utc(trail.now_utc())
    sub = run.get("submission") or {}
    wf = reviews.wf_of(run)
    note = _note(run, actor)
    ctx: Dict[str, Any] = {
        "artefact": artefact, "name": ARTEFACTS[artefact]["name"], "orientation": ARTEFACTS[artefact]["orientation"],
        "line2": title + (f" - {ext['value']}" if ext else ""),
        "line3": f"Printed by {_who_line(actor)} on {trail.fmt_ist(now)}. "
                 f"e-Office file: {sub.get('efile_no') or 'not entered'}.",
        "line4": f"Filters: {_filters(args)}. Rows: {len(obs)} of {total}." if artefact == "observation-list" else "",
        "footer": FOOTER + " " + PROVISIONAL + " " + provenance.short(v) + (" " + DEMO_NOTE if any((e.get("extra") or {}).get("demonstration") for e in trail.events(run)) else ""), "check": _check(rc), "watermark": "DRAFT - NOT SENT" if artefact == "decision-note" and note["draft"] else "",
        "rows": [{"no": o["number"], "grade": o["grade"]["display"] + (" (provisional)" if o["grade"]["provisional"] else ""), "title": o["title"],
                  "chainage": _chainage(o), "sources": _sources(o), "decisions": _decisions(o), "remark": f"{o['remarks']} remark(s) in the record" if o["remarks"] else "-"}
                 for o in obs] if artefact == "observation-list" else [],
        "note": note,
    }
    if artefact in ("decision-record", "review-summary"):
        ctx["table"] = _table(obs)
        ctx["total"] = total
    if artefact == "review-summary":
        ctx["facts"] = [{"label": f["label"], "value": f"{f['value']} {f.get('unit', '')}".strip(), "source": "; ".join(dict.fromkeys(r.get("label") or sourceref_label(r) for r in f.get("refs", []))) or "Derived"}
                        for f in v.get("facts") or []]
        ctx["coverage"] = {"documents": [d["name"] for d in v.get("documents") or []], "checked_and_ok": len(v.get("checked_and_ok") or []),
                           "not_checked": [n.get("text") or n.get("title") or n.get("what") or str(n) for n in v.get("not_checked") or []]}
        ctx["position"] = {"level": roles.LEVELS[wf["level"]]["label"], "project": prj.get("nh", "")}
    if artefact == "decision-record":
        recs = [e for e in trail.events(run) if e["what"] in ("recommend", "forward", "external_outcome", "reserved_decision")]
        last = recs[-1] if recs else None
        conds = [c for e in trail.events(run) if e["what"] in ("recommend", "condition_added") for c in ((e.get("extra") or {}).get("conditions") or [])]
        ctx["sections"] = SECTIONS
        ctx["decided"] = trail.sentence(last) if last else "No decision is recorded yet."
        ctx["conditions"] = conds
        ctx["blocking"] = [c for c in conds if not (c.get("cleared") if isinstance(c, dict) else False)]
        ctx["certificates"] = _certs(run)
        ctx["movements"] = _movements(run)
        ctx["rc"] = rc
        ctx["who_when"] = [trail.sentence(e) for e in recs][-3:]
    return ctx


def _note(run: Dict[str, Any], actor: reviews.Actor) -> Dict[str, Any]:
    sent = [e for e in trail.events(run) if (e.get("extra") or {}).get("note")]
    if sent:
        e = sent[-1]
        return {"text": e["extra"]["note"], "draft": False, "meta": trail.sentence(e)}
    d = (run.get("drafts") or {}).get(f"{actor.key}:{actor.role_id}") or {}
    return {"text": d.get("text", ""), "draft": True, "meta": "Draft note, not yet sent." if d.get("text") else "No note has been written yet."}


#: Added to the footer of every printout of a review whose record holds demonstration events (movements made up to place a sample at a level).
DEMO_NOTE = "This record contains demonstration events, marked as such."


def render(run: Dict[str, Any], actor: reviews.Actor, artefact: str, args: Optional[Dict[str, str]] = None) -> str:
    """The artefact as a complete HTML document (A4, print CSS)."""
    return _ENV.get_template("print.html").render(**build(run, actor, artefact, args), plural=fmt.plural)
