"""Print views and file exports of one review (``/api/v2/reviews/<rid>``).

@module   server.api.exports
@layer    api
@stability stable

Each successful print or download appends an ``export`` event (who, what, when, object) to the review record and one
line to the access log, on the server, so a direct-URL download is recorded the same as one made from the screen
(PRT-06). The read-only samples take the access-log line only. Binary and HTML responses are ``private, no-store``.
Contract: docs/API.md, "Print and export".
"""

from __future__ import annotations

from flask import Blueprint, Response, request
from flask.typing import ResponseReturnValue

from .. import audit, exports, middleware, printing, trail
from .state import current_actor, load_run, run_lock, save_run

bp = Blueprint("exports_v2", __name__)


def _private(r: Response) -> Response:
    r.headers["Cache-Control"] = "private, no-store"
    return r


def _record(rid: str, artefact: str, fmt: str, route: str) -> None:
    """Append the ``export`` event to the review record and one line to the access log."""
    actor = current_actor()
    with run_lock(rid):
        run = load_run(rid)
        if actor and not (run.get("showcase") or run.get("pinned")):
            trail.append(run, "export", actor.who(), after={"artefact": artefact[:60], "format": fmt[:10]}, action_text=f"exported {artefact[:60]}",
                         extra={"request_id": middleware.request_id()})
            save_run(rid, run)
    audit.record(request_id=middleware.request_id(), method="GET", route=route, status=200, role_id=actor.role_id if actor else "",
                 subject=actor.name if actor else "", review_id=rid)


@bp.get("/api/v2/reviews/<rid>/print/<artefact>")
def v2_print(rid: str, artefact: str) -> ResponseReturnValue:
    """A4 HTML of ``decision-note``, ``decision-record``, ``review-summary`` or ``observation-list`` (``?grade=&status=``)."""
    run = load_run(rid)
    try:
        html = printing.render(run, current_actor(), artefact, {k: request.args.get(k, "")[:80] for k in ("grade", "status", "action")})
    except printing.UnknownArtefact:
        return {"error": "That printout does not exist.", "code": "not_found"}, 404
    _record(rid, artefact, "print", "/api/v2/reviews/<rid>/print/<artefact>")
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
    _record(rid, name, name.rsplit(".", 1)[-1], "/api/v2/reviews/<rid>/export/<name>")
    r.headers["Content-Disposition"] = f'attachment; filename="{nh}-{name}"'
    return _private(r)
