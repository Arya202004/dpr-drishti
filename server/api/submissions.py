"""Submission receipt and check progress (``/api/v2/submissions``).

@module   server.api.submissions
@layer    api
@stability stable

Contract: docs/API.md, "Submissions". Only roles holding ``record_receipt`` reach these routes (middleware policy).
"""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from flask.typing import ResponseReturnValue

from .. import submissions
from .state import current_actor

bp = Blueprint("submissions_v2", __name__)


def _error(e: submissions.SubmissionError) -> ResponseReturnValue:
    return {"error": str(e), "code": e.code}, e.status


@bp.get("/api/v2/submissions/options")
def v2_sub_options() -> ResponseReturnValue:
    """Stages, document roles and limits for the receipt form."""
    return jsonify(submissions.options())


@bp.get("/api/v2/submissions/window")
def v2_sub_window() -> ResponseReturnValue:
    """``?stage=&draft_final=&received=YYYY-MM-DD`` -> review window and due date."""
    a = request.args
    try:
        return jsonify(submissions.window(a.get("stage", ""), a.get("draft_final", ""), a.get("received", "")))
    except submissions.SubmissionError as e:
        return _error(e)


@bp.post("/api/v2/submissions")
def v2_sub_create() -> ResponseReturnValue:
    """Record receipt of a submission and start the checks (multipart form; see docs/API.md)."""
    try:
        body = submissions.receive(request.form, request.files.getlist("files"), request.form.getlist("roles"), current_actor())
    except submissions.SubmissionError as e:
        return _error(e)
    return jsonify(body), 202


@bp.get("/api/v2/submissions/<sid>/progress")
def v2_sub_progress(sid: str) -> ResponseReturnValue:
    """Progress of the checks of one submission (only for the person who recorded it)."""
    p = submissions.progress(sid, current_actor().key)
    return jsonify(p) if p else ({"error": "That submission was not found.", "code": "not_found"}, 404)
