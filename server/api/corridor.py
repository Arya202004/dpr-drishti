"""Corridor API (B7, B8): the precomputed corridor and register data of a review, compact and cacheable.

@module   server.api.corridor
@layer    api
@stability stable

=======  ====================================================  ===============================================
GET      /api/v2/reviews/<rid>/corridor                        structures, tracks, axis, sheets, counts, signs,
                                                               refs and the caller's role lens
=======  ====================================================  ===============================================

The run gate of :mod:`server.access` checks the caller before this handler runs. The body is built by
:func:`server.corridor.payload` from data computed at import time (no document is read here). The response carries an
``ETag`` (content hash) and is gzip-compressed when the browser accepts it; a matching ``If-None-Match`` returns 304.
"""

from __future__ import annotations

import gzip
import hashlib
import json

from flask import Blueprint, Response, request
from flask.typing import ResponseReturnValue

from .. import corridor, reviews, roles
from ..corridor import lens as lens_mod
from .state import current_actor, load_run

bp = Blueprint("corridor_v2", __name__)


@bp.get("/api/v2/reviews/<rid>/corridor")
def v2_corridor(rid: str) -> ResponseReturnValue:
    """Corridor payload (see :func:`server.corridor.payload`), with the role lens of the caller."""
    run = load_run(rid)
    view = reviews.adapt(run)
    actor = current_actor()
    role = roles.get(actor.role_id) if actor else None
    block = corridor.stored(view)
    lens = lens_mod.for_actor(role, view.get("structures") or [], reviews.observations(run), block.get("links") or {})
    body = json.dumps(corridor.payload(view, lens, block), ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    tag = '"' + hashlib.sha1(body).hexdigest()[:20] + '"'
    if request.headers.get("If-None-Match") == tag:
        return Response(status=304, headers={"ETag": tag, "Cache-Control": "private, no-cache"})
    headers = {"ETag": tag, "Cache-Control": "private, no-cache", "Vary": "Accept-Encoding, Authorization"}
    if "gzip" in request.headers.get("Accept-Encoding", ""):
        body = gzip.compress(body, 6)
        headers["Content-Encoding"] = "gzip"
    return Response(body, mimetype="application/json", headers=headers)
