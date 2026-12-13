"""Reviews (v2): one schema for analyst-verified and engine-checked submissions, decisions, movements and inbox.

@module   server.reviews
@layer    domain
@stability stable

A *review* (GLO-01) is a stored run. Two kinds exist:

* ``schema == "v2"`` - the NH-753B showcase imported from FINAL_ANALYSIS.json (:mod:`server.showcase.import_analysis`)
  and every owned copy of it;
* engine runs (v1 schema: ``findings`` / ``docs``) produced by uploads. :func:`adapt` maps them into the same v2 view
  at read time: observations with grade / basis / why, refs, and "not checked" kept apart from defects.

State that officers change is **never written onto an observation**. It is derived from the review record
(:mod:`server.trail`): decisions per level, officer grades, proposals, referrals, remarks, certificates and movements.
``run["workflow"]`` is only a cache of where the review is (level, holder, window) and is rewritten with each
movement event.

Public functions used by :mod:`server.api.reviews`:

* :func:`view` / :func:`header` / :func:`observation_view` - read models;
* :func:`decide`, :func:`propose`, :func:`regrade`, :func:`countersign`, :func:`remark`, :func:`raise_observation` -
  observation actions;
* :func:`move`, :func:`record_certificate`, :func:`record_compliance`, :func:`pull_back`, :func:`archive` - review
  actions;
* :func:`checklist` - the "Before you ..." rows of the Decision page (DEC-03 / DEC-04);
* :func:`inbox` - Reviews > Inbox / Sent / Closed / All with filter tiles.
"""

from __future__ import annotations

import datetime as _dt
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from . import dataset, fmt, grading, provenance, roles, severity, sourceref, trail
from .roles import PermissionDenied

#: Engine checks that report coverage (pages that could not be read), not defects (SEVERITY_FRAMEWORK 2.7).
COVERAGE_CHECKS = {"visual.unreadable", "schedule.unreadable"}

STATUS_LABELS = {
    "to_decide": "To decide",
    "accepted": "Accepted",
    "dismissed": "Dismissed",
    "referred": "Referred to {level}",
    "issued": "Issued to consultant",
}


class ReviewError(ValueError):
    """A rule refused the request (HTTP 400). ``code`` is machine readable; ``blockers`` lists checklist rows."""

    def __init__(self, message: str, code: str = "rule_violation", blockers: Optional[List[Dict[str, Any]]] = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.blockers = blockers or []


@dataclass
class Actor:
    """Who is acting: role (for an evaluator the "Act as" role), display name and ownership key."""

    role_id: str
    name: str
    key: Optional[str] = None
    evaluator: bool = False
    officer: Dict[str, Any] = field(default_factory=dict)

    @property
    def role(self) -> Dict[str, Any]:
        """The role record of the acting role."""
        return roles.get(self.role_id) or {}

    @property
    def level(self) -> Optional[int]:
        """The approval level of the acting role."""
        return self.role.get("level")

    def who(self) -> Dict[str, Any]:
        """The ``who`` block of a trail event."""
        w = trail.who_of({"id": self.role_id, "evaluator": self.evaluator}, self.name, self.key)
        if self.evaluator:
            # attribute to the role the evaluator is acting as, with its level (not the word "Evaluator")
            lv = self.level
            w["name"] = f"{self.role.get('title', 'Evaluator')}" + (f", Level {lv}" if lv else "")
        return w


# --------------------------------------------------------------------------------------------------- schema


def is_v2(run: Dict[str, Any]) -> bool:
    """True for reviews stored in the v2 schema (showcase import and its copies)."""
    return run.get("schema") == "v2"


#: Agreement states that are differences between documents. The ONE definition: the Overview, the Corridor and the Register all read the
#: count made from it (``counts()["structures_differ"]``); ``ui/src/features/corridor/model.js`` DIFF_STATES must list the same (tested).
DIFF_STATES = ("CH_DIFFERS", "TYPE_DIFFERS", "ONE_SOURCE", "SIZE_DIFFERS", "PARTIAL")


def adapt(run: Dict[str, Any]) -> Dict[str, Any]:
    """Return the v2 view of a run (a v2 run unchanged; an engine run mapped, without modifying the stored run).

    Engine mapping: each finding becomes an observation with ``grade.system`` = engine severity and ``grade.basis``
    = "Rule-based check" plus the engine's ``severity_reason`` as ``why``; each evidence item with a document id
    becomes a ref; findings of coverage checks become ``not_checked`` rows; model wording, when present, is kept in
    ``ai_wording`` and labelled (TON-15).
    """
    if is_v2(run):
        return run
    docs = []
    for d in list(run.get("docs", [])) + list(run.get("support", [])):
        docs.append(
            {
                "id": d["id"],
                "label": (d.get("category") or "dpr").upper() if d.get("category") in ("dpr", "boq") else d.get("name", "")[:24],
                "name": d.get("name", ""),
                "category": d.get("category", "dpr"),
                "kind": d.get("kind") or "pdf",
                "pages": d.get("npages"),
                "source": "upload",
            }
        )
    by_id = {d["id"]: d for d in docs}
    by_name = {d["name"]: d for d in docs}
    ref_index: Dict[str, Dict[str, Any]] = {}
    observations, not_checked = [], []
    for f in run.get("findings", []):
        if f.get("check") in COVERAGE_CHECKS:
            not_checked.append({"id": f"NC-{len(not_checked) + 1:02d}", "text": f.get("title", ""), "from": f.get("check", "")})
            continue
        refs = []
        for e in f.get("evidence", []):
            doc_id = e.get("docid") or (by_name.get(e.get("doc", "")) or {}).get("id")
            if not doc_id:
                continue
            loc = e.get("loc") or {}
            raw = {
                "doc_id": doc_id,
                "page": e.get("page"),
                "bbox": loc.get("box"),
                "page_size": [loc["page_w"], loc["page_h"]] if loc.get("page_w") else None,
                "quote": e.get("quote", ""),
                "quote_verified": e.get("verified"),
                "value": e.get("value"),
            }
            rid = f"r_{len(ref_index) + 1:04d}"
            ref = sourceref.make(raw, by_id, rid)
            ref_index[rid] = ref
            refs.append(ref)
        observations.append(
            {
                "id": f["id"],
                "title": f.get("title", ""),
                "category": f.get("category", ""),
                "kind": f.get("scope", "dpr"),
                "description": f.get("description", ""),
                "grade": {
                    "system": f.get("severity", "Advisory"),
                    "basis": "Rule-based check",
                    "why": f.get("severity_reason", ""),
                    "stage": "Appraisal",
                    **grading.grade_extras(run.get("project") or {}, f),
                },
                "requirement": f.get("requirement") or {},
                "action": f.get("action", ""),
                "legacy_ids": [],
                "refs": refs,
                "evidence_category": "Quote found on the cited page." if f.get("grounded") else "Quote not matched on every cited page.",
                "volumes": [],
                "chainage": None,
                "source": "engine",
                "check": f.get("check"),
                "needs_officer_check": "needs-officer-check" in (f.get("tags") or []),
                "officer_check_reason": _check_reason(f),
                "language_model": bool(f.get("ai_observation")),
                "ai_wording": {"observation": f.get("ai_observation"), "action": f.get("ai_action")} if f.get("ai_observation") else None,
            }
        )
    # a cross-check that crashed is "not checked", with its reason: the reader is told, never left to assume it found nothing
    for n in ((run.get("cross") or {}).get("coverage") or {}).get("not_checked") or []:
        not_checked.append({"id": f"NC-{len(not_checked) + 1:02d}", "text": f"{n.get('check', 'A check')}: {n.get('reason', 'it could not be run')}",
                            "from": "cross_validation"})
    names = [d["name"] for d in docs if d.get("category", "dpr") == "dpr"]
    title = run.get("copy_title") or run.get("title") or (", ".join(names)[:140] or run.get("id", ""))
    return {
        **{k: v for k, v in run.items() if k not in ("findings", "docs", "support")},
        "schema": "engine",
        "title": title,
        "short_title": title,
        "stage": run.get("stage", "DPR"),
        "draft_final": run.get("draft_final", "draft"),
        "stage_label": run.get("stage_label", "Draft DPR"),
        "revision": run.get("revision", "R1"),
        "graded_for": "Appraisal",
        "project": run.get("project") or {},
        "facts": [],
        "documents": docs,
        "observations": observations,
        "checked_and_ok": [],
        "not_checked": not_checked,
        "structures": [],
        "refs": ref_index,
        "method": {
            "kind": "rule-based checks",
            "note": "Observations were raised by Drishti's rule-based checks. Wording marked as drafted by a language "
            "model is labelled where it appears.",
        },
    }


# --------------------------------------------------------------------------------------------------- workflow


def window_days(run: Dict[str, Any]) -> int:
    """Review window for the review's stage (RFP 2017, page 125); 30 days when the stage is unknown."""
    return roles.REVIEW_WINDOWS.get((run.get("stage", "DPR"), run.get("draft_final", "draft")), 30)


def _clock(start: _dt.datetime, days: int, basis: str = roles.WINDOW_BASIS) -> Dict[str, Any]:
    due = start + _dt.timedelta(days=days - 1)
    return {"window_days": days, "started_at": trail.iso_utc(start), "due_at": trail.iso_utc(due), "basis": basis}


def init_workflow(run: Dict[str, Any], received: Optional[_dt.datetime] = None, who: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Create the workflow cache and the "receipt recorded" event of a review that has none.

    For engine runs the level is taken from the legacy approval record so both APIs agree.
    """
    if run.get("workflow"):
        return run["workflow"]
    t = received or trail.now_utc()
    level = int((run.get("approval") or {}).get("current", 0) or 0) + 1
    days = window_days(run)
    run["workflow"] = {
        "level": level,
        "holder_role": roles.LEVEL_HOLDER.get(level, "piu-pd"),
        "status": "with_level",
        "received_utc": trail.iso_utc(t),
        "since_utc": trail.iso_utc(t),
        "clock": _clock(t, days),
        "opened": None,
        "last_move": None,
        "certificates": {},
        "notes": 0,
        "recommendation": None,
        "outcome": None,
        "reserved": False,
        "moved": False,
    }
    v = adapt(run)
    trail.append(
        run,
        "receipt_recorded",
        who or {"role_id": "", "role_title": "DPR Drishti", "name": "Review record", "office": "", "level": None, "evaluator": False, "login": ""},
        after={"documents": len(v["documents"]), "level": level},
        action_text=f"recorded receipt of {v.get('stage_label', 'the submission')} {v.get('revision', '')}: "
        f"{fmt.plural(len(v['documents']), 'document')}".replace("  ", " "),
        clock=run["workflow"]["clock"],
        basis={"circular": "RFP 2017", "clause": "page 125", "status": "VERIFIED"},
        at=t,
    )
    return run["workflow"]


#: Movements that bring a demonstration copy to a level: (role, action) for each hop from level 1 upward.
_DEMO_HOPS = (("piu-pd", "forward"), ("ro-ro", "forward"), ("hq-dprcell", "forward"), ("hq-td", "put_up"))


def stage_demonstration(run: Dict[str, Any], level: int) -> None:
    """Bring a freshly cloned sample to ``level`` with clearly labelled demonstration movements.

    Each hop appends one signed ``forward`` / ``put_up`` event whose ``who`` is the role that would have moved the file,
    named "Demonstration record", with ``extra.demonstration`` set and the words "- demonstration record" in its
    sentence. No decision on any observation is recorded and no count is set: observations stay "To decide" and every
    number is still computed from the data.
    """
    wf = init_workflow(run)
    for role_id, action in _DEMO_HOPS:
        if wf["level"] >= level:
            break
        role = roles.get(role_id) or {}
        table = roles.FORWARD_TO if action == "forward" else roles.PUT_UP_TO
        to_role, to_level = table[role_id]
        prev = {k: wf.get(k) for k in ("level", "holder_role", "status", "since_utc", "clock")}
        now = trail.now_utc()
        wf["notes"] = int(wf.get("notes", 0)) + 1
        wf.update({"level": to_level, "holder_role": to_role, "status": "with_level", "since_utc": trail.iso_utc(now), "opened": None})
        if to_level != prev["level"]:
            wf["clock"] = _clock(now, window_days(run))
            wf["moved"] = True
        who = {"role_id": role_id, "role_title": role.get("title", ""), "name": "Demonstration record", "office": role.get("office", ""),
               "level": role.get("level"), "evaluator": False, "login": ""}
        ev = trail.append(run, action, who, before=prev, after={k: wf.get(k) for k in prev}, to_whom=_to(to_role, to_level),
                          extra={"note_no": wf["notes"], "note": "", "demonstration": True, "not_decided": []}, clock=wf.get("clock"),
                          action_text=("forwarded the review" if action == "forward" else "put up the review") + f" (Note {wf['notes']}) - demonstration record")
        wf["last_move"] = {"seq": ev["seq"], "action": action, "by_key": "", "by_role": role_id, "prev": prev}
    _sync_legacy(run)


#: Record events that carry an officer's judgement of an observation (they travel with the file to the next level).
_JUDGEMENTS = ("accept", "dismiss", "refer", "decision_withdrawn", "grade_change", "countersign")


def carry_decisions(base: Dict[str, Any], view: Dict[str, Any], level: int) -> int:
    """Copy the judgements of the levels below ``level`` from the evaluator's working copy into a per-level view copy.

    The guided route gives each level its own copy of the sample; without this, a decision taken at Level 1 is gone when the
    evaluator looks at Level 2 (the file did not "travel"). Each carried event is re-recorded in the view copy's own signed
    record with its original author, time and reason, plus ``extra.carried_from`` (the base event id) so a repeat call adds
    nothing. Events at ``level`` or above are never carried: the level being viewed starts with its own decisions.

    Returns:
        The number of events added (the caller saves the view copy when it is not 0).
    """
    have = {(e.get("extra") or {}).get("carried_from") for e in trail.events(view)}
    n = 0
    for e in trail.events(base):
        lv = (e.get("who") or {}).get("level")
        origin = (e.get("extra") or {}).get("carried_from") or e["event_id"]  # an event already carried once keeps its first id
        if e.get("what") not in _JUDGEMENTS or origin in have or not lv or lv >= level:
            continue
        have.add(origin)
        trail.append(view, e["what"], e["who"], on=e.get("on"), before=e.get("before"), after=e.get("after"), why=e.get("why"),
                     to_whom=e.get("to_whom"), basis=e.get("basis"), extra={**(e.get("extra") or {}), "carried_from": origin},
                     action_text=e.get("action_text", ""), at=trail.parse_utc(e["at_utc"]))
        n += 1
    return n


def wf_of(run: Dict[str, Any]) -> Dict[str, Any]:
    """The workflow cache for reading: the stored one, or a transient default (no event, nothing written).

    Read paths must never append to the review record; only actions call :func:`init_workflow`.
    """
    if run.get("workflow"):
        return run["workflow"]
    level = int((run.get("approval") or {}).get("current", 0) or 0) + 1
    t = trail.parse_utc(str(run.get("created", "")).replace(" ", "T") + ("Z" if run.get("created") and "Z" not in str(run.get("created")) else "")) or trail.now_utc()
    return {
        "level": level, "holder_role": roles.LEVEL_HOLDER.get(level, "piu-pd"), "status": "with_level",
        "received_utc": trail.iso_utc(t), "since_utc": trail.iso_utc(t), "clock": _clock(t, window_days(run)),
        "opened": None, "last_move": None, "certificates": {}, "notes": 0, "recommendation": None, "outcome": None,
        "reserved": False, "moved": False,
    }


def closed(run: Dict[str, Any]) -> bool:
    """True when no further move is expected (external outcome recorded, archived or legacy workflow closed)."""
    wf = run.get("workflow") or {}
    if run.get("archived") or wf.get("status") == "closed":
        return True
    return (run.get("approval") or {}).get("state") in ("approved", "rejected") and not wf


def level_waived(run: Dict[str, Any], actor: Actor) -> bool:
    """An evaluator acting on their own sample copy may act at any level (EVB-01: the sample is in every inbox)."""
    return bool(actor.evaluator and run.get("sample_copy") and actor.key and run.get("owner_key") == actor.key)


def _check(run: Dict[str, Any], actor: Actor, action: str, obs: Optional[Dict[str, Any]] = None, dry: bool = False) -> None:
    """Permission, level and state gate for ``action``. ``dry`` (used by :func:`permissions`) writes nothing; a real
    action first makes sure the workflow and its receipt event exist, so the receipt is always the first entry."""
    if run.get("showcase") or run.get("pinned"):
        raise PermissionDenied("This is the read-only sample. Sign in as an evaluator to work on your own copy.", "read_only")
    wf = wf_of(run) if dry else init_workflow(run)
    if wf.get("status") == "returned_to_consultant" and action in roles.LEVEL_BOUND:
        raise PermissionDenied("This review is with the consultant for compliance. Record receipt of the revised documents first.", "with_consultant")
    if wf.get("status") == "recommended" and action in roles.LEVEL_BOUND and action != "record_outcome":
        raise PermissionDenied("The committee recommendation is recorded. Only the external outcome can be recorded now.", "recommended")
    roles.check(
        actor.role_id,
        action,
        review_level=wf["level"],
        closed=closed(run),
        level_waived=level_waived(run, actor),
        observation=obs,
    )


# --------------------------------------------------------------------------------------------------- derived state


def _level_of_event(ev: Dict[str, Any]) -> Optional[int]:
    return (ev.get("who") or {}).get("level")


def obs_state(run: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Derive per-observation state from the review record.

    Returns:
        ``{obs_id: {decisions:{level: event}, officer_grade, proposals:[...], remarks:int, issued:bool,
        history:[event ids]}}``.
    """
    st: Dict[str, Dict[str, Any]] = {}
    for ev in trail.events(run):
        on = ev.get("on") or {}
        what = ev.get("what")
        if what == "return_for_compliance":
            for oid in (ev.get("extra") or {}).get("issued", []):
                st.setdefault(oid, _blank())["issued"] = True
            continue
        if on.get("object_type") != "observation":
            continue
        s = st.setdefault(on.get("object_id"), _blank())
        s["history"].append(ev["seq"])
        lv = _level_of_event(ev)
        if what in ("accept", "dismiss", "refer"):
            s["decisions"][lv] = ev
        elif what == "decision_withdrawn":
            s["decisions"].pop(lv, None)
        elif what == "grade_change":
            a = ev.get("after") or {}
            s["officer_grade"] = {
                "grade": a.get("grade"),
                "by": ev.get("who"),
                "level": lv,
                "at": trail.fmt_ist(ev["at_utc"]),
                "at_utc": ev["at_utc"],
                "reason_code": (ev.get("why") or {}).get("reason_code"),
                "reason_label": (ev.get("why") or {}).get("reason_label"),
                "reason_text": (ev.get("why") or {}).get("reason_text"),
                "dimension": (ev.get("why") or {}).get("dimension"),
                "provisional": bool(a.get("provisional")),
                "countersigned": None,
                "seq": ev["seq"],
            }
        elif what == "countersign" and s.get("officer_grade"):
            s["officer_grade"]["countersigned"] = {"by": ev.get("who"), "at": trail.fmt_ist(ev["at_utc"]), "seq": ev["seq"]}
        elif what == "proposed":
            s["proposals"].append({"after": ev.get("after"), "by": ev.get("who"), "at": trail.fmt_ist(ev["at_utc"]), "seq": ev["seq"]})
        elif what == "comment":
            s["remarks"] += 1
    return st


def _blank() -> Dict[str, Any]:
    return {"decisions": {}, "officer_grade": None, "proposals": [], "remarks": 0, "issued": False, "history": []}


def _status(s: Dict[str, Any], level: int) -> Dict[str, Any]:
    """Status of an observation at ``level`` (GLO-40 .. GLO-46)."""
    d = s["decisions"].get(level)
    if s.get("issued"):
        code = "issued"
    elif not d:
        code = "to_decide"
    else:
        code = {"accept": "accepted", "dismiss": "dismissed", "refer": "referred"}[d["what"]]
    label = STATUS_LABELS[code]
    if code == "referred":
        nxt = roles.LEVELS.get(level + 1, {}).get("name", "the next level")
        label = label.format(level=nxt)
    out = {"code": code, "label": label, "level": level}
    if d:
        out.update({"by": d.get("who"), "at": trail.fmt_ist(d["at_utc"]), "why": d.get("why")})
    if s["proposals"] and code == "to_decide":
        p = s["proposals"][-1]
        out["proposal"] = {**p, "label": "Proposed by PIU officer"}
    return out


def _check_reason(f: Dict[str, Any]) -> str:
    """Why an engine finding needs an officer's check: the stored reason, or (older runs) the sentence after "Needs officer check:"."""
    if "needs-officer-check" not in (f.get("tags") or []):
        return ""
    if f.get("weak_reason"):
        return str(f["weak_reason"])
    m = re.search(r"Needs officer check: (.*)$", str(f.get("description", "")), re.S)
    return m.group(1).strip() if m else ""


def observation_view(run: Dict[str, Any], o: Dict[str, Any], s: Optional[Dict[str, Any]], level: int) -> Dict[str, Any]:
    """Observation as served to the interface (list row and detail share this shape)."""
    s = s or _blank()
    return {
        **{k: v for k, v in o.items() if k not in ("grade",)},
        "number": o["id"],
        "provenance": provenance.view(o),
        "grade": severity.grade_view(o, s.get("officer_grade")),
        "status": _status(s, level),
        "decisions": {str(k): {"what": v["what"], "by": v.get("who"), "at": trail.fmt_ist(v["at_utc"]), "why": v.get("why")} for k, v in s["decisions"].items() if k},
        "remarks": s["remarks"],
        "events": len(s["history"]),
    }


def observations(run: Dict[str, Any], level: Optional[int] = None) -> List[Dict[str, Any]]:
    """All observations of a review in the v2 view, with status at ``level`` (default: the review's level)."""
    v = adapt(run)
    wf = wf_of(run)
    lv = level or wf["level"]
    st = obs_state(run)
    extra = [x for x in (run.get("officer_observations") or [])]
    return [observation_view(run, o, st.get(o["id"]), lv) for o in list(v["observations"]) + extra]


def _find_obs(run: Dict[str, Any], oid: str) -> Dict[str, Any]:
    v = adapt(run)
    for o in list(v["observations"]) + list(run.get("officer_observations") or []):
        if o["id"] == oid:
            return o
    raise FileNotFoundError(oid)


# --------------------------------------------------------------------------------------------------- read models


def counts(run: Dict[str, Any], obs: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    """Counts computed from data (never stored): by grade, by status, by category, documents, structures."""
    obs = obs if obs is not None else observations(run)
    v = adapt(run)
    by_status: Dict[str, int] = {}
    by_cat: Dict[str, int] = {}
    for o in obs:
        by_status[o["status"]["code"]] = by_status.get(o["status"]["code"], 0) + 1
        by_cat[o["category"]] = by_cat.get(o["category"], 0) + 1
    to_decide_crit = [o["id"] for o in obs if o["grade"]["gate"] == "Critical" and o["status"]["code"] == "to_decide"]
    states: Dict[str, int] = {}
    for s in v.get("structures") or []:
        k = (s.get("agreement") or {}).get("state", "")
        states[k] = states.get(k, 0) + 1
    return {
        "observations": len(obs),
        "by_grade": severity.counts(obs, "display"),
        "by_system_grade": severity.counts(obs, "system"),
        "by_status": by_status,
        "by_category": by_cat,
        "to_decide": by_status.get("to_decide", 0),
        "decided": len(obs) - by_status.get("to_decide", 0),
        "critical_to_decide": len(to_decide_crit),
        "critical_to_decide_ids": to_decide_crit,
        "documents": len(v.get("documents") or []),
        "structures": len(v.get("structures") or []),
        "structure_states": states,
        "structures_differ": sum(n for k, n in states.items() if k in DIFF_STATES),
        "checked_and_ok": len(v.get("checked_and_ok") or []),
        "not_checked": len(v.get("not_checked") or []),
    }


def _days(a: Optional[str], b: _dt.datetime) -> Optional[int]:
    t = trail.parse_utc(a or "")
    if not t:
        return None
    return (b.date() - t.astimezone(trail.IST).date()).days


def position(run: Dict[str, Any], actor: Optional[Actor] = None) -> Dict[str, Any]:
    """Where the review is and the window used (RHD-03 / RHD-04, FMT-16)."""
    wf = wf_of(run)
    now = trail.now_utc().astimezone(trail.IST)
    clock = wf.get("clock") or {}
    started = clock.get("started_at") or wf.get("since_utc")
    day = (_days(started, now) or 0) + 1
    due_t = trail.parse_utc(clock.get("due_at", ""))
    days_left = (due_t.astimezone(trail.IST).date() - now.date()).days if due_t else None
    holder = roles.get(wf.get("holder_role")) or {}
    lv = roles.LEVELS.get(wf["level"], {})
    with_you = bool(actor and (level_waived(run, actor) or actor.level == wf["level"])) and wf["status"] in ("with_level", "recommended") and not closed(run)
    status = wf["status"]
    if closed(run):
        text = "Closed"
    elif status == "returned_to_consultant":
        text = f"Returned to consultant since {trail.fmt_ist(wf['since_utc'], False)}"
    elif with_you:
        text = f"With you since {trail.fmt_ist(wf['since_utc'], False)}"
    else:
        text = f"With {holder.get('title', 'the next level')} ({lv.get('short', '')}) since {trail.fmt_ist(wf['since_utc'], False)}"
    return {
        "level": wf["level"],
        "level_label": lv.get("label", ""),
        "level_short": lv.get("short", ""),
        "holder_role": wf.get("holder_role"),
        "holder_title": holder.get("title", ""),
        "status": "closed" if closed(run) else status,
        "with_you": with_you,
        "since": trail.fmt_ist(wf["since_utc"], False),
        "since_utc": wf["since_utc"],
        "received": trail.fmt_ist(wf.get("received_utc", ""), False),
        "received_utc": wf.get("received_utc"),
        "day": day,
        "window_days": clock.get("window_days"),
        "window_basis": clock.get("basis", roles.WINDOW_BASIS),
        "due": trail.fmt_ist(clock.get("due_at", ""), False),
        "due_utc": clock.get("due_at"),
        "days_left": days_left,
        "overdue_days": -days_left if days_left is not None and days_left < 0 else 0,
        "text": text,
        "certificates": wf.get("certificates") or {},
        "recommendation": wf.get("recommendation"),
        "outcome": wf.get("outcome"),
        "opened": wf.get("opened"),
        "last_move": wf.get("last_move"),
    }


PRIMARY = {
    "piu-pd": ("forward", "Forward to Regional Office"),
    "piu-to": ("put_up", "Put up to Project Director"),
    "ro-ro": ("forward", "Forward to HQ"),
    "ro-gm": ("forward", "Forward to HQ"),
    "ro-ja": ("put_up", "Put up to Regional Officer"),
    "hq-de": ("put_up", "Mark volume complete"),
    "hq-pde": ("forward", "Forward to Technical Division"),
    "hq-dprcell": ("forward", "Forward to Technical Division"),
    "hq-td": ("put_up", "Put up to PATSC"),
    "ext-prc": ("record_certificate", "Submit peer review report"),
    "ext-rsc": ("record_certificate", "Submit road safety audit report"),
    "l4-member": ("recommend", "Record recommendation"),
    "l4-secy": ("record_outcome", "Record external outcome"),
    "chairman": ("reserved_decision", "Record decision"),
}


def permissions(run: Dict[str, Any], actor: Optional[Actor]) -> Dict[str, Any]:
    """What the caller may do on this review now (drives which buttons exist; the server re-checks on every call)."""
    if not actor:
        return {"actions": [], "read_only": True, "reason": "Sign in to act on a review.", "primary": None}
    allowed, reason = [], ""
    for a in roles.ACTIONS:
        try:
            _check(run, actor, a, dry=True)
            allowed.append(a)
        except PermissionDenied as e:
            if a in ("decide", "forward", "put_up", "recommend") and not reason:
                reason = e.message
    prim = PRIMARY.get(actor.role_id)
    primary = {"action": prim[0], "label": prim[1]} if prim and prim[0] in allowed else None
    return {"actions": allowed, "read_only": not any(a in roles.LEVEL_BOUND for a in allowed), "reason": reason, "primary": primary}


def _extent_m(v: Dict[str, Any]) -> Optional[List[int]]:
    """Design extent of the project in metres ``[from, to]`` (the Overview's corridor ruler), or None."""
    ends = [dataset.chainage_m(x) for x in str(((v.get("project") or {}).get("extent") or {}).get("design", "")).split(" to ")]
    return ends if len(ends) == 2 and None not in ends and ends[1] > ends[0] else None


def header(run: Dict[str, Any], actor: Optional[Actor] = None) -> Dict[str, Any]:
    """Review header and summary (B0.4 + counts) without the long lists."""
    v = adapt(run)
    obs = observations(run)
    facts = v.get("facts") or []
    ext = next((f for f in facts if f["key"] == "design_extent"), None)
    return {
        "id": run["id"],
        "schema": v.get("schema"),
        "title": v.get("title"),
        "short_title": v.get("short_title"),
        "stage": v.get("stage"),
        "stage_label": v.get("stage_label"),
        "revision": v.get("revision"),
        "graded_for": v.get("graded_for", "Appraisal"),
        "project": v.get("project") or {},
        "extent": ext,
        "extent_m": _extent_m(v),
        "method": v.get("method"),
        "showcase": bool(run.get("showcase") or run.get("pinned")),
        "sample_copy": bool(run.get("sample_copy")),
        "archived": bool(run.get("archived")),
        "position": position(run, actor),
        "counts": counts(run, obs),
        "permissions": permissions(run, actor),
        "record_check": trail.verify(run),
    }


def lens_core(run: Dict[str, Any], actor: Optional[Actor], obs: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    """The caller's role lens on this review (:func:`server.lens.review`), recomputed on every request.

    Args:
        run: Stored review.
        actor: The caller (the "act as" role for an evaluator); None for an anonymous reader.
        obs: Observations already computed by the caller of this function (else computed here).
    """
    from . import lens

    bundle = {"observations": obs if obs is not None else observations(run), "permissions": permissions(run, actor), "position": position(run, actor)}
    return lens.review(bundle, actor.role if actor else None)


#: Per-observation fields the Overview reads (counts by grade and decision, the placed pins, the open list of the brief).
OVERVIEW_OBS_KEYS = ("id", "title", "status", "chainage", "decisions")
#: Grade fields the Overview reads.
OVERVIEW_GRADE_KEYS = ("display", "gate", "system", "officer")


def overview_projection(bundle: Dict[str, Any]) -> Dict[str, Any]:
    """The review bundle for the Overview tab: every field of :func:`view`, with ``observations`` reduced to what that tab reads.

    A full bundle is ~420 KB of which ~400 KB are the observations' text and sources. The Overview shows counts by grade and
    decision, the observations placed along the corridor, the open Critical and Major list of the Appraisal brief and, for the
    Critical observations still to decide, their titles with sources. So each observation keeps :data:`OVERVIEW_OBS_KEYS`
    and a reduced grade; only the Critical ones to decide also keep ``refs``. The result is marked ``slim: true``: the
    interface fetches the full bundle when another tab needs it (``GET /api/v2/reviews/<rid>``). ``bundle`` is not changed.
    """
    keep_refs = set((bundle.get("counts") or {}).get("critical_to_decide_ids") or [])
    slim = []
    for o in bundle.get("observations") or []:
        row = {k: o.get(k) for k in OVERVIEW_OBS_KEYS}
        row["grade"] = {k: (o.get("grade") or {}).get(k) for k in OVERVIEW_GRADE_KEYS}
        if o.get("id") in keep_refs:
            row["refs"] = o.get("refs") or []
        slim.append(row)
    return {**bundle, "observations": slim, "slim": True}


def view(run: Dict[str, Any], actor: Optional[Actor] = None) -> Dict[str, Any]:
    """Full review bundle: header plus facts, documents, observations and coverage (register and map are separate)."""
    v = adapt(run)
    h = header(run, actor)
    docs = []
    obs = observations(run)
    in_register: Dict[str, int] = {}
    for st in v.get("structures") or []:
        for src in (st.get("agreement") or {}).get("sources_present") or []:
            in_register["d_" + str(src)] = in_register.get("d_" + str(src), 0) + 1
    for d in v.get("documents") or []:
        n = sum(1 for o in obs if any(r["doc_id"] == d["id"] for r in o.get("refs", [])))
        docs.append(
            {k: val for k, val in d.items() if k not in ("path", "path_relative")}
            | {"observations": n, "structures_read": in_register.get(d["id"], 0)}
        )
    return {
        **h,
        "facts": v.get("facts") or [],
        "documents": docs,
        "observations": obs,
        "checked_and_ok": v.get("checked_and_ok") or [],
        "not_checked": v.get("not_checked") or [],
        "rejected": v.get("rejected") or [],
    }


# --------------------------------------------------------------------------------------------------- observation actions


def _on(o: Dict[str, Any]) -> Dict[str, Any]:
    first = (o.get("refs") or [{}])[0]
    return {"object_type": "observation", "object_id": o["id"], "chainage": o.get("chainage"), "page": first.get("page"), "doc_id": first.get("doc_id")}


def decide(run: Dict[str, Any], actor: Actor, oid: str, action: str, reason_code: str = "", reason_text: str = "") -> Dict[str, Any]:
    """Accept, dismiss, refer or withdraw a decision on one observation at the actor's level.

    Rules: Dismiss needs a reason code and text for every grade (COPY_DECK C2.1); so does accepting a Critical observation. Refer needs a remark (OBD-21).
    The previous decision at the level is kept in the record (``before``), never overwritten.

    Raises:
        PermissionDenied, ReviewError, severity.GradeError, FileNotFoundError.
    """
    if action not in ("accept", "dismiss", "refer", "clear"):
        raise ReviewError("Choose accept, dismiss, refer or clear.", "bad_request")
    o = _find_obs(run, oid)
    _check(run, actor, "refer" if action == "refer" else "decide", o)
    if action == "dismiss":
        severity.validate_dismiss(reason_code, reason_text)
    if action == "accept" and any(x["grade"]["gate"] == "Critical" for x in observations(run) if x["id"] == oid):
        severity.validate_accept(reason_code, reason_text)
    if action == "refer" and len((reason_text or "").strip()) < 5:
        raise ReviewError("Write a remark for the next level (at least 5 characters).", "note_required")
    lv = actor.level or init_workflow(run)["level"]
    s = obs_state(run).get(oid) or _blank()
    prev = s["decisions"].get(actor.level)
    before = {"decision": prev["what"]} if prev else {"decision": None}
    if action == "clear":
        if not prev:
            raise ReviewError("There is no decision to withdraw at your level.", "bad_request")
        return trail.append(run, "decision_withdrawn", actor.who(), on=_on(o), before=before, after={"decision": None},
                            action_text=f"withdrew the decision on")
    words = {"accept": "accepted", "dismiss": "dismissed", "refer": "referred"}
    nxt = roles.LEVELS.get((lv or 1) + 1, {}).get("name", "")
    return trail.append(
        run,
        action,
        actor.who(),
        on=_on(o),
        before=before,
        after={"decision": action, "level": lv},
        why={"reason_code": reason_code, "reason_text": reason_text.strip()} if (reason_code or reason_text) else None,
        action_text=words[action] + (f" to {nxt}" if action == "refer" and nxt else ""),
    )


def propose(run: Dict[str, Any], actor: Actor, oid: str, decision: str = "", grade: str = "", reason_text: str = "") -> Dict[str, Any]:
    """PIU Technical Officer proposes a decision or grade for the Project Director (OBD-50)."""
    o = _find_obs(run, oid)
    _check(run, actor, "propose", o)
    if decision not in ("", "accept", "dismiss") or (grade and grade not in severity.RANK) or not (decision or grade):
        raise ReviewError("Propose accept, dismiss or a grade.", "bad_request")
    what = f"proposed {decision}" if decision else f"proposed grade {grade} on"
    return trail.append(run, "proposed", actor.who(), on=_on(o), after={"decision": decision or None, "grade": grade or None},
                        why={"reason_text": reason_text.strip()} if reason_text else None, action_text=what)


def regrade(run: Dict[str, Any], actor: Actor, oid: str, grade: str, reason_code: str, reason_text: str, dimension: str = "") -> Dict[str, Any]:
    """Record an officer grade (B5.1). The system grade is kept; a down-grade of Critical/Major is provisional."""
    o = _find_obs(run, oid)
    _check(run, actor, "regrade", o)
    s = obs_state(run).get(oid) or _blank()
    current = (s.get("officer_grade") or {}).get("grade") or (o.get("grade") or {}).get("system")
    res = severity.validate_regrade(current, grade, reason_code, reason_text, dimension)
    return trail.append(
        run,
        "grade_change",
        actor.who(),
        on=_on(o),
        before={"grade": current, "system_grade": (o.get("grade") or {}).get("system")},
        after={"grade": grade, "provisional": res["provisional"]},
        why={"reason_code": reason_code, "reason_text": reason_text.strip(), "dimension": dimension},
        action_text=f"changed the grade from {current} to {grade} of",
        extra={"countersignature": "pending" if res["provisional"] else "not required"},
    )


def countersign(run: Dict[str, Any], actor: Actor, oid: str, reason_text: str = "") -> Dict[str, Any]:
    """Countersign a provisional down-grade made at an earlier level (SEVERITY_FRAMEWORK 4.2)."""
    o = _find_obs(run, oid)
    _check(run, actor, "countersign", o)
    og = (obs_state(run).get(oid) or {}).get("officer_grade")
    if not og or not og.get("provisional") or og.get("countersigned"):
        raise ReviewError("There is no provisional grade to countersign on this observation.", "bad_request")
    if not level_waived(run, actor) and (actor.level or 0) <= (og.get("level") or 0):
        raise PermissionDenied("A provisional grade is countersigned by a later level, not by the level that set it.", "wrong_level")
    return trail.append(run, "countersign", actor.who(), on=_on(o), before={"grade": og["grade"], "provisional": True},
                        after={"grade": og["grade"], "provisional": False},
                        why={"reason_text": reason_text.strip()} if reason_text else None,
                        action_text=f"countersigned the grade {og['grade']} of")


def remark(run: Dict[str, Any], actor: Actor, text: str, oid: Optional[str] = None) -> Dict[str, Any]:
    """Add a remark (GLO-11) to an observation or to the review. Remarks cannot be edited or removed."""
    text = (text or "").strip()
    if len(text) < 2:
        raise ReviewError("Write the remark.", "note_required")
    if len(text) > 4000:
        raise ReviewError("A remark can be at most 4,000 characters.", "bad_request")
    o = _find_obs(run, oid) if oid else None
    _check(run, actor, "remark")
    return trail.append(run, "comment", actor.who(), on=_on(o) if o else None, after={"text": text}, action_text="added a remark on" if o else "added a remark")


def raise_observation(run: Dict[str, Any], actor: Actor, body: Dict[str, Any]) -> Dict[str, Any]:
    """Record an officer-raised observation OF-n (OBD-56). It must name its document and page and quote the text."""
    _check(run, actor, "raise_observation")
    v = adapt(run)
    docs = {d["id"]: d for d in v.get("documents") or []}
    title = str(body.get("title", "")).strip()
    doc_id = str(body.get("doc_id", ""))
    quote = str(body.get("quote", "")).strip()
    grade = str(body.get("grade", "Advisory"))
    if not title or doc_id not in docs or not quote:
        raise ReviewError("Write the title, choose the document and page, and quote the text.", "bad_request")
    if grade not in severity.RANK:
        raise ReviewError("Choose Critical, Major, Minor or Advisory.", "bad_grade")
    lst = run.setdefault("officer_observations", [])
    oid = f"OF-{len(lst) + 1}"
    raw = {"doc_id": doc_id, "page": body.get("page"), "locator": body.get("locator") or {}, "quote": quote, "quote_verified": None}
    ref = sourceref.make(raw, docs, f"r_of{len(lst) + 1}")
    ref["evidence_line"] = "Entered by an officer; read the page before deciding."
    obs = {
        "id": oid,
        "title": title[:300],
        "category": str(body.get("category", "Completeness")),
        "kind": "officer",
        "description": str(body.get("requirement", ""))[:2000],
        "grade": {"system": grade, "basis": f"Proposed by {actor.role.get('title', '')}", "why": "", "stage": "Appraisal"},
        "requirement": {"text": str(body.get("requirement", ""))[:2000], "source": "officer"},
        "action": str(body.get("action", ""))[:2000],
        "legacy_ids": [],
        "refs": [ref],
        "volumes": [],
        "chainage": body.get("chainage"),
        "source": "officer",
        "raised_by": actor.who(),
        "language_model": False,
    }
    lst.append(obs)
    trail.append(run, "observation_raised", actor.who(), on=_on(obs), after={"grade": grade, "title": obs["title"]}, action_text="raised observation")
    return obs


# --------------------------------------------------------------------------------------------------- review actions


def checklist(run: Dict[str, Any], actor: Actor, action: str, note: Optional[str] = None) -> List[Dict[str, Any]]:
    """Rows of "Before you {action}" (DEC-03 / DEC-04): ``{id, label, done, reason, blocking, link?}``."""
    obs = observations(run)
    rows: List[Dict[str, Any]] = []
    if action in ("forward", "put_up", "recommend"):
        crit = [o["id"] for o in obs if o["grade"]["gate"] == "Critical" and o["status"]["code"] == "to_decide"]
        rows.append({
            "id": "critical_decided",
            "label": "Every Critical observation has a decision",
            "done": not crit,
            "reason": "" if not crit else f"{fmt.plural(len(crit), 'Critical observation')} {'has' if len(crit) == 1 else 'have'} no decision ({', '.join(crit[:8])}).",
            "blocking": actor.role_id != "piu-to",
            "observations": crit,
        })
        rc = trail.verify(run)
        rows.append({"id": "record_check", "label": "Record check shows no altered entry", "done": rc["ok"],
                     "reason": "" if rc["ok"] else f"Record check failed at entry {rc.get('broken_at')}. Do not forward this review until the Administrator confirms the record.",
                     "blocking": True})
    if action == "forward" and actor.role_id == "piu-pd":
        certs = (wf_of(run).get("certificates") or {})
        for kind in ("test_check_5pct", "inspection_report"):
            c = roles.CERTIFICATES[kind]
            rows.append({"id": f"cert_{kind}", "label": f"{c['label']} recorded ({c['basis']})", "done": kind in certs,
                         "reason": "" if kind in certs else "Not recorded.", "blocking": True, "certificate": kind})
    if action in ("forward", "put_up", "return_to_level", "return_for_compliance"):
        has = bool((note or "").strip()) if note is not None else bool(_draft(run, actor))
        rows.append({"id": "note_written", "label": "Note for file written", "done": has, "reason": "" if has else "Not written.", "blocking": True})
    if action in ("forward", "put_up"):
        undecided = sum(1 for o in obs if o["grade"]["gate"] != "Critical" and o["status"]["code"] == "to_decide")
        if undecided:
            rows.append({"id": "others_undecided", "label": f"{fmt.plural(undecided, 'observation')} below Critical {'has' if undecided == 1 else 'have'} no decision. They will be listed in your note as not decided at this level.",
                         "done": True, "reason": "", "blocking": False})
    return rows


def _draft(run: Dict[str, Any], actor: Actor) -> str:
    return ((run.get("drafts") or {}).get(f"{actor.key}:{actor.role_id}") or {}).get("text", "")


def save_draft(run: Dict[str, Any], actor: Actor, text: str) -> Dict[str, Any]:
    """Save a draft note (GLO-10). Drafts are editable and are not part of the review record until sent."""
    d = {"text": (text or "")[:20000], "saved_utc": trail.iso_utc(trail.now_utc())}
    run.setdefault("drafts", {})[f"{actor.key}:{actor.role_id}"] = d
    return {**d, "saved": trail.fmt_ist(d["saved_utc"])}


def _blockers(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [r for r in rows if r["blocking"] and not r["done"]]


def _to(role_id: str, level: int) -> Dict[str, Any]:
    r = roles.get(role_id) or {}
    return {"role_id": role_id, "role_title": r.get("title", ""), "office": r.get("office", ""), "level": level}


def move(run: Dict[str, Any], actor: Actor, action: str, body: Dict[str, Any]) -> Dict[str, Any]:
    """Movements and level acts: forward, put_up, return_to_level, return_for_compliance, recommend, record_outcome,
    reserved_decision.

    Body fields: ``note`` (forward / put_up / returns), ``reason_code`` + ``reason_text`` (returns, not recommended),
    ``value`` + ``conditions`` + ``minutes_ref`` (recommend), ``outcome`` + ``authority`` + ``reference`` + ``date``
    (record_outcome).

    Returns:
        The movement event.

    Raises:
        PermissionDenied: role, level or state does not allow the act.
        ReviewError: a blocking checklist row is not done (``blockers`` lists them) or a field is missing.
    """
    if action not in ("forward", "put_up", "return_to_level", "return_for_compliance", "recommend", "record_outcome", "reserved_decision"):
        raise ReviewError("Unknown action.", "bad_request")
    _check(run, actor, action)
    wf = init_workflow(run)
    note = str(body.get("note", "")).strip()
    code = str(body.get("reason_code", ""))
    text = str(body.get("reason_text", "")).strip()
    rows = checklist(run, actor, action, note=note)
    blk = _blockers(rows)
    if blk:
        names = "; ".join(r["reason"] or r["label"] for r in blk)
        verb = PRIMARY.get(actor.role_id, (action, action.replace("_", " ").capitalize()))[1] if action in ("forward", "put_up") else action.replace("_", " ").capitalize()
        raise ReviewError(f"{verb} is not available: {names}", "blocked", blk)
    prev_state = {k: wf.get(k) for k in ("level", "holder_role", "status", "since_utc", "clock")}
    now = trail.now_utc()
    lv_from = wf["level"]
    extra: Dict[str, Any] = {}
    to_whom = None
    if action in ("forward", "put_up"):
        table = roles.FORWARD_TO if action == "forward" else roles.PUT_UP_TO
        if actor.role_id not in table:
            raise PermissionDenied(f"{actor.role.get('title', '')} does not {action.replace('_', ' ')} in this review chain.", "forbidden")
        to_role, to_level = table[actor.role_id]
        wf["notes"] = int(wf.get("notes", 0)) + 1
        extra["note_no"] = wf["notes"]
        extra["note"] = note
        und = [o["id"] for o in observations(run) if o["status"]["code"] == "to_decide"]
        extra["not_decided"] = und
        wf.update({"level": to_level, "holder_role": to_role, "status": "with_level", "since_utc": trail.iso_utc(now), "opened": None})
        if to_level != lv_from:
            wf["clock"] = _clock(now, window_days(run))
            wf["moved"] = True
        to_whom = _to(to_role, to_level)
        what = action
        text_out = ("forwarded the review" if action == "forward" else "put up the review") + f" (Note {wf['notes']})"
        why = None
    elif action == "return_to_level":
        if lv_from <= 1:
            raise ReviewError("Level 1 returns to the consultant, not to a level.", "bad_request")
        _need_reason(code, text, roles.RETURN_REASONS)
        to_level = lv_from - 1
        to_role = roles.LEVEL_HOLDER[to_level]
        wf["notes"] = int(wf.get("notes", 0)) + 1
        extra.update({"note_no": wf["notes"], "note": note})
        wf.update({"level": to_level, "holder_role": to_role, "status": "with_level", "since_utc": trail.iso_utc(now), "opened": None})
        to_whom = _to(to_role, to_level)
        what, text_out, why = action, f"returned the review to {roles.LEVELS[to_level]['label']}", {"reason_code": code, "reason_text": text}
    elif action == "return_for_compliance":
        _need_reason(code, text, roles.RETURN_REASONS)
        issued = [o["id"] for o in observations(run) if o["status"]["code"] == "accepted"]
        wf["notes"] = int(wf.get("notes", 0)) + 1
        extra.update({"note_no": wf["notes"], "note": note, "issued": issued})
        wf.update({"status": "returned_to_consultant", "since_utc": trail.iso_utc(now), "opened": None,
                   "compliance_clock": _clock(now, roles.COMPLIANCE_WINDOW_DAYS)})
        to_whom = {"role_id": "consultant", "role_title": "DPR Consultant", "office": "External", "level": None}
        what, why = action, {"reason_code": code, "reason_text": text}
        text_out = f"returned the review to the consultant with {fmt.plural(len(issued), 'observation')}"
    elif action == "recommend":
        value = str(body.get("value", ""))
        if value not in roles.RECOMMENDATIONS:
            raise ReviewError("Choose the committee recommendation.", "bad_request")
        conds = [c for c in (body.get("conditions") or []) if isinstance(c, dict) and (c.get("code") or c.get("text"))]
        if value == "recommended_with_conditions" and not conds:
            raise ReviewError("List at least one condition.", "conditions_required")
        if value == "not_recommended":
            _need_reason(code, text, {k: {"label": v} for k, v in roles.NOT_RECOMMENDED_REASONS.items()})
        if value == "returned_for_revision":
            _need_reason(code, text, roles.RETURN_REASONS)
        rec = {"value": value, "label": roles.RECOMMENDATIONS[value], "conditions": conds, "minutes_ref": body.get("minutes_ref", ""), "at_utc": trail.iso_utc(now)}
        wf["recommendation"] = rec
        wf.update({"status": "returned_to_consultant" if value == "returned_for_revision" else "recommended", "since_utc": trail.iso_utc(now)})
        extra["recommendation"] = rec
        what, why = "recommend", ({"reason_code": code, "reason_text": text} if code or text else None)
        text_out = f"recorded the committee recommendation: {rec['label']}"
        ev = trail.append(run, what, actor.who(), before=prev_state, after={k: wf.get(k) for k in prev_state}, why=why, extra=extra, action_text=text_out)
        for c in conds:
            trail.append(run, "condition_added", actor.who(), after={"code": c.get("code"), "text": c.get("text", "")},
                         action_text=f"added condition {c.get('code', '')}".strip(),
                         basis={"circular": "Drishti draft (COPY_DECK C2.4)", "clause": "", "status": "INFERRED"})
        wf["last_move"] = {"seq": ev["seq"], "action": action, "by_key": actor.key, "by_role": actor.role_id, "prev": prev_state}
        return ev
    elif action == "record_outcome":
        outcome = str(body.get("outcome", "")).strip()
        if not outcome or not str(body.get("reference", "")).strip():
            raise ReviewError("Write the outcome and its reference number.", "bad_request")
        out = {k: str(body.get(k, "")).strip() for k in ("outcome", "authority", "reference", "date")}
        wf["outcome"] = out
        wf.update({"status": "closed", "since_utc": trail.iso_utc(now)})
        what, why, extra = "external_outcome", None, {"outcome": out}
        text_out = f"recorded external outcome: {out['outcome']}, reference {out['reference']}"
    else:  # reserved_decision
        if not wf.get("reserved"):
            raise ReviewError("This review has no matter reserved to the Authority.", "bad_request")
        what, why = "reserved_decision", None
        extra = {"decision": str(body.get("value", "")), "circular": str(body.get("circular", ""))}
        text_out = "recorded a decision on the reserved matter"
    ev = trail.append(run, what, actor.who(), before=prev_state, after={k: wf.get(k) for k in prev_state},
                      why=why, to_whom=to_whom, extra=extra, clock=wf.get("clock"), action_text=text_out)
    if what in ("forward", "put_up", "return_to_level", "return_for_compliance"):
        wf["last_move"] = {"seq": ev["seq"], "action": action, "by_key": actor.key, "by_role": actor.role_id, "prev": prev_state}
    _sync_legacy(run)
    return ev


def _need_reason(code: str, text: str, table: Dict[str, Any]) -> None:
    if code not in table:
        raise ReviewError("Select a reason code.", "reason_code_required")
    if len(text) < (20 if code in ("RC-OTHER", "NRC-05") else 5):
        raise ReviewError("Write the reason (at least 5 characters; 20 for Other).", "reason_too_short")


def _sync_legacy(run: Dict[str, Any]) -> None:
    """Keep the legacy approval record's current level in step with the workflow (engine runs use both APIs)."""
    a = run.get("approval")
    if isinstance(a, dict) and run.get("workflow"):
        a["current"] = max(0, min(3, run["workflow"]["level"] - 1))


def mark_opened(run: Dict[str, Any], actor: Actor) -> bool:
    """First open by an officer at the receiving level closes the pull-back window (INB-11/12). Returns True if recorded."""
    wf = init_workflow(run)
    if wf.get("opened") or not wf.get("last_move") or actor.level != wf["level"] or wf["last_move"].get("by_key") == actor.key:
        return False
    wf["opened"] = {"by": actor.who(), "at_utc": trail.iso_utc(trail.now_utc())}
    trail.append(run, "opened", actor.who(), action_text="opened the review")
    return True


def pull_back(run: Dict[str, Any], actor: Actor) -> Dict[str, Any]:
    """Recall a review the receiver has not opened (GLO-94). Only the sender may pull back."""
    wf = init_workflow(run)
    lm = wf.get("last_move")
    if not lm or lm.get("by_key") != actor.key or lm.get("by_role") != actor.role_id:
        raise PermissionDenied("Only the officer who sent the review can pull it back.", "forbidden")
    if wf.get("opened"):
        o = wf["opened"]
        raise ReviewError(f"{o['by'].get('role_title', 'The receiver')} opened the review at {trail.fmt_ist(o['at_utc'])}; it can no longer be pulled back. Ask them to return it.", "too_late")
    prev = lm["prev"]
    before = {k: wf.get(k) for k in prev}
    wf.update(prev)
    wf["last_move"] = None
    ev = trail.append(run, "pull_back", actor.who(), before=before, after=prev, action_text="pulled back the review")
    _sync_legacy(run)
    return ev


def record_certificate(run: Dict[str, Any], actor: Actor, kind: str, body: Dict[str, Any]) -> Dict[str, Any]:
    """Record a certificate (GLO-97). Allowed kinds per role are in :data:`server.roles.CERTIFICATES`."""
    _check(run, actor, "record_certificate")
    if not roles.certificate_allowed(actor.role_id, kind):
        raise PermissionDenied(f"{actor.role.get('title', '')} does not record the {roles.CERTIFICATES.get(kind, {}).get('label', kind)}.", "forbidden")
    c = roles.CERTIFICATES[kind]
    rec = {"kind": kind, "label": c["label"], "basis": c["basis"], "date": str(body.get("date", ""))[:20],
           "details": str(body.get("details", ""))[:2000], "remark": str(body.get("remark", ""))[:2000],
           "by": actor.who(), "at_utc": trail.iso_utc(trail.now_utc())}
    init_workflow(run).setdefault("certificates", {})[kind] = rec
    return trail.append(run, "certificate_recorded", actor.who(), on={"object_type": "certificate", "object_id": kind},
                        after={"kind": kind, "date": rec["date"]}, extra={"certificate": rec},
                        basis={"circular": c["basis"].split(",")[0], "clause": c["basis"].partition(", ")[2], "status": "VERIFIED"},
                        action_text=f"recorded certificate: {c['label']}")


def record_compliance(run: Dict[str, Any], actor: Actor, body: Dict[str, Any]) -> Dict[str, Any]:
    """Project Director records receipt of the consultant's revised documents; the review returns to Level 1."""
    _check(run, actor, "record_receipt")
    wf = init_workflow(run)
    if wf.get("status") != "returned_to_consultant":
        raise ReviewError("This review is not waiting for the consultant's compliance.", "bad_request")
    now = trail.now_utc()
    before = {k: wf.get(k) for k in ("level", "status", "holder_role")}
    wf.update({"level": 1, "holder_role": "piu-pd", "status": "with_level", "since_utc": trail.iso_utc(now), "clock": _clock(now, roles.COMPLIANCE_WINDOW_DAYS)})
    ev = trail.append(run, "document_replaced", actor.who(), before=before, after={k: wf.get(k) for k in before},
                      extra={"revision": str(body.get("revision", ""))[:20], "documents": body.get("documents") or []},
                      action_text="recorded receipt of the revised documents")
    _sync_legacy(run)
    return ev


def archive(run: Dict[str, Any], actor: Actor, owner: bool) -> Dict[str, Any]:
    """Archive a review (``DELETE /api/runs/<id>``): only its owner, only before it was ever forwarded; logged.

    Reviews are suspended, never deleted (ROLES_AND_TRAIL 2.4 "Delete a run"): the file stays, with an ``archived``
    event in its record, and the review leaves every list.
    """
    if run.get("showcase") or run.get("pinned"):
        raise PermissionDenied("Pinned showcase reviews cannot be archived.", "read_only")
    if not owner:
        raise PermissionDenied("Only the officer who recorded the receipt can archive this review.", "forbidden")
    wf = init_workflow(run)
    if wf.get("moved") or (run.get("approval") or {}).get("log"):
        raise PermissionDenied("This review has been forwarded; it cannot be archived. Its record is kept.", "forbidden")
    if run.get("archived"):
        raise ReviewError("This review is already archived.", "bad_request")
    run["archived"] = True
    return trail.append(run, "archived", actor.who(), before={"archived": False}, after={"archived": True}, action_text="archived the review")


# --------------------------------------------------------------------------------------------------- inbox


def row_static(run: Dict[str, Any]) -> Dict[str, Any]:
    """The inbox-row fields that depend on the review only (not on the caller, not on the clock); cacheable per version."""
    v = adapt(run)
    obs = observations(run)
    c = counts(run, obs)
    sent_by = None
    lm = (run.get("workflow") or {}).get("last_move")
    if lm:
        ev = next((e for e in trail.events(run) if e["seq"] == lm["seq"]), None)
        if ev:
            sent_by = {"who": ev["who"], "at": trail.fmt_ist(ev["at_utc"])}
    return {
        "id": run["id"],
        "title": v.get("short_title") or v.get("title"),
        "full_title": v.get("title"),
        "nh": (v.get("project") or {}).get("nh", ""),
        "stage_label": v.get("stage_label"),
        "stage": v.get("stage"),
        "revision": v.get("revision"),
        "observations": c["observations"],
        "to_decide": c["to_decide"],
        "critical_to_decide": c["critical_to_decide"],
        "sent_by": sent_by,
        "sample_copy": bool(run.get("sample_copy")),
        "showcase": bool(run.get("showcase") or run.get("pinned")),
        "schema": v.get("schema"),
    }


def row(run: Dict[str, Any], actor: Optional[Actor], static: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """One inbox row: the review's static fields plus where it is for ``actor`` (window, holder, next move).

    Args:
        run: The review, or its slim form (``id``, ``workflow``, ``approval``, ``archived``, ``created``, ``stage``,
            ``draft_final``, ``sample_copy``, ``owner_key``): only those keys are read here.
        actor: The caller (None for an anonymous reader).
        static: Result of :func:`row_static` when the caller has it cached.
    """
    s = static or row_static(run)
    pos = position(run, actor)
    nxt = "You" if pos["with_you"] else ("Consultant" if pos["status"] == "returned_to_consultant" else ("-" if pos["status"] == "closed" else pos["holder_title"]))
    return {
        **s,
        "received": pos["received"],
        "received_utc": pos["received_utc"],
        "since": pos["since"],
        "due": pos["due"],
        "due_utc": pos["due_utc"],
        "days_left": pos["days_left"],
        "overdue_days": pos["overdue_days"],
        "window_days": pos["window_days"],
        "window_basis": pos["window_basis"],
        "level": pos["level"],
        "level_short": pos["level_short"],
        "status": pos["status"],
        "with_you": pos["with_you"],
        "next_move": nxt,
        "certificates": sorted(pos["certificates"]),
        "opened": pos["opened"],
    }


def bucket(run: Dict[str, Any], r: Dict[str, Any], actor: Optional[Actor]) -> Optional[str]:
    """Which inbox view a row belongs to for ``actor``: ``closed``, ``inbox``, ``sent`` or None (visible only under All)."""
    if r["status"] == "closed":
        return "closed"
    if r["with_you"]:
        return "inbox"
    lm = (run.get("workflow") or {}).get("last_move") or {}
    if actor and lm.get("by_key") == actor.key and lm.get("by_role") == actor.role_id:
        return "sent"
    return None


def inbox(runs: List[Dict[str, Any]], actor: Optional[Actor], view_name: str = "inbox") -> Dict[str, Any]:
    """Reviews > Inbox / Sent / Closed / All (INB-02) with counts and filter tiles (INB tile contract).

    Inbox: with the caller's level and not closed (an evaluator's own sample copy is always in the Inbox).
    Sent: the caller made the last movement and the review is still open. Closed: no further move expected.
    All: every review the caller can open. Tiles count rows of the Inbox table and carry the filter they apply.
    """
    buckets: Dict[str, List[Dict[str, Any]]] = {"inbox": [], "sent": [], "closed": [], "all": []}
    for r in runs:
        if r.get("archived") or r.get("showcase") or r.get("pinned"):
            continue  # the pinned showcase is opened by link only; officers' lists hold real work (AUDIT problem 10)
        rw = row(r, actor)
        buckets["all"].append(rw)
        b = bucket(r, rw, actor)
        if b:
            if b == "sent":
                rw["can_pull_back"] = not rw["opened"]
            buckets[b].append(rw)
    if view_name not in buckets:
        view_name = "inbox"
    items = sorted(buckets[view_name], key=lambda x: (x["due_utc"] or "9999", x["title"] or ""))
    inbox_rows = buckets["inbox"]
    tiles = []
    if inbox_rows:
        tiles.append({"id": "with_you", "label": "With you", "value": len(inbox_rows), "scope": f"reviews at {roles.LEVELS.get(actor.level or 0, {}).get('label', 'your level')} with you" if actor else "", "filter": {}})
        due7 = [x for x in inbox_rows if x["days_left"] is not None and x["days_left"] <= 7]
        if due7:
            tiles.append({"id": "due_7", "label": "Due within 7 days", "value": len(due7), "scope": f"of the {len(inbox_rows)} with you", "filter": {"due": 7}})
        crit = [x for x in inbox_rows if x["critical_to_decide"]]
        if crit:
            tiles.append({"id": "critical", "label": "Critical observations to decide", "value": len(crit), "scope": f"reviews with at least 1 Critical observation to decide, of the {len(inbox_rows)} with you", "filter": {"critical": 1}})
    return {
        "view": view_name,
        "counts": {k: len(v) for k, v in buckets.items()},
        "items": items,
        "tiles": tiles,
        "as_of": trail.fmt_ist(trail.iso_utc(trail.now_utc())),
    }
