"""Run listing, retrieval, observation decisions, AI explanation and evidence page images.

@module   server.api.runs
@layer    api
@stability stable
"""

from __future__ import annotations

import io
import shutil
import threading
import time
from typing import Any, Dict, List, Optional

from flask.typing import ResponseReturnValue
from flask import Blueprint, abort, jsonify, request, send_file

from .. import access, approval, auth, clone, config, retention
from ..llm import allowance, gemini as G
from ..report import render
from .state import (
    current_officer,
    doc_for,
    llm_from_req,
    load_run,
    owner_ctx,
    public_run,
    run_lock,
    run_path,
    save_run,
    settle_ai,
)

bp = Blueprint("runs", __name__)
MIN_DISMISS_NOTE = 5
MIN_PAGE_WIDTH, MAX_PAGE_WIDTH = 300, 1800

DECISION_STATUS = {
    "accept": "Accepted by officer",
    "dismiss": "Dismissed by officer",
    "": "For officer review",
}


def run_flags(r: Dict[str, Any]) -> Dict[str, Any]:
    """Return the badge fields shared by run listings: ``pinned``, ``showcase`` and ``ai_used``."""
    from ..history import ai_used

    return {"pinned": bool(r.get("pinned")), "showcase": bool(r.get("showcase")), "ai_used": ai_used(r)}


@bp.get("/api/runs")
def runs() -> ResponseReturnValue:
    """List the 30 most recent runs the caller may open: showcase analyses, the caller's own and routed ones.

    Returns:
        A list of ``{id, created, profile, docs, stats, verdict, state}`` plus ``pinned``, ``showcase`` and
        ``ai_used`` flags. Anonymous callers receive the showcase analyses only.
    """
    out = []
    for _f, r in access.visible_runs(access.principal(), 30):
        out.append(
            {
                "id": r["id"],
                "created": r["created"],
                "profile": r["profile_name"],
                "docs": [d["name"] for d in r["docs"]],
                "stats": r["stats"],
                "verdict": approval.verdict(r)["state"],
                "state": (r.get("approval") or {}).get("state", "in_progress"),
                **run_flags(r),
            }
        )
    return jsonify(out)


@bp.get("/api/runs/<rid>")
def run_get(rid: str) -> ResponseReturnValue:
    """Return the full run (findings with evidence, docs, support, cross, approval) plus its ``verdict``."""
    r = public_run(load_run(rid))
    r["verdict"] = approval.verdict(r)
    return jsonify(r)


@bp.delete("/api/runs/<rid>")
def run_delete(rid: str) -> ResponseReturnValue:
    """Delete a saved analysis together with the uploads and ingest caches no other run or profile uses.

    Only the owner (or an officer the run was routed to) may delete; pinned and showcase analyses are protected
    (HTTP 403 ``read_only``, enforced by :mod:`server.access`). Returns ``{ok, files_removed}``; 404 if unknown.
    """
    with run_lock(rid):
        r = load_run(rid)
        if r.get("pinned") or r.get("showcase"):
            return {"error": "Pinned showcase analyses cannot be deleted."}, 403
        run_path(rid).unlink(missing_ok=True)
    keep: set = retention._profile_refs()
    for _, _path, other in retention._load_runs():
        keep |= retention._run_refs(other)
    removed = 0
    for did in retention._run_refs(r) - keep:
        folder = config.STORE / "uploads" / did
        if folder.is_dir():
            shutil.rmtree(folder, ignore_errors=True)
            removed += 1
        for cache in (config.STORE / "ingest").glob(f"{did}.*"):
            cache.unlink(missing_ok=True)
            removed += 1
    return {"ok": True, "files_removed": removed}


@bp.post("/api/runs/<rid>/clone")
def run_clone(rid: str) -> ResponseReturnValue:
    """Make the caller an owned, editable copy of a run (the way to work on a read-only showcase analysis).

    The copy has a fresh id, the caller as owner, no pin or showcase flags, cleared decisions and approval state and
    the title "Copy of ...". Nothing is re-analysed and no AI call is made. Token required; rate limited; at most
    :data:`server.clone.MAX_COPIES_PER_OWNER` copies per owner (409 ``clone_limit``).

    Returns:
        ``{ok, run_id, title}``; 404 for an unknown run.
    """
    oid, key = owner_ctx()
    mine = sum(1 for _f, r in access.visible_runs(access.principal()) if r.get("cloned_from") and r.get("owner_key") == key)
    if mine >= clone.MAX_COPIES_PER_OWNER:
        return {
            "error": f"You already have {mine} copies. Delete one you no longer need, then make a new copy.",
            "code": "clone_limit",
        }, 409
    src = load_run(rid)
    new = clone.make_copy(src, oid, key)
    with run_lock(new["id"]):
        save_run(new["id"], new)
    return {"ok": True, "run_id": new["id"], "title": new["copy_title"]}


def _body() -> Dict[str, Any]:
    """Return the JSON request body as a dict (400 ``bad_request`` for anything else, never a raw exception)."""
    b = request.get_json(silent=True, force=True)
    if not isinstance(b, dict):
        abort(400, "The request body must be a JSON object.")
    return b


def _needs_note(f: Dict[str, Any], decision: str, note: str) -> bool:
    """Dismissing a Critical or Major observation must be justified in writing (at least 5 characters)."""
    return decision == "dismiss" and f["severity"] in ("Critical", "Major") and len((note or "").strip()) < MIN_DISMISS_NOTE


def _apply(f: Dict[str, Any], o: Optional[Dict[str, Any]], nm: str, decision: str, note: str) -> None:
    """Record an officer decision on finding ``f`` (who, when, why) and flag a dismissed Critical/Major for second look."""
    f["decided_by"] = (o or {}).get("id", "")
    f["decided_name"] = nm
    f["decided_at"] = time.time()
    f["decision"] = decision
    f["note"] = note
    f["status"] = DECISION_STATUS[decision]
    f["second_look"] = decision == "dismiss" and f["severity"] in ("Critical", "Major")


@bp.post("/api/runs/<rid>/findings/bulk")
def decision_bulk(rid: str) -> ResponseReturnValue:
    """One-click decision on many observations (for example confirm every pending Critical).

    Body: ``{ids:[...], decision:"accept"|"dismiss"|"", note?}``. Returns ``{ok, updated}``. 400 ``bad_request`` on
    a bad decision; 400 ``note_required`` when the dismissal includes any Critical/Major and no note is given.
    Token required.
    """
    o, nm = current_officer()
    b = _body()
    ids = set(b.get("ids") or [])
    d = b.get("decision", "")
    note = str(b.get("note", ""))
    if d not in DECISION_STATUS:
        return {"error": "Choose accept, dismiss or clear.", "code": "bad_request"}, 400
    n = 0
    with run_lock(rid):
        r = load_run(rid)
        targets = [f for f in r["findings"] if f["id"] in ids]
        if any(_needs_note(f, d, note) for f in targets):
            return {
                "error": "Dismissing Critical or Major observations needs a written reason (at least "
                f"{MIN_DISMISS_NOTE} characters).",
                "code": "note_required",
            }, 400
        for f in targets:
            _apply(f, o, nm, d, note or "bulk decision")
            n += 1
        save_run(rid, r)
    return {"ok": True, "updated": n}


@bp.patch("/api/runs/<rid>/findings/<fid>")
def decision(rid: str, fid: str) -> ResponseReturnValue:
    """Record an officer decision on one observation.

    Body: ``{decision:"accept"|"dismiss"|"", note?, escalate?:bool}``. ``escalate`` flags the item for the next
    approval level without deciding it. Returns ``{ok}``. 404 for an unknown observation; 400 ``note_required``
    when dismissing a Critical/Major without a reason. Token required.
    """
    o, nm = current_officer()
    b = _body()
    with run_lock(rid):
        r = load_run(rid)
        f = next((x for x in r["findings"] if x["id"] == fid), None)
        if f is None:
            return {"error": "That observation was not found.", "code": "not_found"}, 404
        if "decision" in b or ("note" in b and "escalate" not in b):
            d = b.get("decision", "")
            if d not in DECISION_STATUS:
                return {"error": "Choose accept, dismiss or clear.", "code": "bad_request"}, 400
            if _needs_note(f, d, str(b.get("note", ""))):
                return {
                    "error": "Dismissing a Critical or Major observation needs a written reason "
                    f"(at least {MIN_DISMISS_NOTE} characters).",
                    "code": "note_required",
                }, 400
            _apply(f, o, nm, d, str(b.get("note", "")))
        if "escalate" in b:
            f["escalated"] = bool(b["escalate"])
            f["escalated_by"] = (o or {}).get("id", "")
            f["escalation_note"] = b.get("note", "")
        save_run(rid, r)
    return {"ok": True, "second_look": bool(f.get("second_look"))}


def explain_eligible(run: Dict[str, Any]) -> List[str]:
    """Ids of the observations that may be worded by AI: every Critical and Major plus the top-N others.

    Why: quota. Minor/Advisory wording adds little for an officer, so only the most confident few are eligible.
    """
    fs = run["findings"]
    ids = [f["id"] for f in fs if f["severity"] in ("Critical", "Major")]
    rest = sorted((f for f in fs if f["severity"] not in ("Critical", "Major")), key=lambda f: -(f.get("confidence") or 0))
    return ids + [f["id"] for f in rest[: config.AI_EXPLAIN_TOP_N]]


def _ai_gate(run: Dict[str, Any]):
    """Return ``(client, None)`` or ``(None, error_response)`` for an AI request on ``run``."""
    g = llm_from_req()
    if not g.enabled:
        return None, ({
            "error": "AI explanations are not configured on this server (set GEMINI_API_KEY). "
            "The rule-based review is unaffected.",
            "code": "ai_off",
        }, 400)
    st = allowance.status(auth.owner_key(), auth.client_ip())
    if st["state"] == "reserve":
        return None, ({
            "error": "AI wording is paused for visitors today to keep a reserve for the team. The rule-based review "
            "and every saved analysis keep working; AI wording returns when the daily quota resets.",
            "code": "ai_reserve",
        }, 429)
    if st["state"] == "allowance_used":
        return None, ({
            "error": f"You have used today's AI allowance ({st['allowance']} calls per visitor). The rule-based review "
            "and saved AI wording stay available; your allowance renews tomorrow.",
            "code": "ai_allowance",
        }, 429)
    spent = int((run.get("llm") or {}).get("ai_calls", 0))
    if spent >= config.AI_CALLS_PER_RUN:
        return None, ({
            "error": f"This analysis has used its {config.AI_CALLS_PER_RUN} AI calls. The rule-based text is complete; "
            "saved AI wording stays available.",
            "code": "ai_cap",
        }, 400)
    g.budget = min(g.budget, config.AI_CALLS_PER_RUN - spent)  # never above the visitor's remaining allowance
    return g, None


def _record_spend(rid: str, g: Any, findings: List[Dict[str, Any]]) -> None:
    """Persist AI wording on the run and add the calls this request spent to the run's AI counter."""
    with run_lock(rid):
        run = load_run(rid)
        by = {f["id"]: f for f in findings}
        for x in run["findings"]:
            if x["id"] in by:
                x.update({k: by[x["id"]][k] for k in by[x["id"]] if k.startswith("ai_")})
        llm = run.setdefault("llm", {})
        llm["ai_explained"] = True
        llm["ai_calls"] = int(llm.get("ai_calls", 0)) + g.calls
        llm["cached"] = int(llm.get("cached", 0)) + g.cached
        save_run(rid, run)
    settle_ai(g)


@bp.post("/api/runs/<rid>/findings/<fid>/explain")
def explain(rid: str, fid: str) -> ResponseReturnValue:
    """Add an optional AI-written explanation to one observation (on demand; Gemini; rules-only servers return 400).

    Only Critical, Major and the top-N other observations are eligible (``code: ai_not_eligible`` otherwise); a
    wording that already exists is returned without a call (``ai_cached``). The generated text is kept only if every
    number in it occurs in the observation's evidence. Token required; rate limited; counted against the run's
    ``AI_CALLS_PER_RUN`` cap.
    """
    run = load_run(rid)
    f = next((x for x in run["findings"] if x["id"] == fid), None) or abort(404)
    if f.get("ai_observation"):
        return jsonify(dict(f, ai_cached=True))
    if fid not in explain_eligible(run):
        return {
            "error": "AI wording is limited to Critical, Major and the most confident observations to protect the daily "
            "quota. The rule-based text for this observation is complete.",
            "code": "ai_not_eligible",
        }, 400
    g, err = _ai_gate(run)
    if err:
        return err
    try:
        G.llm_explain(g, [f])
    except Exception as e:
        settle_ai(g)
        return {"error": "The AI service could not be reached: " + str(e)[:120], "code": "ai_error"}, 400
    if not f.get("ai_observation"):
        why = (
            g.errors[-1]
            if g.errors
            else "the generated text was rejected by the evidence check (it contained a figure not in the evidence)."
        )
        _record_spend(rid, g, [])
        return {"error": "No AI review produced: " + why, "code": "ai_error"}, 400
    _record_spend(rid, g, [f])
    return jsonify(dict(f, ai_cached=g.calls == 0))


@bp.post("/api/runs/<rid>/explain-top")
def explain_top(rid: str) -> ResponseReturnValue:
    """Word all eligible observations (Critical, Major, top-N) in as few AI calls as possible (12 per call).

    Returns ``{explained, calls, skipped, remaining_run_calls}``. Token required; same cap and cache as the
    single-observation route.
    """
    run = load_run(rid)
    g, err = _ai_gate(run)
    if err:
        return err
    el = set(explain_eligible(run))
    todo = [f for f in run["findings"] if f["id"] in el and not f.get("ai_observation")]
    try:
        n = G.llm_explain(g, todo) if todo else 0
    except Exception as e:
        settle_ai(g)
        return {"error": "The AI service could not be reached: " + str(e)[:120], "code": "ai_error"}, 400
    _record_spend(rid, g, todo)
    spent = int(load_run(rid).get("llm", {}).get("ai_calls", 0))
    return jsonify({"explained": n, "calls": g.calls, "cached": g.cached, "skipped": len(el) - len(todo),
                    "remaining_run_calls": max(0, config.AI_CALLS_PER_RUN - spent)})


_RENDER_LOCK = threading.Lock()


@bp.post("/api/page")
def page_img() -> ResponseReturnValue:
    """Render one document page as PNG with evidence boxes.

    Body: ``{docid, page, width?=900 (clamped to 300-1800), boxes?:[{box:[x0,y0,x1,y1], role}]}`` (box in PDF points).
    """
    b = _body()
    try:
        docid = str(b["docid"])
        page = int(b["page"])
        width = int(b.get("width", 900))
    except (KeyError, TypeError, ValueError):
        return {"error": "Send docid, page (a number) and optionally width.", "code": "bad_request"}, 400
    width = max(MIN_PAGE_WIDTH, min(MAX_PAGE_WIDTH, width))  # unbounded widths would exhaust memory
    boxes = b.get("boxes")
    if boxes is not None and not (isinstance(boxes, list) and len(boxes) <= 200 and all(isinstance(x, dict) for x in boxes)):
        return {"error": "boxes must be a list of up to 200 objects.", "code": "bad_request"}, 400
    d = doc_for(docid)
    if page < 1 or page > int(d.get("npages", 0) or 0):
        return {"error": f"This document has {d.get('npages', 0)} page(s); page {page} does not exist.", "code": "bad_request"}, 400
    # pdfium is not thread-safe: concurrent renders crash the worker, so serialise them.
    with _RENDER_LOCK:
        png = render.render_page(d, page, width, boxes=boxes)
    return send_file(io.BytesIO(png), mimetype="image/png")
