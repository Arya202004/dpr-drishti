"""Recording receipt of a submission and checking it (B14): the upload flow of the Project Director.

@module   server.submissions
@layer    domain
@stability stable

``receive`` validates the receipt form, saves the files, and starts one background job that (1) reads the documents,
(2) extracts values, (3) runs the rule-based checks of :mod:`server.verify.engine`, (4) cross-checks the supporting
documents, (5) finds the project cost and sets the grading basis (:mod:`server.grading`), and (6) records the receipt in
the review record and puts the review in the Project Director's Inbox. The language model is used only on the uploaded
documents and only within the caller's daily allowance (:func:`server.api.state.llm_from_req`); the NH-753B sample is
never sent to it.
"""

from __future__ import annotations

import dataclasses
import datetime as _dt
import threading
import time
import uuid
from typing import Any, Dict, List, Optional, Tuple

from . import config, grading, jobs, reviews, roles, trail
from .api import state
from .intel.analyze import analyze_cached
from .ingest import ingest_file
from .llm import allowance
from .profile import ensure_baseline, load_profile
from .verify.engine import verify as run_verify

MAX_FILES = 12
#: Stage ids offered on the receipt form, in the order of the RFP (the stage name is the key of ``REVIEW_WINDOWS``).
STAGES = ["Inception", "Feasibility", "LA and Clearances I", "DPR", "Technical Schedules"]
#: id -> (label, engine category, accepted extensions)
DOCUMENT_ROLES: Dict[str, Tuple[str, str, Tuple[str, ...]]] = {
    "dpr_main": ("DPR main report", "dpr", state.DPR_EXT),
    "schedules": ("Technical schedules", "schedules", state.SCHEDULE_EXT),
    "drawings": ("Drawings", "drawings", state.SUPPORT_EXT),
    "boq": ("Bill of quantities", "boq", state.SCHEDULE_EXT),
    "alignment": ("Alignment (KMZ or KML)", "alignment", (".kmz", ".kml", ".dxf")),
    "reports": ("Other report", "reports", state.SUPPORT_EXT),
}
#: Progress stages shown on the check page (PRG-02), each with the fraction of the job at which it starts.
PROGRESS = [("read", "Reading documents", 0.0), ("extract", "Extracting values", 0.15), ("checks", "Running checks", 0.35),
            ("cross", "Comparing documents", 0.7), ("grade", "Grading", 0.9), ("record", "Recording the review", 0.97)]


class SubmissionError(ValueError):
    """A correctable problem with the receipt form (HTTP 400); ``code`` is the contract's error code."""

    def __init__(self, code: str, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.code, self.status = code, status


@dataclasses.dataclass
class Submission:
    """In-memory record of one receipt being checked (the review itself is stored on disk)."""

    id: str
    job_id: str
    owner_key: str
    documents: List[Dict[str, str]]
    partial: List[Dict[str, str]]
    llm: Any
    started: float


_SUBMISSIONS: Dict[str, Submission] = {}
#: A submission's progress is kept for a day and for at most this many receipts; older ones are dropped (the review is on disk).
KEEP_SECS, KEEP_MAX = 24 * 3600, 500
_LOCK = threading.Lock()


def _expire(now: float) -> None:
    """Drop the progress records that are a day old or beyond the newest ``KEEP_MAX`` (caller holds the lock)."""
    for sid in [k for k, v in _SUBMISSIONS.items() if now - v.started > KEEP_SECS]:
        del _SUBMISSIONS[sid]
    for sid in sorted(_SUBMISSIONS, key=lambda k: _SUBMISSIONS[k].started)[:max(0, len(_SUBMISSIONS) - KEEP_MAX)]:
        del _SUBMISSIONS[sid]


def options() -> Dict[str, Any]:
    """Receipt form options (UPL-03, UPL-04, UPL-11)."""
    return {
        "stages": [{"id": s, "label": s, "windows": {d: roles.REVIEW_WINDOWS.get((s, d)) for d in ("draft", "final")}} for s in STAGES],
        "document_roles": [{"id": k, "label": v[0], "category": v[1]} for k, v in DOCUMENT_ROLES.items()],
        "max_files": MAX_FILES,
        "max_file_mb": config.MAX_FILE_MB,
        "max_upload_mb": config.MAX_UPLOAD_MB,
        "max_pdf_pages": config.MAX_PDF_PAGES,
        "window_basis": roles.WINDOW_BASIS,
    }


def _date(text: str, today: Optional[_dt.date] = None) -> _dt.date:
    try:
        d = _dt.date.fromisoformat(text)
    except ValueError:
        raise SubmissionError("bad_date", "Enter the date of receipt as day, month and year.")
    if d > (today or trail.now_utc().astimezone(trail.IST).date()):
        raise SubmissionError("bad_date", "The date of receipt cannot be in the future.")
    return d


def window(stage: str, draft_final: str, received: str) -> Dict[str, Any]:
    """Review window for the form's "Review window" line: ``{days, due, due_utc, basis}`` (UPL-07)."""
    days = roles.REVIEW_WINDOWS.get((stage, draft_final))
    if days is None:
        raise SubmissionError("bad_request", "Choose a stage and draft or final.")
    start = _dt.datetime.combine(_date(received), _dt.time(9, 0), tzinfo=trail.IST).astimezone(_dt.timezone.utc)
    due = trail.iso_utc(start + _dt.timedelta(days=days - 1))
    return {"days": days, "due": trail.fmt_ist(due, False), "due_utc": due, "basis": roles.WINDOW_BASIS}


def receive(form: Any, files: List[Any], role_ids: List[str], actor: reviews.Actor) -> Dict[str, Any]:
    """Validate the receipt, save the files and start the check job.

    Args:
        form: Form fields ``nh, section, stage, draft_final, revision, received, efile_no``.
        files: Uploaded files (:class:`werkzeug.datastructures.FileStorage`).
        role_ids: Document role id of each file, same order.
        actor: The Project Director recording the receipt.

    Returns:
        The 202 body: ``{submission_id, job, window, documents, ai}``.

    Raises:
        SubmissionError: for every correctable problem (``dpr_required``, ``bad_file``, ``bad_stage``, ``bad_date``,
            ``too_many_files``, ``bad_request``).
    """
    stage, df = form.get("stage", "DPR"), form.get("draft_final", "draft")
    if stage not in STAGES or df not in ("draft", "final") or (stage, df) not in roles.REVIEW_WINDOWS:
        raise SubmissionError("bad_stage", "Choose a stage and draft or final.")
    win = window(stage, df, form.get("received", ""))
    nh, section = form.get("nh", "").strip()[:40], form.get("section", "").strip()[:200]
    if not nh:
        raise SubmissionError("bad_request", "Enter the national highway number.")
    if not 0 < len(files) <= MAX_FILES:
        raise SubmissionError("too_many_files" if files else "dpr_required", f"Send between 1 and {MAX_FILES} files." if files else "Add the DPR main report.")
    if len(role_ids) != len(files) or any(r not in DOCUMENT_ROLES for r in role_ids):
        raise SubmissionError("bad_request", "Choose the document type of every file.")
    if "dpr_main" not in role_ids:
        raise SubmissionError("dpr_required", "Add the DPR main report.")
    try:
        state.check_batch([(f, DOCUMENT_ROLES[r][2], f"the {DOCUMENT_ROLES[r][0].lower()}") for f, r in zip(files, role_ids)])
    except state.UploadError as e:
        raise SubmissionError("bad_file", str(e), e.status)
    saved = []
    for f, r in zip(files, role_ids):
        _fid, dest = state.save_upload(f)
        saved.append((f.filename, dest, r))
    llm = state.llm_from_req()
    meta = {"nh": nh, "section": section, "stage": stage, "draft_final": df, "revision": form.get("revision", "R1").strip()[:20] or "R1",
            "received": form.get("received", ""), "efile_no": form.get("efile_no", "").strip()[:60]}
    sub = Submission(uuid.uuid4().hex[:12], "", actor.key or "", [{"name": n, "role": r, "status": "received"} for n, _d, r in saved], [], llm, time.time())

    def work(prog: Any) -> Dict[str, Any]:
        """Job body run by the job queue."""
        return _check(sub, meta, saved, actor, prog)

    sub.job_id = jobs.start("verify", work)["id"]
    with _LOCK:
        _SUBMISSIONS[sub.id] = sub
        _expire(time.time())
    return {"submission_id": sub.id, "job": sub.job_id, "window": win, "documents": sub.documents,
            "ai": {"enabled": bool(config.GEMINI_KEY) or config.MOCK_LLM, "allowance_left": allowance.remaining(actor.key, state.auth.client_ip())}}


def _check(sub: Submission, meta: Dict[str, str], saved: List[Tuple[str, Any, str]], actor: reviews.Actor, prog: Any) -> Dict[str, Any]:
    ensure_baseline()
    prof = load_profile(ensure_baseline())
    main = [(n, d) for n, d, r in saved if r == "dpr_main"]
    names = {str(d): n for n, d in main}
    rid = run_verify(prof, [d for _n, d in main], llm=sub.llm, progress=lambda st, p, m="": prog(st, p * 0.6, m), names=names)["id"]
    support = [(n, d, DOCUMENT_ROLES[r][1]) for n, d, r in saved if r != "dpr_main"]
    added: List[Dict[str, Any]] = []
    for cat in sorted({c for _n, _d, c in support}):
        part = [(n, d) for n, d, c in support if c == cat]
        try:
            added += state.ingest_support(part, cat, lambda st, p, m="": prog("ingest", 0.6 + 0.1 * p, m), 0.0, 1.0)
        except RuntimeError as e:
            sub.partial += [{"name": n, "reason": str(e)[:160]} for n, _d in part]
    cost = _cost(main)
    with state.run_lock(rid):
        run = state.load_run(rid)
        run.update({"stage": meta["stage"], "draft_final": meta["draft_final"], "revision": meta["revision"],
                    "stage_label": f"{'Draft' if meta['draft_final'] == 'draft' else 'Final'} {meta['stage']}",
                    "project": grading.project_record(meta["nh"], meta["section"], cost),
                    "submission": {"id": sub.id, "efile_no": meta["efile_no"], "received": meta["received"]}})
        if added:
            run["support"] = added
        state.save_run(rid, run)
        if added:
            state.cross_validate_run(rid, prof, prog, 0.7, 0.9)
    state.after_verify(rid, actor.role_id, actor.key, sub.llm)
    prog("grade", 0.92, "Grading")
    with state.run_lock(rid):
        run = state.load_run(rid)
        start = _dt.datetime.combine(_date(meta["received"]), _dt.time(9, 0), tzinfo=trail.IST).astimezone(_dt.timezone.utc)
        reviews.init_workflow(run, start, actor.who())
        state.save_run(rid, run)
    prog("record", 1.0, "Recorded")
    return {"run_id": rid}


def _cost(main: List[Tuple[str, Any]]) -> Optional[Dict[str, Any]]:
    facts: List[Dict[str, Any]] = []
    for n, d in main:
        try:
            doc = ingest_file(d, n)
            facts += [{**f, "doc_id": doc["id"]} for f in analyze_cached(doc)["facts"]]
        except Exception:
            continue
    return grading.cost_of(facts)


def progress(sid: str, owner_key: str) -> Optional[Dict[str, Any]]:
    """The check page's state for submission ``sid`` (None when unknown or not the caller's)."""
    with _LOCK:
        sub = _SUBMISSIONS.get(sid)
    if not sub or sub.owner_key != (owner_key or ""):
        return None
    j = jobs.JOBS.get(sub.job_id)
    if not j:
        return None
    pct = float(j["pct"])
    n = max(i for i, (_k, _l, at) in enumerate(PROGRESS, 1) if pct >= at or i == 1)
    state_ = "failed" if j["error"] else "done" if j["done"] else "running" if j["stage"] != "queued" else "queued"
    elapsed = time.time() - j["t0"]
    eta = None if pct < 0.05 or j["done"] else max(1, round(elapsed * (1 - pct) / pct / 60))
    rid = (j["result"] or {}).get("run_id") if j["done"] and not j["error"] else None
    return {
        "state": state_,
        "stage": {"n": n, "of": len(PROGRESS), "id": PROGRESS[n - 1][0], "label": PROGRESS[n - 1][1]},
        "stages": [{"n": i, "id": k, "label": lab, "state": "done" if i < n or state_ == "done" else "current" if i == n else "todo"}
                   for i, (k, lab, _at) in enumerate(PROGRESS, 1)],
        "document": j["msg"] or None, "page": None, "pages": None, "eta_min": eta, "queue_pos": j["queue_pos"], "pct": round(pct, 3),
        "review_id": rid, "error": j["error"], "partial": sub.partial, "leave_note": True,
        "ai": {"used": int(getattr(sub.llm, "calls", 0) or 0) > 0, "calls": int(getattr(sub.llm, "calls", 0) or 0)},
    }
