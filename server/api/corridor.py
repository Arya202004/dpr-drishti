"""Corridor API (B7, B8): the precomputed corridor and register data of a review, compact and cacheable.

@module   server.api.corridor
@layer    api
@stability stable

=======  ====================================================  ===============================================
GET      /api/v2/reviews/<rid>/corridor                        structures, tracks, axis, sheets, counts, signs,
                                                               refs and the caller's role lens
=======  ====================================================  ===============================================

The run gate of :mod:`server.access` checks the caller before this handler runs. The body is built by
:func:`server.corridor.payload` from data computed at import time (no document is read here) with the corridor
projection of the caller's lens (:func:`server.lens.corridor`, recomputed per request). Serialised and compressed
bodies are kept per (review, stored version, lens), so a repeat request only recomputes the lens. The response
carries a weak ``ETag`` of that body (``304`` on ``If-None-Match``) and ``Vary: Accept-Encoding, Authorization`` -
also on the 304 - so a cache never serves one role's lens to another.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import threading
from collections import OrderedDict
from typing import Tuple

from flask import Blueprint, Response, request
from flask.typing import ResponseReturnValue

from .. import corridor, lens, reviews
from .state import current_actor, load_run_ro, run_path

bp = Blueprint("corridor_v2", __name__)

#: Most corridor bodies kept (each about 1 MB raw + 0.1 MB gzip).
BODY_CACHE_MAX = 16
_BODIES: "OrderedDict[tuple, Tuple[str, bytes, bytes]]" = OrderedDict()
_LOCK = threading.Lock()
_HEADERS = {"Cache-Control": "private, no-cache", "Vary": "Accept-Encoding, Authorization"}


def _body(rid: str) -> Tuple[str, bytes, bytes]:
    """``(etag value, json, gzip)`` of the caller's corridor payload, from the cache when the review and lens are unchanged."""
    run = load_run_ro(rid)
    actor = current_actor()
    view = reviews.adapt(run)
    block = corridor.stored(view)
    core = reviews.lens_core(run, actor)
    projection = lens.corridor(core, view.get("structures") or [], block.get("links") or {})
    key = (rid, run_path(rid).stat().st_mtime_ns, json.dumps(projection, sort_keys=True))
    with _LOCK:
        hit = _BODIES.get(key)
        if hit:
            _BODIES.move_to_end(key)
            return hit
    raw = json.dumps(corridor.payload(view, projection, block), ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    out = (hashlib.sha1(raw).hexdigest()[:20], raw, gzip.compress(raw, 6))
    with _LOCK:
        _BODIES[key] = out
        while len(_BODIES) > BODY_CACHE_MAX:
            _BODIES.popitem(last=False)
    return out


@bp.get("/api/v2/reviews/<rid>/corridor")
def v2_corridor(rid: str) -> ResponseReturnValue:
    """Corridor payload (see :func:`server.corridor.payload`), with the corridor projection of the caller's lens."""
    tag, raw, packed = _body(rid)
    headers = {"ETag": f'W/"{tag}"', **_HEADERS}
    if request.if_none_match.contains_weak(tag):
        return Response(status=304, headers=headers)
    if "gzip" in request.headers.get("Accept-Encoding", ""):
        headers["Content-Encoding"] = "gzip"
        return Response(packed, mimetype="application/json", headers=headers)
    return Response(raw, mimetype="application/json", headers=headers)
