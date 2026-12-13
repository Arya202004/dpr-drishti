"""The single-page UI shell: known app routes, per-route title and description, and the real 404 page.

@module   server.shell
@layer    api
@stability stable

``ui/dist/index.html`` is one file for every screen. The server answers the **first** request of each known route with
that file plus the right ``<title>``, description, ``robots`` and no-script text, so link previews, crawlers and readers
without JavaScript get the correct words (the interface then keeps the title current as the user moves). A path that is
neither a built file nor a known route is a 404, never the shell.
"""

from __future__ import annotations

import html
import re
from typing import Tuple

from .api.state import UI_DIR
from .showcase import build_summary

#: Routes of the interface (``ui/src/app/router.js``); anything else is not an app page.
_APP = re.compile(r"^/(reviews(/.*)?|standards|help(/.*)?|admin)?$")
#: First path segment -> (title, indexable).
_TITLES = {"": ("DPR Drishti - Open the NH-753B review or sign in", True), "help": ("Help - DPR Drishti", True), "reviews": ("Reviews - DPR Drishti", False),
           "standards": ("Standards - DPR Drishti", False), "admin": ("Administration - DPR Drishti", False)}


def is_app_route(path: str) -> bool:
    """True for ``/``, ``/reviews...``, ``/standards``, ``/help...`` and ``/admin``."""
    return bool(_APP.match(path))


def render(path: str) -> str:
    """``index.html`` with this route's title, description, robots directive and no-script text."""
    s = build_summary.load()
    c, g = s["counts"], s["counts"]["by_grade"]
    seg = path.strip("/").split("/")[0]
    title, indexable = _TITLES.get(seg, _TITLES[""])
    desc = f"{s['product']['purpose']}. Sample review {s['sample']['title'].split(' - ')[0]}: {c['observations']} observations, {g['Critical']} Critical, in {c['documents']} documents."
    page = (UI_DIR / "index.html").read_text(encoding="utf-8")
    e = html.escape
    page = re.sub(r"<title>.*?</title>", f"<title>{e(title)}</title>", page, flags=re.S)
    meta = (f"<meta name=\"description\" content=\"{e(desc, quote=True)}\"><meta name=\"robots\" content=\"{'index,follow' if indexable else 'noindex'}\">"
            f"<meta property=\"og:title\" content=\"{e(title, quote=True)}\"><meta property=\"og:description\" content=\"{e(desc, quote=True)}\">")
    page = re.sub(r"<meta name=\"description\"[^>]*>", lambda _m: meta, page)
    nos = (f"<noscript><h1>DPR Drishti</h1><p>{e(desc)} The interface needs JavaScript; the same facts are available without it.</p>"
           "<ul><li><a href=\"/guide\">Plain-text guide</a></li><li><a href=\"/llms.txt\">llms.txt</a></li>"
           "<li><a href=\"/api/v2/evaluator/summary\">Summary (JSON)</a></li><li><a href=\"/docs\">Documentation</a></li></ul></noscript>")
    return re.sub(r"<noscript>.*?</noscript>", lambda _m: nos, page, flags=re.S)


def not_found_page() -> str:
    """The 404 page: what happened and the ways back (no scripts)."""
    return ("<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\"><title>Page not found - DPR Drishti</title>"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\"><meta name=\"robots\" content=\"noindex\"></head>"
            "<body style=\"font:16px/1.5 system-ui,Segoe UI,Arial,sans-serif;max-width:640px;margin:48px auto;padding:0 24px;color:#1d2733\">"
            "<main><h1>Page not found</h1><p>There is no page at this address.</p>"
            "<ul><li><a href=\"/\">DPR Drishti start page</a></li><li><a href=\"/guide\">Plain-text guide</a></li><li><a href=\"/evaluate\">Open the NH-753B review</a></li></ul></main></body></html>")
