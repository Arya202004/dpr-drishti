"""Print views and file exports of one review (``/api/v2/reviews/<rid>``).

@module   server.api.exports
@layer    api
@stability stable

Read-only. The interface records that the caller printed or downloaded something with
``POST /api/v2/reviews/<rid>/exports`` (PRT-06); these routes only produce the artefact. Binary and HTML responses are
``private, no-store``. Contract: docs/API.md, "Print and export".
"""

from __future__ import annotations

from flask import Blueprint, Response, request
from flask.typing import ResponseReturnValue

from .. import exports, printing
from .state import current_actor, load_run

bp = Blueprint("exports_v2", __name__)


def _private(r: Response) -> Response:
    r.headers["Cache-Control"] = "private, no-store"
    return r


@bp.get("/api/v2/reviews/<rid>/print/<artefact>")
def v2_print(rid: str, artefact: str) -> ResponseReturnValue:
    """A4 HTML of ``decision-note``, ``decision-record``, ``review-summary`` or ``observation-list`` (``?grade=&status=``)."""
    run = load_run(rid)
    try:
        html = printing.render(run, current_actor(), artefact, {k: request.args.get(k, "")[:80] for k in ("grade", "status", "action")})
    except printing.UnknownArtefact:
        return {"error": "That printout does not exist.", "code": "not_found"}, 404
    return _private(Response(html, mimetype="text/html"))


@bp.get("/api/v2/reviews/<rid>/export/<name>")
def v2_export_file(rid: str, name: str) -> ResponseReturnValue:
    """``observations.xlsx``, ``register.xlsx`` or ``corridor.kmz``; file name ``<nh>-<name>``."""
    if name not in exports.NAMES:
        return {"error": "That export does not exist.", "code": "not_found"}, 404
    run = load_run(rid)
    actor = current_actor()
    nh = "".join(c for c in str((run.get("project") or {}).get("nh") or "review") if c.isalnum() or c in "-_") or "review"
    r = Response(exports.build(run, name, actor.name), mimetype=exports.NAMES[name])
    r.headers["Content-Disposition"] = f'attachment; filename="{nh}-{name}"'
    return _private(r)
