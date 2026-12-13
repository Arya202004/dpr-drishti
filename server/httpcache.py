"""Weak ETags and gzip for JSON responses (shared by the v2 blueprints).

@module   server.httpcache
@layer    api
@stability stable

``finalize_json`` is attached as ``after_request`` to every blueprint whose JSON bodies are large or read often. It
adds a weak ETag to successful GET responses (``304`` when the client already holds the body), marks them
``private, no-cache`` so a browser revalidates every time and never shows a stale decision, and gzips bodies of at
least :data:`GZIP_MIN` bytes for clients that accept it. ``Vary`` is set on every JSON answer (304 included) so shared
caches never mix callers or encodings. The body already carries the caller's role, so the validator differs per role.
"""

from __future__ import annotations

import gzip
import hashlib
import re

from flask import Response, request

#: Smallest JSON body worth compressing (bytes); smaller bodies gain nothing from gzip.
GZIP_MIN = 1024
#: Parts of a body that change on every request without the data changing (the record check's own clock).
_VOLATILE = re.compile(rb'"(?:checked_at(?:_utc)?|as_of)":"[^"]*"')
VARY = "Accept-Encoding, Authorization"


def etag_of(body: bytes) -> str:
    """Weak ETag value of a JSON body: a hash of the body without its volatile timestamps."""
    return hashlib.sha1(_VOLATILE.sub(b"", body)).hexdigest()[:24]


def finalize_json(r: Response) -> Response:
    """Add ETag / ``304`` / ``Cache-Control`` / gzip to a JSON response (see module docstring)."""
    if r.mimetype != "application/json" or r.direct_passthrough:
        return r
    r.headers["Vary"] = VARY
    if r.status_code != 200:
        return r
    if request.method == "GET":
        tag = etag_of(r.get_data())
        r.set_etag(tag, weak=True)
        r.headers["Cache-Control"] = "private, no-cache"
        if request.if_none_match.contains_weak(tag):
            r.status_code = 304
            r.set_data(b"")
            r.headers.pop("Content-Length", None)
            return r
    if "gzip" in (request.headers.get("Accept-Encoding") or "") and not r.headers.get("Content-Encoding"):
        body = r.get_data()
        if len(body) >= GZIP_MIN:
            r.set_data(gzip.compress(body, compresslevel=5))
            r.headers["Content-Encoding"] = "gzip"
    return r
