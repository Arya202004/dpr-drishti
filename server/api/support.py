"""Supporting documents: upload/delete, cross-validation and optional drawing OCR.

@module   server.api.support
@layer    api
@stability stable

Two explicit steps keep the officer in control: (1) register and read supporting documents,
(2) cross-validate them against the technical schedules and the DPR. Nothing runs automatically.
"""

from __future__ import annotations


from flask.typing import ResponseReturnValue
from flask import Blueprint, request

from .. import jobs, officers
from ..profile import load_profile
from ..verify.cross import cross_validate
from .state import (
    SUPPORT_EXT,
    UploadError,
    check_batch,
    ingest_support,
    load_run,
    owner_ctx,
    run_lock,
    save_run,
    save_upload,
)

bp = Blueprint("support", __name__)


@bp.post("/api/runs/<rid>/support")
def support_add(rid: str) -> ResponseReturnValue:
    """Step 1: register and read supporting documents.

    Form: ``category`` (schedules|drawings|boq|alignment|reports|other) and ``files``.
    Returns ``{job}``; 400 ``{error}`` for an unsupported type or no file.
    """
    cat = request.form.get("category", "other")
    saved = []
    try:
        check_batch([(f, SUPPORT_EXT, "a supporting document") for f in request.files.getlist("files")])
    except UploadError as e:
        return {"error": str(e), "code": "bad_file"}, e.status
    for f in request.files.getlist("files"):
        fid, dest = save_upload(f)
        saved.append((f.filename, dest))
    if not saved:
        return {"error": "No file received. Choose a file and try again.", "code": "bad_request"}, 400

    def work(prog):
        """Job body run by the job queue."""
        added = ingest_support(saved, cat, prog)
        with run_lock(rid):
            run = load_run(rid)
            run.setdefault("support", [])
            for s_ in added:
                if not any(s["id"] == s_["id"] and s["category"] == cat for s in run["support"]):
                    run["support"].append(s_)
            if run.get("cross"):
                run["cross_stale"] = True
            save_run(rid, run)
        return {"run_id": rid, "added": [x["name"] for x in added], "category": cat}

    return {"job": jobs.start("ingest", work)["id"]}


@bp.delete("/api/runs/<rid>/support/<docid>")
def support_del(rid: str, docid: str) -> ResponseReturnValue:
    """Remove a supporting document from the run (cross-validation becomes stale)."""
    with run_lock(rid):
        run = load_run(rid)
        run["support"] = [s for s in run.get("support", []) if s["id"] != docid]
        if run.get("cross"):
            run["cross_stale"] = True
        save_run(rid, run)
    return {"ok": True}


@bp.post("/api/runs/<rid>/cross-validate")
def cross_run(rid: str) -> ResponseReturnValue:
    """Step 2: compare every supporting document with the technical schedules and the DPR.

    Returns ``{job}``; on completion notifies all officers with the anomaly count.
    """
    prof = load_profile(load_run(rid)["profile_id"])
    oid, okey = owner_ctx()

    def work(prog):
        """Job body run by the job queue."""
        with run_lock(rid):
            run = cross_validate(load_run(rid), prof, prog)
            run["cross_stale"] = False
            save_run(rid, run)
        n = len([f for f in run["findings"] if f.get("scope") in ("cross", "supporting")])
        officers.notify(
            "cross",
            rid,
            f"Cross-validation against the technical schedules is complete: {n} anomalies / discrepancies reported.",
            to=[okey] if okey else [],
            by=oid,
        )
        return {"run_id": rid}

    return {"job": jobs.start("cross", work)["id"]}
