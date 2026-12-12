"""DPR upload → verification job, job polling and in-place re-verification.

@module   server.api.verify
@layer    api
@stability stable

Flow: ``POST /api/verify`` saves the uploads, queues a background job and returns ``{job}``; the UI polls
``GET /api/jobs/<id>`` until ``done``; the job result carries ``run_id``.
"""

from __future__ import annotations

import glob
import pathlib

from flask.typing import ResponseReturnValue
from flask import Blueprint, abort, request

from .. import config, jobs
from ..profile import ensure_baseline, load_profile
from ..verify.engine import verify as run_verify
from .state import (
    SCHEDULE_EXT,
    DPR_EXT,
    UploadError,
    check_upload,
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
        for f in request.files.getlist("files"):
            check_upload(f, DPR_EXT)
        for f in request.files.getlist("schedules"):
            check_upload(f, SCHEDULE_EXT)
    except UploadError as e:
        return {"error": str(e), "code": "bad_file"}, 400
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


@bp.post("/api/runs/<rid>/reverify")
def reverify(rid: str) -> ResponseReturnValue:
    """Re-run the DPR verification in place (for example after enabling a requirement pack).

    Keeps the run id, supporting documents, approval state and owner. Returns ``{job}``.
    """
    old = load_run(rid)
    prof = load_profile(old["profile_id"])
    llm = llm_from_req()
    oid, okey = old.get("owner"), old.get("owner_key") or old.get("owner")
    dpr = [d for d in old["docs"] if d.get("category", "dpr") == "dpr"]
    paths = [glob.glob(str(config.STORE / "uploads" / d["id"] / "*"))[0] for d in dpr]
    names = {p: d["name"] for p, d in zip(paths, dpr)}

    def work(prog):
        nid = run_verify(prof, paths, llm=llm, progress=prog, names=names)["id"]
        with run_lock(rid):
            new = load_run(nid)
            (config.STORE / "runs" / f"{nid}.json").unlink()
            new["id"] = rid
            for k in ("approval", "support", "owner", "owner_key", "pinned", "showcase"):
                if k in old:
                    new[k] = old[k]
            save_run(rid, new)
            if new.get("support"):
                from ..verify.cross import cross_validate

                cross_validate(load_run(rid), prof, prog)
        after_verify(rid, oid, okey, llm)
        return {"run_id": rid}

    return {"job": jobs.start("verify", work)["id"]}
