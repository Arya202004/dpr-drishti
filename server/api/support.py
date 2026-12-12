"""Supporting documents: upload/delete, cross-validation and optional drawing OCR.

@module   server.api.support
@layer    api
@stability stable

Two explicit steps keep the officer in control: (1) register and read supporting documents,
(2) cross-validate them against the technical schedules and the DPR. Nothing runs automatically.
"""

from __future__ import annotations

import pathlib

from flask.typing import ResponseReturnValue
from flask import Blueprint, request

from .. import jobs, officers
from ..cv import engines as cv_engines
from ..profile import load_profile
from ..verify.cross import cross_validate
from .state import (
    SUPPORT_EXT,
    UploadError,
    check_upload,
    doc_for,
    ingest_support,
    llm_from_req,
    load_run,
    owner_ctx,
    settle_ai,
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
        for f in request.files.getlist("files"):
            check_upload(f, SUPPORT_EXT)
    except UploadError as e:
        return {"error": str(e), "code": "bad_file"}, 400
    for f in request.files.getlist("files"):
        fid, dest = save_upload(f)
        saved.append((f.filename, dest))
    if not saved:
        return {"error": "No file received. Choose a file and try again.", "code": "bad_request"}, 400

    def work(prog):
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


@bp.post("/api/runs/<rid>/drawing-ocr")
def drawing_ocr(rid: str) -> ResponseReturnValue:
    """OCR the drawing sheets (opt-in, capped) and optionally read them with Gemini vision.

    Header ``X-CV-Engine`` (auto|edocr2|opencv-tesseract); body ``{limit?=8, all?}``. Returns ``{job}``.
    """
    run = load_run(rid)
    eng = request.headers.get("X-CV-Engine", "auto")
    b = request.get_json(silent=True) or {}
    limit = int(b.get("limit") or 8)
    ids = [d["id"] for d in run["docs"] if d.get("category") == "drawings" or b.get("all")]
    g0 = llm_from_req()  # built here: the job thread has no request to identify the visitor from

    def work(prog):
        res = {}
        for i, did in enumerate(ids):
            doc = doc_for(did)
            if doc["kind"] != "pdf":
                continue
            res[did] = cv_engines.ocr_document(
                doc,
                eng,
                limit,
                lambda s, p, m: prog("ocr", (i + p) / max(1, len(ids)), f"{doc['name'][:30]} · {m}"),
            )
            g = g0
            if g.enabled:
                ai = cv_engines.ai_read_document(
                    doc,
                    g,
                    6,
                    lambda s, p, m: prog("ai", (i + p) / max(1, len(ids)), f"{doc['name'][:30]} · {m}"),
                )
                settle_ai(g)
                if ai:
                    with run_lock(rid):
                        r2 = load_run(rid)
                        r2.setdefault("drawing_ai", {})[did] = ai
                        r2["cross_stale"] = True
                        save_run(rid, r2)
        return {
            "run_id": rid,
            "engines": sorted({r["engine"] for r in res.values()}),
            "errors": [e for r in res.values() for e in r["errors"]],
        }

    return {"job": jobs.start("ocr", work)["id"]}
