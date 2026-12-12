"""History route: recent saved analyses per upload section.

@module   server.api.history
@layer    api
@stability stable
"""

from __future__ import annotations

from flask.typing import ResponseReturnValue
from flask import Blueprint, jsonify, request

from .. import access, history

bp = Blueprint("history", __name__)


@bp.get("/api/history")
def history_list() -> ResponseReturnValue:
    """Recent saved analyses.

    Query: ``kind`` = dpr|schedules|support|drawings|boq|alignment|reports|other|all (default all),
    ``limit`` (default 20, max 100). 400 for an unknown kind.

    Returns:
        ``{kind, items:[{id, title, created, who, verdict, counts, ai_used, ai_state_at_run, pinned, showcase,
        ...}]}``. Opening an item is a plain ``GET /api/runs/<id>``: no re-analysis, no Gemini call.
    """
    kind = request.args.get("kind", "all")
    if kind != "all" and kind not in history.KINDS:
        return {"error": "unknown kind", "kinds": list(history.KINDS)}, 400
    limit = min(100, max(1, request.args.get("limit", 20, type=int)))
    return jsonify({"kind": kind, "items": history.recent(kind, limit, access.principal())})
