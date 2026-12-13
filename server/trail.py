"""Review record (history trail): append-only, HMAC-chained events for every action on a review.

@module   server.trail
@layer    domain
@stability stable

The review record (GLO-14) is the officer-facing name for this trail. Every decision, remark, grade change,
movement, certificate, export and archive becomes one event (ROLES_AND_TRAIL 4.1)::

    {event_id, seq, at_utc, at_ist,
     who:     {role_id, role_title, name, office, level, evaluator, login},
     what:    event type (see EVENT_TYPES), action_text,
     on:      {object_type, object_id, chainage?, page?, doc_id?},
     before / after:  JSON values (grade, status, decision, level ...),
     why:     {reason_code, reason_label, reason_text, dimension?},
     to_whom: {role_id, role_title, office, level},
     basis:   {circular, clause, status: VERIFIED | INFERRED},
     clock:   {window_days, started_at, due_at},
     extra:   {note_no?, certificate?, conditions?, outcome? ...},
     alg, prev, hash}

Integrity: each event is signed with the same keyed HMAC-SHA256 used by the approval log (:func:`server.approval._sign`)
and chained to the previous event; the chain head is anchored outside the run file (``store/audit_anchor.json``,
key ``<run id>#trail``). Events are never edited or removed: the state of an observation is *derived* from its events,
so decision history is never overwritten (ROLES_AND_TRAIL 4.4).

Times are stored in UTC and shown in IST (FMT-14). The "record check" (GLO-15) is :func:`verify`.
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import hmac
import uuid
from typing import Any, Dict, Iterable, List, Optional

from . import roles

ALG = "hmac-sha256"
IST = _dt.timezone(_dt.timedelta(hours=5, minutes=30), "IST")

#: Event types with their officer-facing names (COPY_DECK HIS-15) and whether they are decisions.
EVENT_TYPES: Dict[str, Dict[str, Any]] = {
    "receipt_recorded": {"label": "Receipt recorded", "decision": False},
    "comment": {"label": "Remark added", "decision": False},
    "observation_raised": {"label": "Observation raised", "decision": False},
    "proposed": {"label": "Proposed", "decision": False},
    "accept": {"label": "Accepted", "decision": True},
    "dismiss": {"label": "Dismissed", "decision": True},
    "decision_withdrawn": {"label": "Decision withdrawn", "decision": True},
    "grade_change": {"label": "Grade changed", "decision": True},
    "countersign": {"label": "Grade countersigned", "decision": True},
    "refer": {"label": "Referred", "decision": True},
    "put_up": {"label": "Put up", "decision": True},
    "forward": {"label": "Forwarded", "decision": True},
    "return_to_level": {"label": "Returned to level", "decision": True},
    "return_for_compliance": {"label": "Returned to consultant", "decision": True},
    "pull_back": {"label": "Pulled back", "decision": True},
    "certificate_recorded": {"label": "Certificate recorded", "decision": True},
    "condition_added": {"label": "Condition added", "decision": True},
    "condition_cleared": {"label": "Condition cleared", "decision": True},
    "recommend": {"label": "Recommendation recorded", "decision": True},
    "external_outcome": {"label": "External outcome recorded", "decision": True},
    "reserved_decision": {"label": "Reserved matter decided", "decision": True},
    "document_replaced": {"label": "Revised document received", "decision": False},
    "export": {"label": "Exported", "decision": False},
    "archived": {"label": "Archived", "decision": True},
    "sample_reset": {"label": "Sample reset", "decision": False},
    "opened": {"label": "Opened by receiver", "decision": False},
}

#: Rule each event type rests on (ROLES_AND_TRAIL 4.6). ``INFERRED`` is shown as "Interpreted by Drishti" (HIS-16).
BASIS: Dict[str, Dict[str, str]] = {
    "forward": {"circular": "RFP 2017", "clause": "page 125", "status": "VERIFIED"},
    "put_up": {"circular": "General GoI file practice", "clause": "", "status": "INFERRED"},
    "return_for_compliance": {"circular": "RFP 2017", "clause": "page 125", "status": "VERIFIED"},
    "return_to_level": {"circular": "General GoI file practice", "clause": "", "status": "INFERRED"},
    "recommend": {"circular": "PC 3.6.21/2026", "clause": "pages 1-2", "status": "VERIFIED"},
    "external_outcome": {"circular": "MoF DEA OM 12.03.2015", "clause": "pages 1-3", "status": "VERIFIED"},
    "grade_change": {"circular": "Drishti grading rules (draft)", "clause": "SEVERITY_FRAMEWORK 4.2", "status": "INFERRED"},
    "dismiss": {"circular": "Drishti review rules (draft)", "clause": "COPY_DECK C2.1", "status": "INFERRED"},
}


# --------------------------------------------------------------------------------------------------- time


def now_utc() -> _dt.datetime:
    """Current time in UTC (second precision)."""
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0)


def iso_utc(t: _dt.datetime) -> str:
    """``2026-12-13T08:35:22Z``."""
    return t.astimezone(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def iso_ist(t: _dt.datetime) -> str:
    """``2026-12-13T14:05:22+05:30``."""
    return t.astimezone(IST).isoformat()


def parse_utc(s: str) -> Optional[_dt.datetime]:
    """Parse an ISO time written by this module (``...Z`` or with an offset); ``None`` when unreadable."""
    if not s:
        return None
    try:
        return _dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None


def fmt_ist(s: str, with_time: bool = True) -> str:
    """Officer format ``13 Dec 2026, 14:05 IST`` (FMT-14) or ``13 Dec 2026`` (FMT-13) from a stored UTC string."""
    t = parse_utc(s)
    if not t:
        return ""
    t = t.astimezone(IST)
    d = f"{t.day:02d} {t.strftime('%b')} {t.year}"
    return f"{d}, {t:%H:%M} IST" if with_time else d


# --------------------------------------------------------------------------------------------------- signing


def _sign(prev: str, body: Dict[str, Any]) -> str:
    """Keyed HMAC of one event: the same function and key as the approval log, so one secret protects both."""
    from .approval import _sign as sign

    return sign(prev, body)


def _request_id() -> str:
    """Id of the request that causes the event ("" outside a request), so the review record and the access log join."""
    from .middleware import request_id

    return request_id()


def _anchor_key(rid: str) -> str:
    return f"{rid}#trail"


def events(run: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The run's event list (created empty on first use)."""
    return run.setdefault("trail", [])


def who_of(officer: Optional[Dict[str, Any]], name: str, login_key: Optional[str] = None) -> Dict[str, Any]:
    """Build the ``who`` block from a directory record (see :func:`server.officers.get`).

    The login key (visitor id) is stored only as a short one-way digest so a reader of the record cannot reuse it.
    """
    o = officer or {}
    role = roles.get(o.get("id")) or {}
    digest = hashlib.sha256((login_key or "").encode()).hexdigest()[:12] if login_key else ""
    return {
        "role_id": o.get("id", ""),
        "role_title": role.get("title", o.get("role", "")),
        "name": name or role.get("title", ""),
        "office": role.get("office", o.get("office", "")),
        "level": role.get("level"),
        "evaluator": bool(o.get("evaluator")),
        "login": digest,
    }


def append(
    run: Dict[str, Any],
    what: str,
    who: Dict[str, Any],
    *,
    on: Optional[Dict[str, Any]] = None,
    before: Any = None,
    after: Any = None,
    why: Optional[Dict[str, Any]] = None,
    to_whom: Optional[Dict[str, Any]] = None,
    basis: Optional[Dict[str, Any]] = None,
    clock: Optional[Dict[str, Any]] = None,
    extra: Optional[Dict[str, Any]] = None,
    action_text: str = "",
    at: Optional[_dt.datetime] = None,
) -> Dict[str, Any]:
    """Append one signed event to the run's review record and anchor the new head.

    Args:
        run: Stored run (modified in place; the caller saves it under the run lock).
        what: Event type (key of :data:`EVENT_TYPES`).
        who: ``who`` block (see :func:`who_of`).
        on: Object the event concerns; defaults to the review itself.
        before, after: Values before and after the change (grade, status, level ...).
        why: ``{reason_code, reason_text, dimension?}``; the reason label is filled in from :mod:`server.roles`.
        to_whom: Recipient of a movement.
        basis: Rule the event rests on; defaults to :data:`BASIS` for the event type.
        clock: Review window that applies.
        extra: Event-specific data (note number, certificate kind, conditions, outcome).
        action_text: Short past-tense phrase used in the history sentence.
        at: Event time (tests); default now.

    Returns:
        The stored event.

    Raises:
        ValueError: for an unknown event type.
    """
    if what not in EVENT_TYPES:
        raise ValueError(f"unknown event type {what!r}")
    req = _request_id()
    if req:
        extra = {**(extra or {}), "request_id": req}
    t = at or now_utc()
    evs = events(run)
    if why:
        why = {k: v for k, v in why.items() if v not in (None, "")}
        code = why.get("reason_code", "")
        label = (
            roles.DISMISS_REASONS.get(code, {}).get("label")
            or roles.REGRADE_REASONS.get(code, {}).get("label")
            or roles.RETURN_REASONS.get(code, {}).get("label")
            or roles.NOT_RECOMMENDED_REASONS.get(code)
        )
        if label:
            why["reason_label"] = label
    ev: Dict[str, Any] = {
        "event_id": uuid.uuid4().hex,
        "seq": len(evs) + 1,
        "at_utc": iso_utc(t),
        "at_ist": iso_ist(t),
        "who": who,
        "what": what,
        "action_text": action_text or EVENT_TYPES[what]["label"].lower(),
        "on": on or {"object_type": "review", "object_id": run.get("id", "")},
        "before": before,
        "after": after,
        "why": why or None,
        "to_whom": to_whom,
        "basis": basis if basis is not None else BASIS.get(what),
        "clock": clock,
        "extra": extra or None,
        "alg": ALG,
        "prev": evs[-1]["hash"] if evs else "",
    }
    ev["hash"] = _sign(ev["prev"], {k: v for k, v in ev.items() if k != "hash"})
    evs.append(ev)
    from .approval import _anchor_put

    _anchor_put(_anchor_key(run.get("id", "")), len(evs), ev["hash"])
    return ev


def reseal(run: Dict[str, Any]) -> None:
    """Re-sign every event with this server's key and re-anchor the head.

    Used only by :mod:`server.showcase` for read-only showcase reviews shipped in the repository: they were written
    on another machine with another secret, so the local record check would report the first entry as altered (the
    v1 "Log tampered at entry 1" defect). The shipped file is the trusted source, so sealing it on install is correct;
    every later event on the installed copy is signed normally.
    """
    prev = ""
    for ev in events(run):
        ev["alg"] = ALG
        ev["prev"] = prev
        ev["hash"] = _sign(prev, {k: v for k, v in ev.items() if k != "hash"})
        prev = ev["hash"]
    from .approval import _anchor_put

    _anchor_put(_anchor_key(run.get("id", "")), len(events(run)), prev)


def verify(run: Dict[str, Any]) -> Dict[str, Any]:
    """Record check (GLO-15): recompute every signature and compare the head with its anchor.

    Returns:
        ``{ok, entries, checked_at_utc, checked_at}`` and, on failure, ``broken_at`` (1-based entry) and ``reason``.
    """
    from .approval import _anchor_get, _anchor_sig

    t = now_utc()
    base = {"entries": len(events(run)), "checked_at_utc": iso_utc(t), "checked_at": fmt_ist(iso_utc(t))}
    prev = ""
    for i, ev in enumerate(events(run)):
        body = {k: v for k, v in ev.items() if k != "hash"}
        if ev.get("alg") != ALG or ev.get("prev", "") != prev or not hmac.compare_digest(
            str(ev.get("hash", "")), _sign(prev, body)
        ):
            return {**base, "ok": False, "broken_at": i + 1, "reason": "the entry does not match its stored fingerprint"}
        prev = ev["hash"]
    key = _anchor_key(run.get("id", ""))
    anchor = _anchor_get(key)
    if anchor:
        if not hmac.compare_digest(anchor.get("sig", ""), _anchor_sig(key, anchor.get("n", 0), anchor.get("head", ""))):
            return {**base, "ok": False, "broken_at": 1, "reason": "the stored anchor was modified"}
        n = int(anchor.get("n", 0))
        evs = events(run)
        if len(evs) < n:
            return {**base, "ok": False, "broken_at": len(evs) + 1, "reason": f"entries were removed ({len(evs)} of {n} remain)"}
        if n and evs[n - 1].get("hash") != anchor.get("head"):
            return {**base, "ok": False, "broken_at": n, "reason": "an entry before the anchored head was rewritten"}
    return {**base, "ok": True}


# --------------------------------------------------------------------------------------------------- reading


def sentence(ev: Dict[str, Any]) -> str:
    """One-line history sentence (HIS-08): ``13 Dec 2026, 14:07 IST - Project Director (K. Patel, PIU) accepted F-04.``"""
    w = ev.get("who") or {}
    who = w.get("role_title", "")
    detail = ", ".join(x for x in (w.get("name") if w.get("name") != who else "", w.get("office")) if x)
    if detail:
        who = f"{who} ({detail})"
    obj = (ev.get("on") or {}).get("object_id", "")
    obj_type = (ev.get("on") or {}).get("object_type", "")
    s = f"{fmt_ist(ev.get('at_utc', ''))} - {who} {ev.get('action_text', '')}"
    if obj_type not in ("review", "") and obj and obj not in s:
        s += f" {obj}"
    if ev.get("to_whom"):
        s += f" to {ev['to_whom'].get('role_title', '')}"
    s += "."
    why = ev.get("why") or {}
    if why.get("reason_code") or why.get("reason_text"):
        lab = why.get("reason_label") or why.get("reason_code", "")
        s += f" Reason: {lab}" + (f" - {why['reason_text']}" if why.get("reason_text") else "") + "."
    return s


def public(ev: Dict[str, Any]) -> Dict[str, Any]:
    """Event as served by the API: stored fields plus display helpers (``label``, ``at``, ``sentence``, ``decision``)."""
    meta = EVENT_TYPES.get(ev.get("what", ""), {})
    basis = ev.get("basis") or {}
    return {
        **{k: v for k, v in ev.items() if k not in ("prev",)},
        "label": meta.get("label", ev.get("what", "")),
        "decision": bool(meta.get("decision")),
        "at": fmt_ist(ev.get("at_utc", "")),
        "sentence": sentence(ev),
        "interpreted": basis.get("status") == "INFERRED",
    }


def select(
    evs: Iterable[Dict[str, Any]],
    *,
    observation: Optional[str] = None,
    role: Optional[str] = None,
    person: Optional[str] = None,
    what: Optional[Iterable[str]] = None,
    level: Optional[int] = None,
    since: Optional[str] = None,
    until: Optional[str] = None,
    decisions_only: bool = False,
    since_my_last: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Filter events (HIS-04 filters, HIS-18 "what changed since my last remark").

    Args:
        evs: Events, oldest first.
        observation: Only events on this observation id.
        role: Only events by this role id.
        person: Only events by this name (case-insensitive substring).
        what: Only these event types.
        level: Only events by roles at this level.
        since, until: ISO time bounds (inclusive) on ``at_utc``.
        decisions_only: Drop non-decision events (remarks, exports, receipts).
        since_my_last: Login digest; keep events after this person's last remark.

    Returns:
        The matching events, oldest first.
    """
    out = list(evs)
    if since_my_last:
        mine = [e for e in out if (e.get("who") or {}).get("login") == since_my_last and e.get("what") == "comment"]
        if mine:
            out = [e for e in out if e["seq"] > mine[-1]["seq"]]
    if observation:
        out = [e for e in out if (e.get("on") or {}).get("object_type") == "observation" and (e.get("on") or {}).get("object_id") == observation]
    if role:
        out = [e for e in out if (e.get("who") or {}).get("role_id") == role]
    if person:
        p = person.lower()
        out = [e for e in out if p in str((e.get("who") or {}).get("name", "")).lower()]
    if what:
        ws = set(what)
        out = [e for e in out if e.get("what") in ws]
    if level:
        out = [e for e in out if (e.get("who") or {}).get("level") == level]
    if since:
        out = [e for e in out if e.get("at_utc", "") >= since]
    if until:
        out = [e for e in out if e.get("at_utc", "") <= until]
    if decisions_only:
        out = [e for e in out if EVENT_TYPES.get(e.get("what", ""), {}).get("decision")]
    return out
