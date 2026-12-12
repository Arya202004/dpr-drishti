"""Run listing, retrieval, observation decisions, AI explanation and evidence page images.

@module   server.api.runs
@layer    api
@stability stable
"""

from __future__ import annotations

import io
import json
import shutil
import threading
import time
from typing import Any, Dict

from flask.typing import ResponseReturnValue
from flask import Blueprint, abort, jsonify, request, send_file

from .. import approval, config, retention
from ..llm import gemini as G
from ..report import render
from .state import current_officer, doc_for, llm_from_req, load_run, public_run, run_lock, run_path, save_run

bp = Blueprint("runs", __name__)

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
    """List the 30 most recent runs.

    Returns:
        A list of ``{id, created, profile, docs, stats, verdict, state}`` plus ``pinned``, ``showcase`` and
        ``ai_used`` flags.
    """
    out = []
    files = sorted((config.STORE / "runs").glob("*.json"), key=lambda p: -p.stat().st_mtime)[:30]
    for f in files:
        r = json.loads(f.read_text(encoding="utf-8"))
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

    Pinned and showcase analyses are protected (HTTP 403). Returns ``{ok, files_removed}``; 404 if unknown.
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


@bp.post("/api/runs/<rid>/findings/bulk")
def decision_bulk(rid: str) -> ResponseReturnValue:
    """One-click decision on many observations (for example confirm every pending Critical).

    Body: ``{ids:[...], decision:"accept"|"dismiss"|"", note?}``. Returns ``{ok, updated}``; 400 on a bad decision.
    """
    o, nm = current_officer()
    b = request.get_json(force=True)
    ids = set(b.get("ids") or [])
    d = b.get("decision", "")
    if d not in DECISION_STATUS:
        return {"error": "bad decision"}, 400
    n = 0
    with run_lock(rid):
        r = load_run(rid)
        for f in r["findings"]:
            if f["id"] in ids:
                f["decided_by"] = (o or {}).get("id", "")
                f["decided_name"] = nm
                f["decided_at"] = time.time()
                f["decision"] = d
                f["note"] = b.get("note", "bulk decision")
                f["status"] = DECISION_STATUS[d]
                n += 1
        save_run(rid, r)
    return {"ok": True, "updated": n}


@bp.patch("/api/runs/<rid>/findings/<fid>")
def decision(rid: str, fid: str) -> ResponseReturnValue:
    """Record an officer decision on one observation.

    Body: ``{decision:"accept"|"dismiss"|"", note?, escalate?:bool}``. ``escalate`` flags the item for the next
    approval level without deciding it. Returns ``{ok}``.
    """
    o, nm = current_officer()
    b = request.get_json(force=True)
    with run_lock(rid):
        r = load_run(rid)
        for f in r["findings"]:
            if f["id"] == fid:
                if "decision" in b or ("note" in b and "escalate" not in b):
                    f["decided_by"] = (o or {}).get("id", "")
                    f["decided_name"] = nm
                    f["decided_at"] = time.time()
                    f["decision"] = b.get("decision", "")
                    f["note"] = b.get("note", "")
                    f["status"] = DECISION_STATUS.get(b.get("decision", ""), f["status"])
                if "escalate" in b:
                    f["escalated"] = bool(b["escalate"])
                    f["escalated_by"] = (o or {}).get("id", "")
                    f["escalation_note"] = b.get("note", "")
        save_run(rid, r)
    return {"ok": True}


@bp.post("/api/runs/<rid>/findings/<fid>/explain")
def explain(rid: str, fid: str) -> ResponseReturnValue:
    """Add an optional AI-written explanation to one observation (Gemini; rules-only servers return 400).

    The generated text is kept only if every number in it occurs in the observation's evidence.
    """
    run = load_run(rid)
    f = next((x for x in run["findings"] if x["id"] == fid), None) or abort(404)
    g = llm_from_req()
    if not g.enabled:
        return {
            "error": "AI explanations are not configured on this server (set GEMINI_API_KEY). "
            "The rule-based review is unaffected."
        }, 400
    try:
        G.llm_explain(g, [f])
    except Exception as e:
        return {"error": "Gemini: " + str(e)[:200]}, 400
    if not f.get("ai_observation"):
        why = (
            g.errors[-1]
            if g.errors
            else "the generated text was rejected by the evidence check (it contained a figure not in the evidence)."
        )
        return {"error": "No AI review produced: " + why}, 400
    with run_lock(rid):
        run = load_run(rid)
        for x in run["findings"]:
            if x["id"] == fid:
                x.update({k: f[k] for k in f if k.startswith("ai_")})
        run.setdefault("llm", {})["ai_explained"] = True
        save_run(rid, run)
    return jsonify(f)


_RENDER_LOCK = threading.Lock()


@bp.post("/api/page")
def page_img() -> ResponseReturnValue:
    """Render one document page as PNG with evidence boxes.

    Body: ``{docid, page, width?=900, boxes?:[{box:[x0,y0,x1,y1], role}]}`` (box in PDF points).
    """
    b = request.get_json(force=True)
    d = doc_for(b["docid"])
    # pdfium is not thread-safe: concurrent renders crash the worker, so serialise them.
    with _RENDER_LOCK:
        png = render.render_page(d, int(b["page"]), int(b.get("width", 900)), boxes=b.get("boxes"))
    return send_file(io.BytesIO(png), mimetype="image/png")
