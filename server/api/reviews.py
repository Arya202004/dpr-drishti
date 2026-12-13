"""v2 review API: roles, inbox, review bundle, observation actions, movements, history and the evaluator sample.

@module   server.api.reviews
@layer    api
@stability stable

Every route lives under ``/api/v2``. JSON responses of this blueprint carry an ETag (``304`` on a repeat request)
and are gzip-compressed when the client accepts it; the review bundle carries the caller's role ``lens``
(:mod:`server.lens`). Access to ``/api/v2/reviews/<id>/...`` is checked by the run gate in
:mod:`server.access` (owner, routed officer or showcase reader). Every mutating route then asks the permission matrix
(:mod:`server.roles`) through :mod:`server.reviews`, appends one event per change to the review record
(:mod:`server.trail`) and saves the run under its lock. Errors are JSON ``{error, code}`` (plus ``blockers`` for a
blocked movement): 400 rule, 401 sign-in, 403 permission, 404 unknown.

Route list (full contract in ``ui/src/README_V2.md`` and docs/API.md):

=======  ====================================================  ===============================================
GET      /api/v2/roles                                         catalogue, levels, matrix, reason codes
GET      /api/v2/me                                            caller, role, level, evaluator state
GET      /api/v2/reviews?view=inbox|sent|closed|all            inbox table, counts, tiles
GET      /api/v2/reviews/<rid>[?view=overview]                 header + facts + documents + observations (or the Overview projection)
POST     /api/v2/enter                                         sign in as the evaluator; returns me + Overview bundle + decision data
GET      /api/v2/reviews/<rid>/observations[/<oid>]            list / one observation (with its history)
POST     /api/v2/reviews/<rid>/observations                    raise an officer observation (OF-n)
POST     /api/v2/reviews/<rid>/observations/<oid>/decision     accept | dismiss | refer | clear
POST     /api/v2/reviews/<rid>/observations/<oid>/proposal     PIU Technical Officer proposal
POST     /api/v2/reviews/<rid>/observations/<oid>/grade        officer re-grade
POST     /api/v2/reviews/<rid>/observations/<oid>/countersign  countersign a provisional down-grade
POST     /api/v2/reviews/<rid>/observations/<oid>/remarks      remark on one observation
POST     /api/v2/reviews/<rid>/remarks                         remark on the review
POST     /api/v2/reviews/<rid>/bulk                            batch accept (Minor/Advisory) / refer / dismiss
GET      /api/v2/reviews/<rid>/decision?action=                Decision page checklist and summary
PUT      /api/v2/reviews/<rid>/draft-note                      save the draft note
POST     /api/v2/reviews/<rid>/movements                       forward | put_up | return_* | recommend | ...
POST     /api/v2/reviews/<rid>/pull-back                       recall an unopened hand-off
POST     /api/v2/reviews/<rid>/certificates                    record a certificate
POST     /api/v2/reviews/<rid>/compliance                      receipt of revised documents (PD)
GET      /api/v2/reviews/<rid>/history                         review record with filters + record check
GET      /api/v2/reviews/<rid>/corridor                        corridor and register data (server.api.corridor)
GET      /api/v2/reviews/<rid>/refs/<ref_id>                   one SourceRef
GET      /api/v2/reviews/<rid>/pages/<doc_id>/<n>?w=&hl=       page image (WebP, or PNG when boxed / not accepted); signed in only
POST     /api/v2/reviews/<rid>/exports                         record an export event (print / download)
POST     /api/v2/sample                                        evaluator: my copy of the sample (create once)
POST     /api/v2/sample/reset                                  evaluator: archive my copy, start a fresh one
=======  ====================================================  ===============================================
"""

from __future__ import annotations

import functools
import threading
from typing import Any, Callable, Dict, List, Optional

from flask import Blueprint, Response, abort, jsonify, make_response, request
from flask.typing import ResponseReturnValue

from .. import access, auth, clone, config, httpcache, lens, pagecache, retention, reviews, roles, severity, trail
from ..roles import PermissionDenied
from .state import current_actor, current_officer, load_run, load_run_ro, run_lock, save_run

bp = Blueprint("reviews_v2", __name__)
_SAMPLE_LOCK = threading.Lock()
#: Widths the page image route renders (pixels); a requested width is snapped up to the next one, so a page has at
#: most four renders whatever the callers ask for (M6).
PAGE_WIDTHS = (600, 900, 1200, 1800)
#: Browser cache lifetime of a page image (seconds); after it the browser revalidates with the ETag, so withdrawn
#: access takes effect within the hour.
PAGE_MAX_AGE = 3600
#: Most refs boxed on one page image.
PAGE_MAX_HL = 20


bp.after_request(httpcache.finalize_json)


def _body() -> Dict[str, Any]:
    """The JSON object body of a mutating request (400 when it is not one)."""
    b = request.get_json(silent=True, force=True)
    if not isinstance(b, dict):
        abort(400, "The request body must be a JSON object.")
    return b


def _err(e: Exception):
    """Map domain errors to JSON responses."""
    if isinstance(e, PermissionDenied):
        return {"error": e.message, "code": e.code}, (401 if e.code == "auth_required" else 403)
    if isinstance(e, reviews.ReviewError):
        out: Dict[str, Any] = {"error": e.message, "code": e.code}
        if e.blockers:
            out["blockers"] = e.blockers
        return out, 400
    if isinstance(e, severity.GradeError):
        return {"error": str(e), "code": e.code}, 400
    if isinstance(e, FileNotFoundError):
        return {"error": "That observation was not found.", "code": "not_found"}, 404
    raise e


def _mutate(rid: str, fn):
    """Load the run under its lock, apply ``fn(run, actor)``, save, and return ``fn``'s result as JSON."""
    actor = current_actor()
    if not actor:
        return {"error": "Sign in to do this.", "code": "auth_required"}, 401
    with run_lock(rid):
        run = load_run(rid)
        try:
            out = fn(run, actor)
        except (PermissionDenied, reviews.ReviewError, severity.GradeError, FileNotFoundError) as e:
            return _err(e)
        save_run(rid, run)
    if isinstance(out, dict) and "what" in out and "seq" in out:
        out = {"ok": True, "event": trail.public(out)}
    return jsonify(out)


# --------------------------------------------------------------------------------------------------- catalogue


@bp.get("/api/v2/roles")
def v2_roles() -> ResponseReturnValue:
    """Role catalogue, levels, permission matrix, reason codes, certificates and event names (public, read only)."""
    from .. import boot

    r = jsonify(boot.roles_payload())
    r.headers["Cache-Control"] = "public, max-age=300, stale-while-revalidate=600"  # the same for everybody; revalidated with its ETag
    return r


@bp.get("/api/v2/me")
def v2_me() -> ResponseReturnValue:
    """The signed-in caller: ``{id, name, role, level, evaluator, act_as, sample_id}``; 401 when not signed in."""
    o, nm = current_officer()
    if not o:
        return {"error": "Sign in to continue.", "code": "auth_required"}, 401
    actor = current_actor()
    r = roles.public_role(roles.get(actor.role_id))
    return jsonify(
        {
            "id": "evaluator" if actor.evaluator else actor.role_id,
            "name": nm,
            "role": r,
            "level": r["level"],
            "evaluator": actor.evaluator,
            "act_as": actor.role_id if actor.evaluator else None,
            "sample_id": access.view_copy_id(actor.key, actor.role_id) if actor.evaluator else None,
        }
    )


# --------------------------------------------------------------------------------------------------- inbox and bundle


def _runs_for(p) -> List[Dict[str, Any]]:
    """Reviews the principal ``p`` may see (v2 view rows)."""
    return [r for _f, r in access.visible_runs(p, 200, v2=True)]


@bp.get("/api/v2/reviews")
def v2_list() -> ResponseReturnValue:
    """Reviews > Inbox / Sent / Closed / All (COPY_DECK B2). Query ``view`` (default ``inbox``)."""
    actor = current_actor()
    p = access.principal()
    runs = _runs_for(p) if p else []
    return jsonify(reviews.inbox(runs, actor, request.args.get("view", "inbox")))


@bp.get("/api/v2/reviews/<rid>")
def v2_review(rid: str) -> ResponseReturnValue:
    """Full review bundle (header, position, counts, permissions, record check, facts, documents, observations).

    Query ``view=overview`` answers the bundle with ``observations`` reduced to what the Overview tab reads
    (:func:`server.reviews.overview_projection`; about 60 KB instead of 420 KB, marked ``slim: true``).

    The first open by an officer at the receiving level is recorded (closes the pull-back window).
    """
    actor = current_actor()
    run = load_run_ro(rid)
    if actor and not (run.get("showcase") or run.get("pinned")):
        wf = run.get("workflow") or {}
        if not wf or (not wf.get("opened") and wf.get("last_move") and actor.level == wf.get("level")):
            with run_lock(rid):
                run = load_run(rid)
                had = bool(run.get("workflow"))
                changed = reviews.mark_opened(run, actor) or not had
                reviews.init_workflow(run)
                if changed:
                    save_run(rid, run)
    out = reviews.view(run, actor)
    out["lens"] = lens.public(reviews.lens_core(run, actor, out["observations"]))
    if request.args.get("view") == "overview":
        out = reviews.overview_projection(out)
    return jsonify(out)


@bp.post("/api/v2/enter")
def v2_enter() -> ResponseReturnValue:
    """Open the sample in one round trip: sign in as the evaluator and return everything the first screen reads.

    Body ``{visitor?, prime?}``; ``prime`` is ``overview`` (default: the Overview bundle and the Decision page data are
    included) or ``none`` (the sign-in only). Response: ``{login, me, review?, decision?}`` where ``login`` is the answer of
    ``POST /api/login`` for the evaluator, ``me`` that of ``GET /api/v2/me``, ``review`` that of
    ``GET /api/v2/reviews/<rid>?view=overview`` and ``decision`` that of ``GET /api/v2/reviews/<rid>/decision``. Each part is
    produced by the same handler as its own endpoint, run as the new session, so the answers are identical to separate
    requests (this replaces login, me, bundle and decision: four sequential round trips). 400 ``bad_login`` for a bad body.
    """
    from flask import current_app

    from .officers import start_session

    b = request.get_json(silent=True, force=True)
    b = b if isinstance(b, dict) else {}
    try:
        login = start_session("evaluator", "", str(b.get("visitor", "")).strip().lower())
    except ValueError as e:
        return {"error": str(e), "code": "bad_login"}, 400
    out: Dict[str, Any] = {"login": login}
    rid = (login.get("sample") or {}).get("review_id")
    headers = {"Authorization": f"Bearer {login['token']}", "Accept": "application/json"}

    def as_session(path: str, fn: Callable[..., Any], *args: Any) -> Any:
        """Run handler ``fn`` as the new session on ``path`` and return its JSON body (None when it answered an error)."""
        with current_app.test_request_context(path, headers=headers):
            r = fn(*args)
        return r.get_json() if isinstance(r, Response) and r.status_code == 200 else None

    out["me"] = as_session("/api/v2/me", v2_me)
    if rid and b.get("prime", "overview") == "overview":
        out["review"] = as_session(f"/api/v2/reviews/{rid}?view=overview", v2_review, rid)
        out["decision"] = as_session(f"/api/v2/reviews/{rid}/decision", v2_decision_page, rid)
    return jsonify(out)


@bp.get("/api/v2/reviews/<rid>/observations")
def v2_observations(rid: str) -> ResponseReturnValue:
    """Observation list in the v2 shape (``level`` query: status as seen at that level)."""
    run = load_run_ro(rid)
    lv = request.args.get("level", type=int)
    return jsonify({"items": reviews.observations(run, lv), "counts": reviews.counts(run)})


@bp.get("/api/v2/reviews/<rid>/observations/<oid>")
def v2_observation(rid: str, oid: str) -> ResponseReturnValue:
    """One observation with its full history (oldest first) and its position in the list."""
    run = load_run_ro(rid)
    items = reviews.observations(run)
    o = next((x for x in items if x["id"] == oid), None)
    if not o:
        return {"error": "That observation was not found.", "code": "not_found"}, 404
    evs = trail.select(trail.events(run), observation=oid)
    return jsonify({**o, "history": [trail.public(e) for e in evs], "index": items.index(o) + 1, "total": len(items)})


# --------------------------------------------------------------------------------------------------- observation actions


@bp.post("/api/v2/reviews/<rid>/observations/<oid>/decision")
def v2_decision(rid: str, oid: str) -> ResponseReturnValue:
    """Body ``{action: accept|dismiss|refer|clear, reason_code?, reason_text?}``. Dismiss: code + text required."""
    b = _body()
    return _mutate(rid, lambda run, a: reviews.decide(run, a, oid, str(b.get("action", "")), str(b.get("reason_code", "")), str(b.get("reason_text", ""))))


@bp.post("/api/v2/reviews/<rid>/observations/<oid>/proposal")
def v2_proposal(rid: str, oid: str) -> ResponseReturnValue:
    """Body ``{decision?: accept|dismiss, grade?, reason_text?}`` (PIU Technical Officer only)."""
    b = _body()
    return _mutate(rid, lambda run, a: reviews.propose(run, a, oid, str(b.get("decision", "")), str(b.get("grade", "")), str(b.get("reason_text", ""))))


@bp.post("/api/v2/reviews/<rid>/observations/<oid>/grade")
def v2_grade(rid: str, oid: str) -> ResponseReturnValue:
    """Body ``{grade, reason_code (RGR-nn), reason_text, dimension?}``. Response event ``after.provisional``."""
    b = _body()
    return _mutate(rid, lambda run, a: reviews.regrade(run, a, oid, str(b.get("grade", "")), str(b.get("reason_code", "")), str(b.get("reason_text", "")), str(b.get("dimension", ""))))


@bp.post("/api/v2/reviews/<rid>/observations/<oid>/countersign")
def v2_countersign(rid: str, oid: str) -> ResponseReturnValue:
    """Body ``{reason_text?}``. Only a later level than the officer who lowered the grade."""
    b = request.get_json(silent=True) or {}
    return _mutate(rid, lambda run, a: reviews.countersign(run, a, oid, str(b.get("reason_text", ""))))


@bp.post("/api/v2/reviews/<rid>/observations/<oid>/remarks")
def v2_obs_remark(rid: str, oid: str) -> ResponseReturnValue:
    """Body ``{text}``: a remark on one observation."""
    b = _body()
    return _mutate(rid, lambda run, a: reviews.remark(run, a, str(b.get("text", "")), oid))


@bp.post("/api/v2/reviews/<rid>/remarks")
def v2_remark(rid: str) -> ResponseReturnValue:
    """Body ``{text}``: a remark on the review (committee members, external reviewers ...)."""
    b = _body()
    return _mutate(rid, lambda run, a: reviews.remark(run, a, str(b.get("text", ""))))


@bp.post("/api/v2/reviews/<rid>/observations")
def v2_raise(rid: str) -> ResponseReturnValue:
    """Raise an observation OF-n. Body ``{title, doc_id, page?, locator?, quote, grade, category?, requirement?,
    action?, chainage?}``."""
    b = _body()
    return _mutate(rid, lambda run, a: {"ok": True, "observation": reviews.raise_observation(run, a, b)})


@bp.post("/api/v2/reviews/<rid>/bulk")
def v2_bulk(rid: str) -> ResponseReturnValue:
    """Batch decision (CNF-05). Body ``{ids:[...], action: accept|refer|dismiss, reason_code?, reason_text?}``.

    Accept is limited to Minor and Advisory observations. Dismiss needs a reason code and text, applied to each item;
    every item gets its own event. The batch is all-or-nothing.
    """
    b = _body()
    ids = [str(i) for i in (b.get("ids") or [])][:500]
    action = str(b.get("action", ""))

    def fn(run, a):
        """Apply the batch to every id (raises before any change when the batch is not allowed)."""
        if action not in ("accept", "refer", "dismiss"):
            raise reviews.ReviewError("Choose accept, refer or dismiss.", "bad_request")
        obs = {o["id"]: o for o in reviews.observations(run)}
        if action == "accept" and any(obs.get(i, {}).get("grade", {}).get("gate") in ("Critical", "Major") for i in ids):
            raise reviews.ReviewError("Batch accept is for Minor and Advisory observations. Decide Critical and Major observations one by one.", "rule_violation")
        evs = [reviews.decide(run, a, i, action, str(b.get("reason_code", "")), str(b.get("reason_text", ""))) for i in ids]
        return {"ok": True, "updated": len(evs)}

    return _mutate(rid, fn)


# --------------------------------------------------------------------------------------------------- movements


@bp.get("/api/v2/reviews/<rid>/decision")
def v2_decision_page(rid: str) -> ResponseReturnValue:
    """Decision page data (B10): the role's action, checklist rows, summary table by grade and decision, draft note."""
    actor = current_actor()
    if not actor:
        return {"error": "Sign in to continue.", "code": "auth_required"}, 401
    run = load_run_ro(rid)
    prim = reviews.PRIMARY.get(actor.role_id)
    action = request.args.get("action") or (prim[0] if prim else "")
    rows = reviews.checklist(run, actor, action)
    obs = reviews.observations(run)
    table = {g: {"accepted": 0, "dismissed": 0, "referred": 0, "regraded": 0, "to_decide": 0, "issued": 0} for g in severity.GRADES}
    for o in obs:
        t = table[o["grade"]["display"]]
        t[o["status"]["code"]] = t.get(o["status"]["code"], 0) + 1
        if o["grade"]["officer"]:
            t["regraded"] += 1
    d = (run.get("drafts") or {}).get(f"{actor.key}:{actor.role_id}") or {}
    return jsonify({
        "action": action,
        "label": prim[1] if prim and prim[0] == action else action.replace("_", " ").capitalize(),
        "acting_as": {"role": roles.public_role(actor.role), "evaluator": actor.evaluator},
        "checklist": rows,
        "can_act": not [r for r in rows if r["blocking"] and not r["done"]] and action in reviews.permissions(run, actor)["actions"],
        "summary": table,
        "total": len(obs),
        "draft": {"text": d.get("text", ""), "saved": trail.fmt_ist(d.get("saved_utc", ""))} if d else None,
        "position": reviews.position(run, actor),
    })


@bp.put("/api/v2/reviews/<rid>/draft-note")
def v2_draft(rid: str) -> ResponseReturnValue:
    """Body ``{text}``. Saves the caller's draft note (not part of the record until sent)."""
    b = _body()
    return _mutate(rid, lambda run, a: reviews.save_draft(run, a, str(b.get("text", ""))))


@bp.post("/api/v2/reviews/<rid>/movements")
def v2_move(rid: str) -> ResponseReturnValue:
    """Body ``{action, note?, reason_code?, reason_text?, value?, conditions?, minutes_ref?, outcome?, authority?,
    reference?, date?}``. 400 ``blocked`` with ``blockers`` when a checklist row is not done."""
    b = _body()
    return _mutate(rid, lambda run, a: reviews.move(run, a, str(b.get("action", "")), b))


@bp.post("/api/v2/reviews/<rid>/pull-back")
def v2_pull_back(rid: str) -> ResponseReturnValue:
    """Recall the caller's last hand-off while the receiver has not opened it (CNF-20, ERR-19)."""
    return _mutate(rid, lambda run, a: reviews.pull_back(run, a))


@bp.post("/api/v2/reviews/<rid>/certificates")
def v2_certificate(rid: str) -> ResponseReturnValue:
    """Body ``{kind, date?, details?, remark?}``; kinds in ``GET /api/v2/roles`` -> ``certificates``."""
    b = _body()
    return _mutate(rid, lambda run, a: reviews.record_certificate(run, a, str(b.get("kind", "")), b))


@bp.post("/api/v2/reviews/<rid>/compliance")
def v2_compliance(rid: str) -> ResponseReturnValue:
    """Body ``{revision?, documents?}``: the Project Director records the consultant's revised documents."""
    b = request.get_json(silent=True) or {}
    return _mutate(rid, lambda run, a: reviews.record_compliance(run, a, b))


# --------------------------------------------------------------------------------------------------- history and data


@bp.get("/api/v2/reviews/<rid>/history")
def v2_history(rid: str) -> ResponseReturnValue:
    """Review record with filters (HIS-04): ``observation, role, person, event (comma list), level, since, until,
    decisions_only=1, mine=1 (since my last remark), order=oldest|newest``. Includes the record check (HIS-02/03)."""
    run = load_run_ro(rid)
    a = request.args
    actor = current_actor()
    evs = trail.select(
        trail.events(run),
        observation=a.get("observation"),
        role=a.get("role"),
        person=a.get("person"),
        what=[w for w in a.get("event", "").split(",") if w] or None,
        level=a.get("level", type=int),
        since=a.get("since"),
        until=a.get("until"),
        decisions_only=a.get("decisions_only") in ("1", "true"),
        since_my_last=actor.who()["login"] if (actor and a.get("mine") in ("1", "true")) else None,
    )
    out = [trail.public(e) for e in evs]
    if a.get("order", "oldest") == "newest":
        out.reverse()
    return jsonify({"events": out, "total": len(trail.events(run)), "record_check": trail.verify(run),
                    "levels": [{"n": n, **v} for n, v in roles.LEVELS.items()]})


@bp.get("/api/v2/reviews/<rid>/refs/<ref_id>")
def v2_ref(rid: str, ref_id: str) -> ResponseReturnValue:
    """One SourceRef by id (for deep links ``?src=r_0001``)."""
    run = load_run_ro(rid)
    ref = (reviews.adapt(run).get("refs") or {}).get(ref_id)
    if not ref:
        for o in run.get("officer_observations") or []:
            ref = next((r for r in o["refs"] if r["ref_id"] == ref_id), ref)
    if not ref:
        return {"error": "That source reference was not found.", "code": "not_found"}, 404
    return jsonify(ref)


def _page_boxes(run: Dict[str, Any], doc_id: str, page: int, hl: List[str]) -> List[Dict[str, Any]]:
    """Boxes for the requested refs that lie on this document page, numbered in request order."""
    refs = dict(reviews.adapt(run).get("refs") or {})
    for o in run.get("officer_observations") or []:
        refs.update({r["ref_id"]: r for r in o.get("refs") or []})
    boxes = []
    for i, rid_ in enumerate(hl):
        r = refs.get(rid_)
        if r and r.get("doc_id") == doc_id and r.get("page") == page and r.get("bbox"):
            boxes.append({"box": list(r["bbox"]), "role": "quote" if i == 0 else "reference"})
    return boxes


@bp.get("/api/v2/reviews/<rid>/pages/<doc_id>/<int:page>")
def v2_page(rid: str, doc_id: str, page: int) -> ResponseReturnValue:
    """One page of a review document as an image, optionally with the quoted text of the given refs boxed.

    A plain page (no ``hl``) is answered as WebP when the client accepts it (the smaller of lossless and quality 70,
    prepared ahead of time into :data:`server.pagecache.DISK` by ``python -m server.prepare``; ``X-Page-Cache`` says
    ``hit`` or ``render``), else as PNG. A boxed page is always PNG. ``Vary: Accept``; the ETag differs per format.

    Query: ``w`` width in pixels, snapped up to one of :data:`PAGE_WIDTHS` (default 900); ``hl`` comma list of ref ids
    (the first is the quote, the rest are drawn as references; refs on other pages are ignored). The document must
    belong to this review (the run gate has already checked the caller may read it), and the caller must be signed in:
    the showcase is readable without sign-in, but its source pages are not redistributed to anonymous callers.
    Renders run under the process-wide pdfium lock; boxed and PNG renders are kept in :data:`server.pagecache.CACHE`;
    renders that are not yet prepared are rate limited per client (:func:`server.ratelimit.render_rule`). The response
    has a strong ETag and ``Cache-Control: private, max-age=3600``, so a repeat request is answered from the browser
    cache or with ``304``.

    Returns:
        ``image/webp`` or ``image/png``; 401 ``auth_required``; 429 ``rate_limited``; 404 ``not_found`` (document not in this review),
        404 ``dataset_missing``, 400 bad page.
    """
    from .. import auth, dataset, ratelimit
    from ..report import render
    from .state import doc_for

    if not current_actor():
        return {"error": "Sign in to open source pages.", "code": "auth_required"}, 401
    run = load_run_ro(rid)
    docs = {d["id"]: d for d in reviews.adapt(run).get("documents") or []}
    if doc_id not in docs:
        return {"error": "That document is not part of this review.", "code": "not_found"}, 404
    asked = request.args.get("w", 900, type=int) or 900
    width = next((w for w in PAGE_WIDTHS if w >= asked), PAGE_WIDTHS[-1])
    hl = [x for x in (request.args.get("hl") or "").split(",") if x][:PAGE_MAX_HL]
    boxes = _page_boxes(run, doc_id, page, hl)
    if dataset.known(doc_id):
        path = dataset.path_of(doc_id)
        if path is None:
            return {"error": "The source document is not available on this server. The quoted text is shown beside the "
                    "page; ask the Administrator to set DRISHTI_DATASET_DIR.", "code": "dataset_missing"}, 404
        if dataset.doc(doc_id).get("kind") != "pdf":
            return {"error": "This document is not a PDF; open it in the cell, slide or point viewer.", "code": "bad_request"}, 400
        version = (doc_id, path.stat().st_mtime)
        draw = functools.partial(dataset.render_pdf, path, page, width, boxes)
        draw_plain = functools.partial(dataset.render_webp, path, page, width)
    else:
        d = doc_for(doc_id)
        if page < 1 or page > int(d.get("npages", 0) or 0):
            return {"error": f"This document has {d.get('npages', 0)} page(s); page {page} does not exist.", "code": "bad_request"}, 400
        version = (doc_id, d.get("sha") or d.get("path"))
        draw = functools.partial(render.render_page, d, page, width, boxes=boxes)
        draw_plain = functools.partial(render.render_page, d, page, width, boxes=[])
    fmt = "webp" if not boxes and "image/webp" in (request.headers.get("Accept") or "") else "png"
    etag = pagecache.page_key(version, page, width, boxes, fmt)
    if etag in request.if_none_match:
        r = make_response("", 304)
    elif fmt == "webp":
        prepared = pagecache.DISK.get(version, page, width) is not None
        if not prepared:
            ok, wait = ratelimit.hit(ratelimit.render_rule(), auth.client_key())
            if not ok:
                return {"error": f"Too many page images in a minute. Try again in {wait} seconds.", "code": "rate_limited"}, 429, {"Retry-After": str(wait)}
        try:
            body, prepared = pagecache.DISK.get_or_render(version, page, width, _webp_drawer(doc_id, page, width, draw_plain))
        except ValueError as e:
            return {"error": str(e), "code": "bad_request"}, 400
        r = make_response(body)
        r.mimetype = "image/webp"
        r.headers["X-Page-Cache"] = "hit" if prepared else "render"
    else:
        if not pagecache.CACHE.has(etag):
            ok, wait = ratelimit.hit(ratelimit.render_rule(), auth.client_key())
            if not ok:
                return {"error": f"Too many page images in a minute. Try again in {wait} seconds.", "code": "rate_limited"}, 429, {"Retry-After": str(wait)}
        try:
            etag, png = pagecache.CACHE.get_or_render(version, page, width, boxes, draw)
        except ValueError as e:
            return {"error": str(e), "code": "bad_request"}, 400
        r = make_response(png)
        r.mimetype = "image/png"
    r.set_etag(etag)
    r.headers["Cache-Control"] = f"private, max-age={PAGE_MAX_AGE}"
    r.headers["Vary"] = "Accept, Authorization"
    return r


def _webp_drawer(doc_id: str, page: int, width: int, draw_plain: Callable[[], bytes]) -> Callable[[], bytes]:
    """The function that renders one plain page as WebP: pdfium straight to WebP for the dataset, else PNG converted."""
    from .. import dataset

    if dataset.known(doc_id):
        return draw_plain

    def convert() -> bytes:
        """Render the PNG of an uploaded document's page and re-encode it as WebP."""
        import io

        from PIL import Image

        return dataset.encode_webp(Image.open(io.BytesIO(draw_plain())).convert("RGB"))

    return convert


# --------------------------------------------------------------------------------------------------- evaluator sample


def _allow_new_copy() -> None:
    """Refuse (``ReviewError`` code ``rate_limited``) when this address has started too many new sample copies this hour.

    Counted per client address (not per visitor id, which a script can change every request), only when a copy is actually made:
    a visitor who comes back to their copy costs nothing. The limit (``SAMPLE_NEW_PER_IP_HOUR``, 6: an evaluator copy plus the four
    levels) keeps one address from filling the store, and with eviction by last activity it cannot push out anybody's review.
    """
    from .. import ratelimit

    try:
        key = "ip:" + auth.client_ip()
    except RuntimeError:  # no request (a maintenance script)
        return
    ok, wait = ratelimit.hit(("sample_new", max(1, int(config.SAMPLE_NEW_PER_IP_HOUR * config.RATE_LIMIT_SCALE)), 3600), key)
    if not ok:
        minutes = max(1, (wait + 59) // 60)
        raise reviews.ReviewError(f"This address has started its limit of {config.SAMPLE_NEW_PER_IP_HOUR} new sample reviews this hour. "
                                  f"Your existing review is kept; try again in about {minutes} minute(s).", "rate_limited")


def ensure_sample(actor) -> Dict[str, Any]:
    """Create the evaluator's own copy of the NH-753B sample once (Q-17). Returns ``{review_id, created}``."""
    from .. import showcase

    with _SAMPLE_LOCK:
        rid = access.sample_id(actor.key)
        if rid:
            return {"review_id": rid, "created": False}
        src = showcase.source()
        if not src:
            raise reviews.ReviewError("The sample review is not installed on this server.", "not_found")
        _allow_new_copy()
        run = clone.make_sample_copy(src, "evaluator", actor.key)
        with run_lock(run["id"]):
            save_run(run["id"], run)
        retention.prune_samples()  # every new copy pays for the surplus ones (disk stays bounded)
        return {"review_id": run["id"], "created": True}


def ensure_role_copy(role_id: str, key: str) -> Optional[str]:
    """The signed-in role's own demonstration copy of the sample, made once per visitor and level (R-EVAL).

    The copy sits at the role's level with labelled demonstration movements behind it (:func:`server.clone.make_demo_copy`).
    Roles outside the four levels (Chairman, Administrator) get none: the Chairman's desk lists what is reserved to the
    Authority, else its empty state. Returns the review id or None.
    """
    from .. import showcase

    level = (roles.get(role_id) or {}).get("level")
    if not level or not key:
        return None
    with _SAMPLE_LOCK:
        rid = access.demo_copy_id(key, level)
        if rid:
            return rid
        src = showcase.source()
        if not src:
            return None
        _allow_new_copy()
        run = clone.make_demo_copy(src, key, level)
        with run_lock(run["id"]):
            save_run(run["id"], run)
        retention.prune_samples()
        return run["id"]


def ensure_view_copy(actor) -> Optional[str]:
    """The evaluator's copy to show while acting as ``actor.role_id`` (R-EVAL, one guided route through four levels).

    The base sample when the file is at the role's level; otherwise the evaluator's own demonstration copy at that
    level (made once, with labelled demonstration movements behind it). Roles outside the four levels use the base copy.
    """
    from .. import showcase

    base = ensure_sample(actor)["review_id"]
    level = (roles.get(actor.role_id) or {}).get("level")
    if not level:
        return base
    with _SAMPLE_LOCK:
        rid = access.view_copy_id(actor.key, actor.role_id)
        m = access.meta(base)
        if rid == base and not (m and m["current"] + 1 == level):
            src = showcase.source()
            if not src:
                return base
            _allow_new_copy()
            run = clone.make_demo_copy(src, actor.key, level, evaluator=True)
            with run_lock(run["id"]):
                save_run(run["id"], run)
            retention.prune_samples()
            rid = run["id"]
        if rid != base:
            _carry_judgements(base, rid, level)
        return rid


def _carry_judgements(base_id: str, view_id: str, level: int) -> None:
    """Bring the judgements the evaluator has recorded below ``level`` (on the working copy) into this level's view copy."""
    with run_lock(view_id):
        view = load_run(view_id)
        added = reviews.carry_decisions(load_run_ro(base_id), view, level)
        for lv in range(1, level):  # and what was decided in the evaluator's own copies of the levels below
            other = access.demo_copy_id(view.get("owner_key"), lv, evaluator=True)
            if other and other != view_id:
                added += reviews.carry_decisions(load_run_ro(other), view, level)
        if added:
            save_run(view_id, view)


@bp.post("/api/v2/sample")
def v2_sample() -> ResponseReturnValue:
    """Evaluator only: return (creating once) the caller's own copy of the sample review."""
    actor = current_actor()
    if not actor or not actor.evaluator:
        return {"error": "The sample review is available in evaluator mode only.", "code": "forbidden"}, 403
    try:
        return jsonify(ensure_sample(actor))
    except reviews.ReviewError as e:
        return {"error": e.message, "code": e.code}, 404


@bp.post("/api/v2/sample/reset")
def v2_sample_reset() -> ResponseReturnValue:
    """Evaluator only (CNF-30): archive the current copy (logged in its record) and start a fresh one."""
    actor = current_actor()
    if not actor or not actor.evaluator:
        return {"error": "The sample review is available in evaluator mode only.", "code": "forbidden"}, 403
    old = access.sample_id(actor.key)
    for lv in (2, 3, 4, 1):  # the per-level view copies go with the base copy
        vid_ = access.demo_copy_id(actor.key, lv, evaluator=True)
        if vid_:
            with run_lock(vid_):
                vr = load_run(vid_)
                vr["archived"] = True
                save_run(vid_, vr)
    if old:
        with run_lock(old):
            run = load_run(old)
            trail.append(run, "sample_reset", actor.who(), action_text="reset the sample review")
            run["archived"] = True
            trail.append(run, "archived", actor.who(), before={"archived": False}, after={"archived": True}, action_text="archived the review")
            save_run(old, run)
    try:
        out = ensure_sample(actor)
        out = {**out, "review_id": ensure_view_copy(actor) or out["review_id"]}
    except reviews.ReviewError as e:
        return {"error": e.message, "code": e.code}, 404
    return jsonify({**out, "previous": old})
