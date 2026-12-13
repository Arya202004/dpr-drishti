"""DPR upload → verification job, job polling and in-place re-verification.

@module   server.api.verify
@layer    api
@stability stable

Flow: ``POST /api/verify`` saves the uploads, queues a background job and returns ``{job}``; the UI polls
``GET /api/jobs/<id>`` until ``done``; the job result carries ``run_id``.
"""

from __future__ import annotations


from flask.typing import ResponseReturnValue
from flask import Blueprint, abort, request

from .. import jobs
from ..profile import ensure_baseline, load_profile
from ..verify.engine import verify as run_verify
from .state import (
    SCHEDULE_EXT,
    DPR_EXT,
    UploadError,
    check_batch,
    after_verify,
    cross_validate_run,
    ingest_support,
    llm_from_req,
    load_run,
    owner_ctx,
    run_lock,
    save_run,
    save_upload,
)

bp = Blueprint("verify", __name__)


@bp.post("/api/verify")
def verify_create() -> ResponseReturnValue:
    """Start a DPR verification.

    Form: ``files`` (one or more DPR PDFs/DOCX), optional ``schedules`` (technical schedules, XLSX/PDF/DOCX/CSV)
    and ``profile`` id (defaults to the built-in baseline).

    Returns:
        ``{job}``. 400 when no DPR file is sent or a schedule has an unsupported type.
    """
    pid = request.form.get("profile") or ensure_baseline()
    ensure_baseline()
    prof = load_profile(pid)
    paths, names = [], {}
    try:
        check_batch([(f, DPR_EXT, "a DPR file") for f in request.files.getlist("files")]
                    + [(f, SCHEDULE_EXT, "a technical schedule") for f in request.files.getlist("schedules")])
    except UploadError as e:
        return {"error": str(e), "code": "bad_file"}, e.status
    for f in request.files.getlist("files"):
        fid, dest = save_upload(f)
        paths.append(dest)
        names[str(dest)] = f.filename
    if not paths:
        return {"error": "Choose at least one DPR file (PDF or DOCX) to analyse.", "code": "bad_request"}, 400
    sched = []
    for f in request.files.getlist("schedules"):
        fid, dest = save_upload(f)
        sched.append((f.filename, dest))
    llm = llm_from_req()
    oid, okey = owner_ctx()

    def work(prog):
        """Job body run by the job queue."""
        sc = 0.6 if sched else 1.0  # verification takes the first 60 % of the bar when schedules follow
        rid = run_verify(prof, paths, llm=llm, progress=lambda st, p, m="": prog(st, p * sc, m), names=names)[
            "id"
        ]
        if sched:
            try:
                added = ingest_support(
                    sched, "schedules", lambda st, p, m="": prog("sched", 0.6 + 0.1 * p, m), 0.0, 1.0
                )
                with run_lock(rid):
                    run = load_run(rid)
                    run["support"] = added
                    save_run(rid, run)
                    cross_validate_run(rid, prof, prog, 0.7, 1.0)
            except Exception as e:
                prog("sched", 1.0, "Technical schedules could not be processed: " + str(e)[:120])
        after_verify(rid, oid, okey, llm)
        return {"run_id": rid}

    return {"job": jobs.start("verify", work)["id"]}


@bp.get("/api/jobs/<jid>")
def job(jid: str) -> ResponseReturnValue:
    """Poll a background job.

    Returns:
        ``{id, kind, stage, pct, msg, log, result, error, done, queue_pos}``; 404 for an unknown id.
        ``queue_pos`` > 0 means the job is waiting for a free worker slot.
    """
    J = jobs.JOBS.get(jid) or abort(404)
    return {
        k: J[k] for k in ("id", "kind", "stage", "pct", "msg", "log", "result", "error", "done", "queue_pos")
    }
