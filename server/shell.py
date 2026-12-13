"""The single-page UI shell: known app routes, per-route title and description, and the real 404 page.

@module   server.shell
@layer    api
@stability stable

``ui/dist/index.html`` is one file for every screen. The server answers the **first** request of each known route with
that file plus the right ``<title>``, description, ``robots`` and no-script text, so link previews, crawlers and readers
without JavaScript get the correct words (the interface then keeps the title current as the user moves). A path that is
neither a built file nor a known route is a 404, never the shell.

Speed (docs/PERFORMANCE.md): the shell names the files the route needs as ``<link rel="modulepreload">`` (from
``ui/dist/manifest.json``, computed from the real import graph), so the browser does not discover them one import at a time;
the entry route also carries the boot data (:mod:`server.boot`) and, while it matches, the server-rendered entry screen
(``ui/dist/entry.json``), so the sample result and its sourced example are on screen with the first paint.
"""

from __future__ import annotations

import html
import json
import re
import threading
from typing import Any, Dict, List, Tuple

from . import boot, origin
from .api.state import UI_DIR
from .showcase import build_summary

#: Routes of the interface (``ui/src/app/router.js``); anything else is not an app page.
_APP = re.compile(r"^/(reviews(/.*)?|standards|help(/.*)?|admin)?$")
#: First path segment -> (title, indexable).
_TITLES = {"": ("DPR Drishti - Open the NH-753B review or sign in", True), "help": ("Help - DPR Drishti", True), "reviews": ("Reviews - DPR Drishti", False),
           "standards": ("Standards - DPR Drishti", False), "admin": ("Administration - DPR Drishti", False)}


_LOCK = threading.Lock()
_FILES: Dict[str, Tuple[Tuple[int, int], Any]] = {}
#: Boot payload and its script tag, remembered while the source files they come from are unchanged.
_BOOT: Dict[str, Any] = {}


def _json_file(name: str) -> Dict[str, Any]:
    """A JSON file of ``ui/dist`` (``manifest.json``, ``entry.json``), re-read when it changes; ``{}`` when it is missing."""
    p = UI_DIR / name
    try:
        st = p.stat()
    except OSError:
        return {}
    sig = (st.st_mtime_ns, st.st_size)
    with _LOCK:
        hit = _FILES.get(name)
        if hit and hit[0] == sig:
            return hit[1]
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    with _LOCK:
        _FILES[name] = (sig, data)
    return data


def _boot_block() -> Tuple[Dict[str, Any], str, str]:
    """``(payload, version, script tag)`` of the entry screen's boot data, rebuilt when the summary file or the catalogue changes."""
    s = build_summary.SUMMARY
    sig = (s.stat().st_mtime_ns if s.exists() else 0, boot.__file__)
    with _LOCK:
        if _BOOT.get("sig") == sig:
            return _BOOT["data"], _BOOT["v"], _BOOT["tag"]
    data = boot.payload()
    out = (data, boot.version(data), boot.script_tag(data))
    with _LOCK:
        _BOOT.update(sig=sig, data=out[0], v=out[1], tag=out[2])
    return out


def preload_links(seg: str) -> str:
    """``<link rel="modulepreload">`` elements for the files route ``seg`` needs (empty when the build has no manifest)."""
    m = _json_file("manifest.json")
    files: List[str] = list(m.get("main_imports", [])) + list((m.get("routes") or {}).get(seg, []))
    seen, out = set(), []
    for f in files:
        if f not in seen:
            seen.add(f)
            out.append(f'<link rel="modulepreload" href="{html.escape(f, quote=True)}">')
    return "".join(out)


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
            f"<meta property=\"og:title\" content=\"{e(title, quote=True)}\"><meta property=\"og:description\" content=\"{e(desc, quote=True)}\">"
            + origin.head_tags(title, desc, origin.base() + (path if path.startswith("/") else "/" + path), icons=False))
    page = re.sub(r"<meta name=\"description\"[^>]*>", lambda _m: meta, page)
    nos = (f"<noscript><h1>DPR Drishti</h1><p>{e(desc)} The interface needs JavaScript; the same facts are available without it.</p>"
           "<ul><li><a href=\"/guide\">Plain-text guide</a></li><li><a href=\"/llms.txt\">llms.txt</a></li>"
           "<li><a href=\"/api/v2/evaluator/summary\">Summary (JSON)</a></li><li><a href=\"/docs\">Documentation</a></li></ul></noscript>")
    page = re.sub(r"<noscript>.*?</noscript>", lambda _m: nos, page, flags=re.S)
    head = preload_links(seg)
    body_tag = ""
    if seg == "":
        _data, version, tag = _boot_block()
        body_tag = tag
        entry = _json_file("entry.json")
        if entry.get("boot_version") == version and entry.get("html"):
            page = page.replace('<div id="root"></div>', f'<div id="root" data-ssr="1">{entry["html"]}</div>', 1)
    page = page.replace("</head>", head + "</head>", 1) if head else page
    return page.replace('<script type="module"', body_tag + '<script type="module"', 1) if body_tag else page


def not_found_page() -> str:
    """The 404 page: what happened and the ways back (no scripts)."""
    return ("<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\"><title>Page not found - DPR Drishti</title>"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\"><meta name=\"robots\" content=\"noindex\">" + origin.head_tags("Page not found - DPR Drishti", "Detailed Project Report review for National Highways") + "</head>"
            "<body style=\"font:16px/1.5 system-ui,Segoe UI,Arial,sans-serif;max-width:640px;margin:48px auto;padding:0 24px;color:#1d2733\">"
            "<main><h1>Page not found</h1><p>There is no page at this address.</p>"
            "<ul><li><a href=\"/\">DPR Drishti start page</a></li><li><a href=\"/guide\">Plain-text guide</a></li><li><a href=\"/evaluate\">Open the NH-753B review</a></li></ul></main></body></html>")
