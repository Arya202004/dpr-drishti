"""Idempotent sample run and one-click approval-queue seeding.

@module   server.api.sample
@layer    api
@stability stable

Two evaluator-friendly behaviours that must not live in the demo endpoint itself:

* ``POST /api/demo`` is intercepted *before* it runs: if this store already holds a sample run, the request returns
  a finished job pointing at it (``result.reused = true``), so repeated clicks never fill the queue and history
  with copies. ``{"new": true}`` (or ``?new=1``) forces a fresh analysis.
* ``POST /api/approval/seed-sample`` (token required) clones the saved sample analysis into the caller's own queue at
  the caller's approval level, with the earlier levels marked as simulated, so an evaluator who signs in at Level 3
  or 4 immediately has something to decide. Idempotent per officer.
"""

from __future__ import annotations

import copy
import json
import pathlib
import threading
import time
import uuid
from typing import Any, Dict, Optional

from flask import Blueprint, jsonify, request
from flask.typing import ResponseReturnValue

from .. import approval, config, jobs
from ..ingest import file_id
from .state import current_officer, run_lock, save_run

bp = Blueprint("sample", __name__)
_SEED_LOCK = threading.Lock()
DEMO_DIR = pathlib.Path(__file__).resolve().parent.parent / "demo"
SOURCE_ID = "0a11ca5e01"  # the saved, decision-free sample analysis (see server/showcase)


def _runs():
    """Yield ``(path, run)`` for every readable stored run, newest first."""
    files = sorted((config.STORE / "runs").glob("*.json"), key=lambda p: -p.stat().st_mtime)
    for f in files:
        try:
            yield f, json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue


def existing_sample() -> Optional[str]:
    """Return the id of this store's own sample run (not a pinned snapshot, not a seeded copy), or None."""
    demo = DEMO_DIR / "demo_dpr.pdf"
    if not demo.exists():
        return None
    sample_id = file_id(demo)  # uploads are content-addressed, so the sample's document id is its file id
    for _f, r in _runs():
        if r.get("showcase") or r.get("seeded"):
            continue
        if any(d.get("id") == sample_id for d in r.get("docs", [])):
            return r["id"]
    return None


@bp.before_app_request
def reuse_sample() -> Optional[ResponseReturnValue]:
    """Short-circuit ``POST /api/demo`` when a sample run already exists and a new one was not requested."""
    if request.method != "POST" or request.path != "/api/demo":
        return None
    body = request.get_json(silent=True) or {}
    if body.get("new") or request.args.get("new") in ("1", "true"):
        return None
    rid = existing_sample()
    if not rid:
        return None
    return jsonify({"job": jobs.finished("verify", {"run_id": rid, "reused": True})["id"]})


def _source() -> Optional[Dict[str, Any]]:
    """The saved, decision-free sample analysis: the known snapshot id, else any pinned run with an empty log."""
    for _f, r in _runs():
        if r["id"] == SOURCE_ID or (r.get("showcase") and not (r.get("approval") or {}).get("log") and r.get("support")):
            return r
    return None


def _seed_run(o: Dict[str, Any], name: str) -> Dict[str, Any]:
    """Build the officer's seeded copy of the sample, positioned at the officer's own level."""
    src = _source()
    run = copy.deepcopy(src)
    for k in ("pinned", "showcase", "showcase_version", "showcase_note"):
        run.pop(k, None)
    rid = uuid.uuid4().hex[:10]
    run.update(
        {
            "id": rid,
            "seeded": True,
            "seeded_for": o["id"],
            "owner": o["id"],
            "created": time.strftime("%Y-%m-%d %H:%M"),
            "showcase_title": "Sample DPR - seeded into your queue",
        }
    )
    for f in run["findings"]:  # earlier levels' work is simulated and labelled as such
        f.pop("decision", None)
        if f["severity"] == "Critical" and o["stage_idx"] > 0:
            f.update({"decision": "accept", "status": "Accepted by officer", "decided_by": "sample-seed",
                      "decided_name": "Sample seed (simulated)", "decided_at": time.time(), "note": "Simulated confirmation for the sample."})
    run.pop("approval", None)
    approval.init(run)
    level = o["stage_idx"]
    for i in range(level):
        S = approval.STAGES[i]
        approval.act(run, i, "approve", S["final_role"], "Sample seed (simulated)", "Simulated hand-off so the sample reaches your level.", None, "sample-seed")
    return run


@bp.post("/api/approval/seed-sample")
def seed_sample() -> ResponseReturnValue:
    """Put the sample analysis into the signed-in officer's approval queue (idempotent).

    Returns:
        ``{run_id, level, created, message}``; 404 when the saved sample is not installed on this server.
    """
    o, nm = current_officer()
    if not o:
        return {"error": "Please sign in to do this.", "code": "auth_required"}, 401
    with _SEED_LOCK:
        for _f, r in _runs():
            if r.get("seeded_for") == o["id"]:
                a = approval.init(r)
                return jsonify({"run_id": r["id"], "level": a["current"] + 1, "created": False,
                                "message": "The sample is already in your queue."})
        if _source() is None:
            return {"error": "The saved sample analysis is not installed on this server.", "code": "not_found"}, 404
        run = _seed_run(o, nm)
        with run_lock(run["id"]):
            save_run(run["id"], run)
    return jsonify({"run_id": run["id"], "level": o["stage_idx"] + 1, "created": True,
                    "message": f"The sample was added to your Level {o['stage_idx'] + 1} queue (earlier levels are simulated)."})
