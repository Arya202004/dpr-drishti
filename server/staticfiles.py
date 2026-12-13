"""Static files of the built interface: content-hashed names, long caching, validators and pre-compressed bodies.

@module   server.staticfiles
@layer    api
@stability stable

``ui/build.sh`` writes ``ui/dist`` with content-hashed script and style names (``main-<hash>.js``, ``chunks/<name>-<hash>.js``)
and, beside every text file, pre-compressed ``.br``, ``.zst`` and ``.gz`` copies. This module serves them:

* a hashed file is ``Cache-Control: public, max-age=31536000, immutable`` (its name changes when its content does);
* the HTML shell (and any unhashed file such as the favicon or vendor assets) is revalidated: ``no-cache`` for HTML,
  one day for the rest, always with an ETag, so an unchanged file costs a ``304`` and no body;
* the body is the best pre-compressed copy the client accepts (brotli, then zstd, then gzip); a text file without a
  sidecar (a development build) is gzipped once and kept in a small in-memory cache;
* ``Vary: Accept-Encoding`` on every answer; the ETag names the encoding, so a cache never mixes representations.

In production Caddy serves the same files straight from ``ui/dist`` (``deploy/Caddyfile``); this module is the same
behaviour for ``python -m server.app``, gunicorn without a proxy and the tests.
"""

from __future__ import annotations

import collections
import gzip
import hashlib
import mimetypes
import pathlib
import re
import threading
from typing import Dict, Optional, Tuple

from flask import Response, request

from .api.state import UI_DIR

#: esbuild's content hash in a file name (``main-3F2A9C1B.js``, ``chunks/Review-ABCD1234.js``).
HASHED = re.compile(r"-[A-Z0-9]{8}\.(?:js|css)$")
#: Encodings in order of preference with their sidecar suffix.
ENCODINGS = (("br", ".br"), ("zstd", ".zst"), ("gzip", ".gz"))
#: Suffixes worth compressing.
TEXT = {".js", ".css", ".svg", ".html", ".json", ".txt", ".map", ".mjs", ".webmanifest"}
#: Smallest body worth compressing (bytes).
MIN_COMPRESS = 1024
IMMUTABLE = "public, max-age=31536000, immutable"
REVALIDATE = "public, max-age=86400"
MEDIA = {".js": "text/javascript; charset=utf-8", ".mjs": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml",
         ".json": "application/json", ".html": "text/html; charset=utf-8", ".webp": "image/webp", ".png": "image/png", ".webmanifest": "application/manifest+json"}

_LOCK = threading.Lock()
#: (path, mtime_ns, size, encoding) -> body for files compressed on the fly; bounded.
_GZ: "collections.OrderedDict[Tuple[str, int, int, str], bytes]" = collections.OrderedDict()
_GZ_MAX = 96
#: (path, mtime_ns, size) -> content digest.
_DIGEST: Dict[Tuple[str, int, int], str] = {}


def accepted() -> Tuple[str, ...]:
    """Content codings the client accepts, from ``Accept-Encoding`` (``q=0`` excluded)."""
    out = []
    for part in (request.headers.get("Accept-Encoding") or "").split(","):
        name, _, q = part.strip().partition(";")
        if name and not re.search(r"q=0(\.0*)?$", q.strip()):
            out.append(name.strip().lower())
    return tuple(out)


def cache_control(rel: str) -> str:
    """Cache policy of a file by its path: immutable when its name carries a content hash, one day when not."""
    if rel.endswith(".html") or rel == "":
        return "no-cache"
    return IMMUTABLE if HASHED.search(rel) else REVALIDATE


def _digest(p: pathlib.Path, st) -> str:
    """Hex digest of a file's content (remembered per modification time and size)."""
    key = (str(p), st.st_mtime_ns, st.st_size)
    with _LOCK:
        d = _DIGEST.get(key)
    if d is None:
        d = hashlib.sha1(p.read_bytes()).hexdigest()[:20]
        with _LOCK:
            _DIGEST[key] = d
    return d


def respond(body, ctype: str, etag: str, cache: str, encoding: Optional[str] = None) -> Response:
    """A ``200`` (or ``304`` when the client's ``If-None-Match`` matches) with the standard headers of this module.

    Args:
        body: The body bytes, or a zero-argument function returning them (called only when a body is sent).
        ctype: Full ``Content-Type`` value.
        etag: Digest of the file content (without quotes); the encoding is appended for a compressed body.
        cache: ``Cache-Control`` value.
        encoding: ``Content-Encoding`` of the body, if any.
    """
    value = f"{etag}-{encoding}" if encoding else etag
    if value in request.if_none_match:
        r = Response(status=304)
    else:
        r = Response(body() if callable(body) else body)
        r.headers["Content-Type"] = ctype
        if encoding:
            r.headers["Content-Encoding"] = encoding
    r.headers["ETag"] = f'"{value}"'
    r.headers["Cache-Control"] = cache
    r.headers["Vary"] = "Accept-Encoding"
    return r


def serve(rel: str) -> Optional[Response]:
    """The response for ``ui/dist/<rel>``, or None when it is not a file inside the folder.

    Args:
        rel: Request path below the site root (``chunks/Review-ABCD1234.js``).
    """
    root = UI_DIR.resolve()
    try:
        p = (root / rel).resolve()
        if not p.is_file() or root not in p.parents:
            return None
    except (ValueError, OSError):  # a NUL byte or an unusable name is not a file (was a 500)
        return None
    st = p.stat()
    ext = p.suffix.lower()
    ctype = MEDIA.get(ext) or mimetypes.guess_type(p.name)[0] or "application/octet-stream"
    etag = _digest(p, st)
    cache = cache_control(rel)
    if ext not in TEXT or st.st_size < MIN_COMPRESS:
        return respond(p.read_bytes, ctype, etag, cache)
    ok = accepted()
    for coding, suffix in ENCODINGS:
        side = p.with_name(p.name + suffix)
        if coding in ok and side.is_file():
            return respond(side.read_bytes, ctype, etag, cache, coding)
    if "gzip" in ok:
        key = (str(p), st.st_mtime_ns, st.st_size, "gzip")
        with _LOCK:
            body = _GZ.get(key)
        if body is None:
            body = gzip.compress(p.read_bytes(), compresslevel=6, mtime=0)
            with _LOCK:
                _GZ[key] = body
                while len(_GZ) > _GZ_MAX:
                    _GZ.popitem(last=False)
        return respond(body, ctype, etag, cache, "gzip")
    return respond(p.read_bytes(), ctype, etag, cache)


def html(page: str) -> Response:
    """A rendered HTML page (the shell): ``no-cache`` with an ETag of its content, gzipped when accepted."""
    raw = page.encode("utf-8")
    etag = hashlib.sha1(raw).hexdigest()[:20]
    ctype = "text/html; charset=utf-8"
    if "gzip" in accepted() and len(raw) >= MIN_COMPRESS:
        key = ("html", etag, len(raw), "gzip")
        with _LOCK:
            body = _GZ.get(key)
        if body is None:
            body = gzip.compress(raw, compresslevel=6, mtime=0)
            with _LOCK:
                _GZ[key] = body
                while len(_GZ) > _GZ_MAX:
                    _GZ.popitem(last=False)
        return respond(body, ctype, etag, "no-cache", "gzip")
    return respond(raw, ctype, etag, "no-cache")
