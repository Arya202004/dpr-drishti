"""Officer directory, demo sign-in, presence, notifications and the officer dashboard.

@module   server.api.officers
@layer    api
@stability stable
"""

from __future__ import annotations

import secrets
import time
from typing import Any, Dict, Optional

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
    vid = str(b.get("visitor", "")).strip().lower()
    try:
        return jsonify(start_session(str(b.get("id", "")), name, vid, str(b.get("act", "")) or None))
    except ValueError as e:
        return {"error": str(e), "code": "bad_login"}, 400


def start_session(oid: str, name: str, visitor: str = "", act: Optional[str] = None) -> Dict[str, Any]:
    """Sign a role in and return the login payload (shared by ``POST /api/login`` and ``GET /evaluate``).

    Args:
        oid: Role id (``evaluator`` for evaluator mode).
        name: Display name; empty for the evaluator.
        visitor: Browser visitor id (16-64 hex characters); a new one is minted when it is not valid.
        act: Evaluator only: the role to act as.

    Returns:
        ``{...officer, officer, token, visitor, expires_at, expires_in, sample}``; ``sample`` is the evaluator's own copy
        ``{review_id, created}``, the role's demonstration copy ``{review_id}``, or None.

    Raises:
        ValueError: For an unknown role or an empty name.
    """
    o = officers.login(oid, name, act)
    vid = visitor if re.fullmatch(r"[0-9a-f]{16,64}", visitor or "") else secrets.token_hex(16)
    token, exp = auth.issue_token(o["id"], o["name"], vid=vid, act=o.get("act_as") if oid == "evaluator" else None)
    out = {**o, "officer": o, "token": token, "visitor": vid, "expires_at": exp, "expires_in": exp - int(time.time())}
    if oid == "evaluator":  # each evaluator gets their own copy of the sample automatically (Q-17)
        from .. import reviews as _rv
        from .reviews import ensure_sample

        try:
            actor = _rv.Actor(role_id=o["act_as"], name="Evaluator", key=vid, evaluator=True)
            out["sample"] = ensure_sample(actor)
            if act:  # opened at a level (/evaluate?as=): the copy of that level
                from .reviews import ensure_view_copy

                out["sample"] = {**out["sample"], "review_id": ensure_view_copy(actor)}
        except _rv.ReviewError as e:
            out["sample"] = {"review_id": None, "error": e.message, "code": e.code} if e.code == "rate_limited" else None
    else:  # a role signed in directly gets the sample too, placed at that role's level (demonstration copy)
        from .reviews import ensure_role_copy

        try:
            out["sample"] = {"review_id": ensure_role_copy(o["id"], vid)}
        except _rv.ReviewError as e:  # too many new copies from this address: the sign-in works, the demonstration copy waits
            out["sample"] = {"review_id": None, "error": e.message, "code": e.code}
    return out


@bp.post("/api/v2/act-as")
def act_as() -> ResponseReturnValue:
    """Evaluator only (EVB-02): switch the role acted as. Body ``{role}``; returns a new token for that role."""
    from .. import roles as _roles

    try:
        oid, name, vid = auth.identity_full()
    except auth.AuthError as e:
        return {"error": e.message, "code": e.code}, 401
    if oid != "evaluator":
        return {"error": "Only an evaluator can change the role acted as.", "code": "forbidden"}, 403
    role = str((request.get_json(silent=True) or {}).get("role", ""))
    if role not in _roles.ACTABLE:
        return {"error": "Select a role from the list.", "code": "bad_request"}, 400
    token, exp = auth.issue_token("evaluator", "Evaluator", vid=vid, act=role)
    from .. import reviews as _rv
    from .reviews import ensure_view_copy

    try:  # the copy of the role's level (made once), so the route shows that level's own state
        sid = ensure_view_copy(_rv.Actor(role_id=role, name="Evaluator", key=vid, evaluator=True))
    except _rv.ReviewError:
        sid = None
    return jsonify({"token": token, "expires_at": exp, "act_as": role, "officer": officers.get("evaluator", role), "sample_id": sid})


@bp.get("/api/me")
def me() -> ResponseReturnValue:
    """The signed-in officer: ``{officer, expires_at}``; 401 when the token is missing, invalid or expired."""
    try:
        oid, name = auth.identity()
    except auth.AuthError as e:
        return {"error": e.message, "code": e.code}, 401
    o = officers.get(oid or "", auth.act_as())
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
