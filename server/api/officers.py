"""Officer directory, demo sign-in, presence, notifications and the officer dashboard.

@module   server.api.officers
@layer    api
@stability stable
"""

from __future__ import annotations

from flask.typing import ResponseReturnValue
from flask import Blueprint, jsonify, request

from .. import approval, officers
from .state import current_officer, load_run, recent_run_ids

bp = Blueprint("officers", __name__)


@bp.get("/api/officers")
def officers_list() -> ResponseReturnValue:
    """Return the role directory (one entry per authorised role) and the four approval stages."""
    return jsonify({"officers": officers.directory(), "stages": approval.STAGES})


@bp.post("/api/login")
def login() -> ResponseReturnValue:
    """Demo sign-in. Body ``{id, name}``; 400 with ``{error}`` for an unknown role or empty name."""
    b = request.get_json(force=True)
    try:
        return jsonify(officers.login(b.get("id", ""), b.get("name", "")))
    except ValueError as e:
        return {"error": str(e)}, 400


@bp.post("/api/logout")
def logout() -> ResponseReturnValue:
    """Mark the calling officer offline."""
    o, _ = current_officer()
    if o:
        officers.logout(o["id"])
    return {"ok": True}


@bp.post("/api/heartbeat")
def heartbeat() -> ResponseReturnValue:
    """Presence ping. Body (optional) ``{run, view}``."""
    o, n = current_officer()
    b = request.get_json(silent=True) or {}
    if o:
        officers.heartbeat(o["id"], n, b.get("run"), b.get("view"))
    return {"ok": True}


@bp.post("/api/visit")
def visit() -> ResponseReturnValue:
    """Record that the officer opened tab ``tab`` of run ``run`` (drives per-officer progress)."""
    o, _ = current_officer()
    b = request.get_json(silent=True) or {}
    if o:
        officers.visit(o["id"], b.get("run"), b.get("tab", ""))
    return {"ok": True}


@bp.get("/api/notifications")
def notifications() -> ResponseReturnValue:
    """Notifications addressed to the calling officer: ``{items:[...], unread:int}``."""
    o, _ = current_officer()
    return jsonify(officers.notes_for(o["id"]) if o else {"items": [], "unread": 0})


@bp.post("/api/notifications/read")
def notifications_read() -> ResponseReturnValue:
    """Mark all of the officer's notifications as read."""
    o, _ = current_officer()
    if o:
        officers.mark_read(o["id"])
    return {"ok": True}


@bp.get("/api/dashboard")
def dashboard() -> ResponseReturnValue:
    """Officer-by-officer progress board plus the 12 most recent runs' approval status."""
    return jsonify(officers.dashboard(load_run, recent_run_ids(12)))
