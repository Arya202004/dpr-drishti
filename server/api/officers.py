"""Officer directory, demo sign-in, presence, notifications and the officer dashboard.

@module   server.api.officers
@layer    api
@stability stable
"""

from __future__ import annotations

import secrets
import time

from flask.typing import ResponseReturnValue
from flask import Blueprint, jsonify, request

import re

from .. import access, approval, auth, officers
from .state import current_officer, load_run

bp = Blueprint("officers", __name__)


@bp.get("/api/officers")
def officers_list() -> ResponseReturnValue:
    """Return the role directory (one entry per authorised role) and the four approval stages."""
    return jsonify({"officers": officers.directory(), "stages": approval.STAGES})


@bp.post("/api/login")
def login() -> ResponseReturnValue:
    """Demo sign-in. Body ``{id, name, visitor?}``; returns the officer record plus a signed 12-hour bearer token.

    ``visitor`` is a random id the browser keeps (16-64 hex characters): it makes the analyses you create yours alone
    even though many people sign in with the same role. Without it the server mints one and returns it, so a client that
    stores ``visitor`` keeps its runs across sign-ins.

    Response: ``{...officer, officer:{...}, token, visitor, expires_at, expires_in}``. 400 ``{error, code:"bad_login"}`` for
    an unknown role or an empty / over-long name. Send ``Authorization: Bearer <token>`` afterwards.
    """
    b = request.get_json(silent=True, force=True)
    if not isinstance(b, dict):
        return {"error": "Send the role and your name.", "code": "bad_login"}, 400
    name = " ".join(str(b.get("name", "")).split())[:80]  # one line, bounded: names are echoed in logs and the UI
    try:
        o = officers.login(str(b.get("id", "")), name)
    except ValueError as e:
        return {"error": str(e), "code": "bad_login"}, 400
    vid = str(b.get("visitor", "")).strip().lower()
    if not re.fullmatch(r"[0-9a-f]{16,64}", vid):
        vid = secrets.token_hex(16)
    token, exp = auth.issue_token(o["id"], o["name"], vid=vid)
    return jsonify({**o, "officer": o, "token": token, "visitor": vid, "expires_at": exp, "expires_in": exp - int(time.time())})


@bp.get("/api/me")
def me() -> ResponseReturnValue:
    """The signed-in officer: ``{officer, expires_at}``; 401 when the token is missing, invalid or expired."""
    try:
        oid, name = auth.identity()
    except auth.AuthError as e:
        return {"error": e.message, "code": e.code}, 401
    o = officers.get(oid or "")
    if not o:
        return {"error": "Please sign in to do this.", "code": "auth_required"}, 401
    h = request.headers.get("Authorization", "")
    exp = auth.verify_token(h[7:])["exp"] if h.lower().startswith("bearer ") else None
    return jsonify({"officer": {**o, "name": name}, "expires_at": exp})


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
    return jsonify(officers.notes_for(o["id"], auth.owner_key()) if o else {"items": [], "unread": 0})


@bp.post("/api/notifications/read")
def notifications_read() -> ResponseReturnValue:
    """Mark all of the officer's notifications as read."""
    o, _ = current_officer()
    if o:
        officers.mark_read(o["id"], auth.owner_key())
    return {"ok": True}


@bp.get("/api/dashboard")
def dashboard() -> ResponseReturnValue:
    """Officer-by-officer progress board plus the approval status of the 12 most recent runs the caller may open."""
    return jsonify(officers.dashboard(load_run, access.visible_ids(access.principal(), 12)))
