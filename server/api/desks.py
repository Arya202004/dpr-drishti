"""Role desks, evaluator route, Standards, Help and Administration data (``/api/v2``).

@module   server.api.desks
@layer    api
@stability stable

Routes (contract: docs/API.md, "Desks and submissions"). Every route is declared in :data:`server.middleware.POLICY`;
handlers only validate the query and call the services (:mod:`server.desks`, :mod:`server.standards`,
:mod:`server.help`, :mod:`server.admin`). JSON bodies carry a weak ETag per caller and are gzip-compressed.

=======  =====================================  ===================================================
GET      /api/v2/me/desk                        the role's home: inbox views, tiles, columns, insights
GET      /api/v2/evaluator/route                guided route through the four levels (evaluator only)
GET      /api/v2/standards[/<id>]               standards catalogue, version gates, rules of one document
GET      /api/v2/help[/<topic>]                 help topic ids and computed values
GET      /api/v2/admin/roles                    read-only roles and permission matrix (Administrator)
GET      /api/v2/admin/status                   system status and record check (Administrator)
GET      /api/v2/admin/trail/export             access log or review records as jsonl / csv (Administrator)
=======  =====================================  ===================================================
"""

from __future__ import annotations

from flask import Blueprint, Response, jsonify, request
from flask.typing import ResponseReturnValue

from .. import access, admin, audit, desks, httpcache, middleware, standards
from .. import help as help_
from ..desks import evaluator
from .state import current_actor

bp = Blueprint("desks_v2", __name__)
bp.after_request(httpcache.finalize_json)


@bp.get("/api/v2/me/desk")
def v2_desk() -> ResponseReturnValue:
    """Role desk. Query: ``view`` (inbox|sent|closed|all), ``tile``, ``stage``, ``nh``, ``domain``."""
    a = request.args
    try:
        return jsonify(desks.build(current_actor(), access.principal(), view=a.get("view", "inbox"), tile=a.get("tile") or None,
                                   stage=a.get("stage") or None, nh=a.get("nh") or None, domain=a.get("domain") or None))
    except desks.DeskError as e:
        return {"error": str(e), "code": "bad_request"}, 400


@bp.get("/api/v2/evaluator/route")
def v2_evaluator_route() -> ResponseReturnValue:
    """Guided route for the evaluator: steps, the file's current level and the step to resume at."""
    return jsonify(evaluator.route(access.view_copy_id(current_actor().key, current_actor().role_id)))


@bp.get("/api/v2/standards")
def v2_standards() -> ResponseReturnValue:
    """Standards catalogue. Query: ``status`` (in_use|held|not_available), ``q``."""
    st = request.args.get("status") or None
    if st and st not in standards.STATUSES:
        return {"error": "Choose in use, held or not available.", "code": "bad_request"}, 400
    return jsonify(standards.listing(st, request.args.get("q") or None))


@bp.get("/api/v2/standards/<sid>")
def v2_standard(sid: str) -> ResponseReturnValue:
    """One standards document with its rules."""
    d = standards.detail(sid)
    return jsonify(d) if d else ({"error": "That standard was not found.", "code": "not_found"}, 404)


@bp.get("/api/v2/help")
def v2_help() -> ResponseReturnValue:
    """Help topics with copy ids and computed values."""
    return jsonify(help_.index())


@bp.get("/api/v2/help/<topic>")
def v2_help_topic(topic: str) -> ResponseReturnValue:
    """One Help topic."""
    t = help_.topic(topic)
    return jsonify(t) if t else ({"error": "That help topic was not found.", "code": "not_found"}, 404)


@bp.get("/api/v2/admin/roles")
def v2_admin_roles() -> ResponseReturnValue:
    """Read-only role list and permission matrix."""
    return jsonify(admin.role_list())


@bp.get("/api/v2/admin/status")
def v2_admin_status() -> ResponseReturnValue:
    """System status (ADM-07) and record check across all reviews (ADM-08)."""
    return jsonify(admin.status())


@bp.get("/api/v2/admin/trail/export")
def v2_admin_export() -> ResponseReturnValue:
    """Export the access log (``scope=access``, default) or every review's record (``scope=reviews``); ``fmt`` = jsonl | csv."""
    fmt, scope = request.args.get("fmt", "jsonl"), request.args.get("scope", "access")
    if fmt not in ("jsonl", "csv") or scope not in ("access", "reviews"):
        return {"error": "Choose fmt jsonl or csv and scope access or reviews.", "code": "bad_request"}, 400
    c = middleware.context()
    audit.record(request_id=c.request_id, method="GET", route=c.rule, status=200, role_id=c.role_id,
                 subject=c.principal.name if c.principal else "", reason_code=f"export:{scope}")
    body = admin.export_trail(scope, fmt)
    r = Response(body, mimetype="text/csv" if fmt == "csv" else "application/x-ndjson")
    r.headers["Content-Disposition"] = f"attachment; filename=drishti-{scope}-trail.{fmt}"
    r.headers["Cache-Control"] = "private, no-store"
    return r
