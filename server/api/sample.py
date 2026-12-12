"""Idempotent sample run and one-click approval-queue seeding.

@module   server.api.sample
@layer    api
@stability stable

Two evaluator-friendly behaviours that must not live in the demo endpoint itself:

* ``POST /api/demo`` (token required) is intercepted *before* it runs: the caller gets their own editable copy of the
  saved sample analysis (see :mod:`server.clone`) as a finished job (``result.reused = true``). The copy is made once
  per owner, so repeated clicks never fill the history. ``{"new": true}`` (or ``?new=1``) forces a fresh analysis.
* ``POST /api/approval/seed-sample`` (token required) uses the same clone mechanism to put the sample into the
  caller's own queue at the caller's approval level, with the earlier levels marked as simulated, so an evaluator who
  signs in at Level 3 or 4 immediately has something to decide. Idempotent per owner.
"""

from __future__ import annotations

import json
import pathlib
import threading
import time
from typing import Any, Dict, Optional

from flask import Blueprint, jsonify, request
from flask.typing import ResponseReturnValue

from .. import access, approval, clone, config, jobs
from .state import current_officer, owner_ctx, run_lock, save_run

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


def _find(pred) -> Optional[Dict[str, Any]]:
    """Return the newest run whose cached access metadata satisfies ``pred`` (parses only that one run)."""
    files = sorted((config.STORE / "runs").glob("*.json"), key=lambda p: -p.stat().st_mtime)
    for f in files:
        m = access.meta(f.stem)
        if m and pred(m):
            try:
                return json.loads(f.read_text(encoding="utf-8"))
            except Exception:
                continue
    return None


def existing_copy(key: Optional[str]) -> Optional[str]:
    """Return the id of the caller's own copy of the saved sample (not a seeded queue copy), or None."""
    r = _find(lambda m: m["sample_copy"] and m["owner_key"] == key and not m["seeded"])
    return r["id"] if r else None


@bp.before_app_request
def reuse_sample() -> Optional[ResponseReturnValue]:
    """Answer ``POST /api/demo`` with the caller's own copy of the saved sample unless a new analysis was requested."""
    if request.method != "POST" or request.path != "/api/demo":
        return None
    body = request.get_json(silent=True) or {}
    if body.get("new") or request.args.get("new") in ("1", "true"):
        return None
    src = _source()
    if src is None:
        return None
    oid, key = owner_ctx()
    rid = existing_copy(key)
    if not rid:
        new = clone.make_copy(src, oid, key)
        new["sample_copy"] = True
        new["copy_title"] = "Sample DPR - your copy"
        with run_lock(new["id"]):
            save_run(new["id"], new)
        rid = new["id"]
    return jsonify({"job": jobs.finished("verify", {"run_id": rid, "reused": True})["id"]})


def _source() -> Optional[Dict[str, Any]]:
    """The saved, decision-free sample analysis (a pinned showcase run with the known snapshot id)."""
    return _find(lambda m: m["id"] == SOURCE_ID and m["showcase"])


def _seed_run(o: Dict[str, Any], key: str) -> Dict[str, Any]:
    """Build the officer's seeded copy of the sample, positioned at the officer's own level."""
    run = clone.make_copy(_source() or {}, o["id"], key)
    run.update({"seeded": True, "seeded_for": key, "copy_title": "Sample DPR - seeded into your queue"})
    for f in run["findings"]:  # earlier levels' work is simulated and labelled as such
        if f["severity"] == "Critical" and o["stage_idx"] > 0:
            f.update({"decision": "accept", "status": "Accepted by officer", "decided_by": "sample-seed",
                      "decided_name": "Sample seed (simulated)", "decided_at": time.time(), "note": "Simulated confirmation for the sample."})
    level = o["stage_idx"]
    for i in range(level):
        S = approval.STAGES[i]
        approval.act(run, i, "approve", S["final_role"], "Sample seed (simulated)", "Simulated hand-off so the sample reaches your level.", None, "sample-seed")
    return run


@bp.post("/api/approval/seed-sample")
def seed_sample() -> ResponseReturnValue:
    """Put a copy of the sample analysis into the signed-in officer's approval queue (idempotent per owner).

    Returns:
        ``{run_id, level, created, message}``; 404 when the saved sample is not installed on this server.
    """
    o, nm = current_officer()
    if not o:
        return {"error": "Please sign in to do this.", "code": "auth_required"}, 401
    _oid, key = owner_ctx()
    with _SEED_LOCK:
        r = _find(lambda m: m["seeded_for"] == key)
        if r:
            a = approval.init(r)
            return jsonify({"run_id": r["id"], "level": a["current"] + 1, "created": False,
                            "message": "The sample is already in your queue."})
        if _source() is None:
            return {"error": "The saved sample analysis is not installed on this server.", "code": "not_found"}, 404
        run = _seed_run(o, key or o["id"])
        with run_lock(run["id"]):
            save_run(run["id"], run)
    return jsonify({"run_id": run["id"], "level": o["stage_idx"] + 1, "created": True,
                    "message": f"The sample was added to your Level {o['stage_idx'] + 1} queue (earlier levels are simulated)."})
