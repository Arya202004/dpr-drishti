"""Visual-data routes: drawing pins and the chainage timeline.

@module   server.api.insights
@layer    api
@stability beta
"""

from __future__ import annotations

from flask.typing import ResponseReturnValue
from flask import Blueprint, jsonify, request

from .. import insights
from .state import RUN_ID, load_run

bp = Blueprint("insights", __name__)


@bp.get("/api/runs/<rid>/drawing-pins")
def drawing_pins(rid: str) -> ResponseReturnValue:
    """Observations grouped by document page, with a normalised 0-1 bounding box when the evidence has one.

    Query: ``category`` (for example ``drawings``) and ``docid`` filters. See :func:`server.insights.drawing_pins`.
    """
    if not RUN_ID.match(rid):
        return {"error": "bad run id"}, 400
    run = load_run(rid)
    return jsonify(insights.drawing_pins(run, request.args.get("category"), request.args.get("docid")))


@bp.get("/api/runs/<rid>/timeline")
def timeline(rid: str) -> ResponseReturnValue:
    """Observations bucketed by chainage (``bin`` metres, default 500) with severity counts."""
    if not RUN_ID.match(rid):
        return {"error": "bad run id"}, 400
    run = load_run(rid)
    return jsonify(insights.chainage_timeline(run, request.args.get("bin", 500, type=int)))
