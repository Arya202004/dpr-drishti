"""The public origin of the site: one place that decides how absolute URLs are written.

@module   server.origin
@layer    api
@stability stable

Absolute URLs appear in ``/guide``, ``/llms.txt``, ``/sitemap.xml``, ``robots.txt`` and the ``og:`` / ``twitter:`` tags. Behind a reverse
proxy the application sees the proxy's scheme and host, so the origin is, in order:

1. ``PUBLIC_BASE_URL`` (``https://host[:port][/prefix]``, no trailing slash), when set and valid;
2. ``X-Forwarded-Proto`` / ``X-Forwarded-Host``, only when ``DRISHTI_TRUST_PROXY=1`` **and** the connection comes from the loopback
   address (the local reverse proxy); a header sent by anyone else is ignored;
3. the request's own scheme and host.
"""

from __future__ import annotations

import html
import os
import re
from typing import Optional

from flask import request

_BASE = re.compile(r"^https?://[A-Za-z0-9.-]+(:\d{1,5})?(/[A-Za-z0-9._~/-]*)?$")
_HOST = re.compile(r"^[A-Za-z0-9.-]+(:\d{1,5})?$")
LOOPBACK = ("127.0.0.1", "::1", "::ffff:127.0.0.1")


def configured() -> Optional[str]:
    """``PUBLIC_BASE_URL`` without a trailing slash, or None when unset or not a plain http(s) origin."""
    v = (os.environ.get("PUBLIC_BASE_URL") or "").strip().rstrip("/")
    return v if v and _BASE.match(v) else None


def base() -> str:
    """The site origin for absolute URLs (no trailing slash); see the module text for the order."""
    c = configured()
    if c:
        return c
    if os.environ.get("DRISHTI_TRUST_PROXY") == "1" and request.remote_addr in LOOPBACK:
        proto = (request.headers.get("X-Forwarded-Proto") or "").split(",")[0].strip().lower()
        host = (request.headers.get("X-Forwarded-Host") or "").split(",")[0].strip()
        if proto in ("http", "https") and _HOST.match(host or request.host):
            return f"{proto}://{host or request.host}"
        if proto in ("http", "https"):
            return f"{proto}://{request.host}"
    return request.host_url.rstrip("/")


def absolute(path: str) -> str:
    """``base()`` plus a root-relative ``path``."""
    return base() + (path if path.startswith("/") else "/" + path)


def head_tags(title: str, desc: str, url: str = "", icons: bool = True) -> str:
    """Icon links, web manifest and the ``og:`` / ``twitter:`` tags shared by the server-rendered pages (``og:image`` is absolute)."""
    try:
        img = html.escape(absolute("/og-image.png"))
    except RuntimeError:  # no request (a script rendering a page): the relative path
        img = "/og-image.png"
    links = ("<link rel=\"icon\" type=\"image/svg+xml\" href=\"/favicon.svg\"><link rel=\"icon\" type=\"image/png\" sizes=\"32x32\" href=\"/favicon-32.png\">"
             "<link rel=\"icon\" type=\"image/png\" sizes=\"16x16\" href=\"/favicon-16.png\"><link rel=\"apple-touch-icon\" href=\"/apple-touch-icon.png\">"
             "<link rel=\"manifest\" href=\"/site.webmanifest\"><meta name=\"theme-color\" content=\"#0B5C8E\">") if icons else ""
    return (links +
            "<meta property=\"og:type\" content=\"website\"><meta property=\"og:site_name\" content=\"DPR Drishti\">"
            + (f"<meta property=\"og:url\" content=\"{html.escape(url)}\">" if url else "")
            + f"<meta property=\"og:image\" content=\"{img}\"><meta name=\"twitter:card\" content=\"summary_large_image\">"
            f"<meta name=\"twitter:title\" content=\"{html.escape(title, quote=True)}\"><meta name=\"twitter:description\" content=\"{html.escape(desc)}\"><meta name=\"twitter:image\" content=\"{img}\">")
