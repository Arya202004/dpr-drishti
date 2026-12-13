"""Public pages: the plain-text guide, machine-readable summary, crawler files, documentation and ``/evaluate``.

@module   server.public
@layer    api
@stability stable

Everything here is GET-only and needs no sign-in, and everything here is the **public showcase** and nothing else
(FIRST_MINUTE 7.5): the figures come from the precomputed ``server/showcase/evaluator_summary.json``
(:mod:`server.showcase.build_summary`); no handler reads the store, a session, a query parameter or an uploaded file. The
pages are server-rendered HTML without scripts, so a reader or agent without JavaScript sees the same content.

Routes: ``/guide`` (``/evaluate-text`` redirects), ``/llms.txt``, ``/robots.txt``, ``/sitemap.xml``,
``/api/v2/evaluator/summary``, ``/docs`` and ``/docs/<NAME>`` (the repository's own markdown, whitelisted by directory),
and ``/evaluate[/<screen>]``, which signs a visitor in as the evaluator (idempotent) and redirects to the screen.
"""

from __future__ import annotations

import html
import pathlib
import re
from typing import Any, Dict, List, Optional
from urllib.parse import quote

from flask import Blueprint, Response, jsonify, redirect, request

from . import access, auth, config, origin, ratelimit, roles
from .showcase import build_summary, links

bp = Blueprint("public", __name__)
DOCS_DIR = config.ROOT / "docs"
CACHE = "public, max-age=300"
TITLE = {"guide": "Evaluator guide (plain text) - DPR Drishti"}
#: Screens ``/evaluate/<screen>`` can open: screen name -> review tab.
SCREENS = {"overview": "overview", "observations": "observations", "documents": "documents", "corridor": "corridor", "register": "register", "history": "history", "decision": "decision"}
_OBS = re.compile(r"^F-\d{1,3}$")
_REF = re.compile(r"^r_\d{1,5}$")
_DOC = re.compile(r"^[A-Za-z0-9_]{1,40}$")
_VISITOR = re.compile(r"^[0-9a-f]{16,64}$")


def _esc(x: Any) -> str:
    return html.escape(str(x), quote=True)


def _public(resp: Response, mimetype: Optional[str] = None) -> Response:
    """Cacheable public response (the summary of a build changes only when the data is rebuilt)."""
    if mimetype:
        resp.mimetype = mimetype
    resp.headers["Cache-Control"] = CACHE
    return resp


def summary() -> Dict[str, Any]:
    """The public summary: the precomputed file plus the submission links (configuration, not data)."""
    s = build_summary.load()
    cur = links.links()
    s["submission"] = {"repository": cur["repository"], "documentation": cur["documentation"], "reviewer_guide": cur["reviewer_guide"], "video": cur["video"]}
    s["deep_links"] = {**s["deep_links"], "text_guide": cur["text_guide"], "llms_txt": cur["llms_txt"]}
    return s


# ------------------------------------------------------------------------------------------------ summary, guide, llms


@bp.get("/api/v2/evaluator/summary")
def evaluator_summary() -> Response:
    """The public summary as JSON (counts, Critical observations with page references, levels, deep links, limits)."""
    resp = _public(jsonify(summary()))
    resp.headers["Access-Control-Allow-Origin"] = "*"
    resp.add_etag()
    return resp.make_conditional(request)


def _li(items: List[str]) -> str:
    return "".join(f"<li>{i}</li>" for i in items)


def render_guide(s: Dict[str, Any], site: str = "") -> str:
    """The ``/guide`` page: headings in a fixed order, real counts from the summary, links that work without scripts."""
    c, g, sub = s["counts"], s["counts"]["by_grade"], s["submission"]
    d = s["deep_links"]
    lv = s["levels"]
    levels = _li([
        f"<strong>Level {l['n']}, {_esc(l['name'])}</strong>: {_esc(' and '.join(l['roles']) if len(l['roles']) < 3 else ', '.join(l['roles']))} "
        f"{_esc(l['duty'])}. <a href=\"{_esc(l['url'])}\">View as Level {l['n']}</a>"
        for l in lv if l["n"] <= 4
    ] + [f"<strong>{_esc(lv[4]['name'])}</strong>: it {_esc(lv[4]['duty'])}."])
    rows = [("Observations", c["observations"]), ("Critical", g["Critical"]), ("Major", g["Major"]), ("Minor", g["Minor"]), ("Advisory", g["Advisory"]),
            ("Documents read", c["documents"]), ("Structures compared", c["structures"]), ("Quotes confirmed on their page", c["quotes_verified"]),
            ("Checks with no observation", c["checked_no_observation"]), ("Not checked", c["not_checked"])]
    table = "".join(f"<tr><th scope=\"row\">{_esc(k)}</th><td>{v}</td></tr>" for k, v in rows)
    crit = _li([
        f"<a href=\"{_esc(o['url'])}\">{_esc(o['id'])}</a>: {_esc(o['title'])} (in doubt: {_esc(o['in_doubt'])}; source: "
        + ", ".join(f"<a href=\"{_esc(x['url'])}\">{_esc(x['label'])}</a>" for x in o["sources"]) + ")"
        for o in s["critical_observations"]
    ])
    ex = s["example_observation"]["id"]
    go = _li([
        f"<a href=\"{d['overview']}\">Overview</a>",
        f"<a href=\"{d['observation_example']}\">Observation {_esc(ex)}</a>",
        f"<a href=\"{d['corridor_example']}\">Corridor at Km 119+700</a>",
        f"<a href=\"{d['register']}\">Register of structures</a>",
        f"<a href=\"{d['history']}\">History (who did what)</a>",
        f"<a href=\"{d['decision']}\">Decision (the Project Director's view)</a>",
    ])
    verify = _li([_esc(x) for x in s["how_to_verify"]])
    limits = _li([_esc(x) for x in s["limits"]])
    also = _li([x for x in (
        f"<a href=\"{_esc(sub['repository'])}\" rel=\"noopener\">Source code</a>" if sub.get("repository") else "",
        f"<a href=\"{_esc(sub['documentation'])}\">Documentation index</a>: README, reviewer guide, technical, security",
        f"<a href=\"{_esc(sub['reviewer_guide'])}\">Reviewer guide</a>: each judging criterion, where to look",
        f"<a href=\"{_esc(sub['video'])}\" rel=\"noopener\">Demo video</a>" if sub.get("video") else "",
    ) if x])
    machines = _li([
        f"<a href=\"/api/v2/evaluator/summary\">Summary as JSON</a> (schema {_esc(s['schema'])})",
        f"<a href=\"{_esc(d['llms_txt'])}\">llms.txt</a>",
        f"Data build {_esc(s['data_build'])}; product version {_esc(s['product']['version'])}; generated from {_esc(s['generated_from'])}.",
    ])
    desc = f"{s['product']['name']}: {s['product']['purpose']}. NH-753B sample: {c['observations']} observations, {g['Critical']} Critical, in {c['documents']} documents. Plain-text guide with deep links and limits."
    sec = lambda sid, head, body: f"<section aria-labelledby=\"g-{sid}\"><h2 id=\"g-{sid}\">{head}</h2>{body}</section>"
    body = "".join([
        sec("what", "What it is", "<ul>" + _li([
            "A review system for Detailed Project Reports (DPRs) of National Highways.",
            "It reads the DPR with its schedules, drawings and cost sheets, finds contradictions and gaps, and links each observation to the exact source page.",
            "The file then moves through four review levels, with a decision record at each level.",
        ]) + "</ul>"),
        sec("start", "Start here", "<ul>" + _li([
            f"<a href=\"{d['entry']}\"><strong>Open the NH-753B review</strong></a> (signs you in as Evaluator and opens the Overview)",
            f"<a href=\"/api/v2/evaluator/summary\">Machine-readable summary (JSON)</a>",
            f"<a href=\"{_esc(d['llms_txt'])}\">llms.txt</a>",
        ]) + "</ul>"),
        sec("levels", "The four levels", f"<ol>{levels}</ol>"),
        sec("results", f"{_esc(s['sample']['title'])}: results", f"<table><caption class=\"sr\">Observations by grade and coverage</caption><tbody>{table}</tbody></table>"
            f"<h3>Critical observations</h3><ul>{crit}</ul>"),
        sec("provenance", "Where the results come from", f"<p>{_esc(s['provenance'])}</p>"),
        sec("screens", "Go to a screen", f"<ul>{go}</ul>"),
        sec("verify", "How to verify", f"<ol>{verify}</ol>"),
        sec("limits", "Limits", f"<ul>{limits}</ul>"),
        sec("also", "Also submitted", f"<ul>{also}</ul>"),
        sec("machines", "For machines", f"<ul>{machines}</ul>"),
    ])
    return _page(TITLE["guide"], desc, f"<h1>DPR Drishti: evaluator guide (plain text)</h1><p class=\"meta\">Generated from the reference analysis of NH-753B (data build {_esc(s['data_build'])}). "
                 f"No sign-in needed to read this page.</p>{body}", canonical=f"{site}/guide", alternate=f"{site}/api/v2/evaluator/summary", links_=sub)


_CSS = (
    "body{margin:0;font:16px/1.5 system-ui,Segoe UI,Arial,sans-serif;color:#1d2733;background:#fff}"
    ".wrap{max-width:900px;margin:0 auto;padding:16px 24px 40px}a{color:#0B5C8E}"
    "h1{font-size:28px;margin:16px 0 4px}h2{font-size:19px;margin:24px 0 6px;padding-top:12px;border-top:1px solid #d7dde3}h3{font-size:16px;margin:12px 0 4px}"
    "ul,ol{margin:4px 0 4px 22px;padding:0}li{margin:3px 0}table{border-collapse:collapse}th,td{text-align:left;padding:3px 24px 3px 0}"
    ".bar{display:flex;gap:16px;align-items:center;justify-content:space-between;flex-wrap:wrap;padding:10px 24px;background:#eef1f4;border-bottom:1px solid #d7dde3}"
    ".bar a{margin-right:16px}.brand{font-weight:600;text-decoration:none;color:#1d2733}.meta{color:#4a5560}.sr{position:absolute;left:-9999px}"
    "footer{padding:16px 24px;text-align:center;border-top:1px solid #d7dde3;color:#4a5560;background:#eef1f4}.skip{position:absolute;left:-9999px}.skip:focus{left:8px;top:8px}"
    "pre{background:#f4f6f8;padding:8px;overflow:auto}code{background:#f4f6f8;padding:0 3px}td,th{vertical-align:top}table.doc td,table.doc th{padding:3px 12px 3px 0;border-bottom:1px solid #e3e7eb}"
)


def _page(title: str, desc: str, main: str, canonical: str = "", alternate: str = "", links_: Optional[Dict[str, str]] = None, robots: str = "index,follow") -> str:
    """One server-rendered page with header, main and footer landmarks (no scripts)."""
    canon = f"<link rel=\"canonical\" href=\"{_esc(canonical)}\">" if canonical else ""
    alt = f"<link rel=\"alternate\" type=\"application/json\" href=\"{_esc(alternate)}\">" if alternate else ""
    lk = links_ or {"repository": links.links()["repository"], "video": links.links()["video"], "documentation": "/docs"}
    return (
        "<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\">"
        f"<title>{_esc(title)}</title><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
        f"<meta name=\"description\" content=\"{_esc(desc)}\"><meta name=\"robots\" content=\"{_esc(robots)}\">"
        f"<meta property=\"og:title\" content=\"{_esc(title)}\"><meta property=\"og:description\" content=\"{_esc(desc)}\">{canon}{alt}"
        f"{origin.head_tags(title, desc, canonical)}<style>{_CSS}</style></head><body><a class=\"skip\" href=\"#main\">Skip to main content</a>"
        "<header class=\"bar\"><a class=\"brand\" href=\"/\">DPR Drishti</a><nav aria-label=\"Primary\"><a href=\"/evaluate\">Open the NH-753B review</a><a href=\"/\">Sign in</a></nav></header>"
        f"<main id=\"main\" class=\"wrap\">{main}</main>"
        "<footer><nav aria-label=\"Reviewer links and help\"><a href=\"/help\">Help</a> &middot; <a href=\"/help/privacy\">Privacy</a> &middot; "
        f"<a href=\"/guide\">Plain-text guide</a> &middot; <a href=\"{_esc(lk['documentation'])}\">Documentation</a>"
        + "".join(f" &middot; <a href=\"{_esc(lk[k])}\" rel=\"noopener\">{name}</a>" for k, name in (("repository", "Source code"), ("video", "Demo video")) if lk.get(k))
        + "<br>Sample documents: National Highways Authority of India (NHAI), provided for the hackathon.</nav></footer></body></html>"
    )


@bp.get("/guide")
def guide() -> Response:
    """The plain-text guide: server-rendered, no scripts, counts computed from the analyst-verified review."""
    return _public(Response(render_guide(summary(), origin.base()), mimetype="text/html"))


@bp.get("/evaluate-text")
def guide_alias() -> Response:
    """Old name of the guide."""
    return redirect("/guide", code=301)


def render_llms(s: Dict[str, Any]) -> str:
    """``/llms.txt``: a markdown index for language-model readers (a community convention, not a standard)."""
    c, g, sub, d = s["counts"], s["counts"]["by_grade"], s["submission"], s["deep_links"]
    return "\n".join([
        "# DPR Drishti", "",
        f"> {s['product']['purpose']}. Finds contradictions and gaps in a Detailed Project Report and links each observation to its source page. "
        f"Sample: {s['sample']['title'].split(' - ')[0]}, {c['observations']} observations ({g['Critical']} Critical, {g['Major']} Major, {g['Minor']} Minor, "
        f"{g['Advisory']} Advisory) in {c['documents']} documents.", "",
        "Open the sample without signing in. Every page of the sample comes from one reference analysis; the counts here are generated from it.", "",
        f"Provenance: {s['provenance']}", "",
        "## Start",
        f"- [Open the NH-753B review]({d['entry']}): signs in as Evaluator, lands on Overview",
        f"- [Evaluator guide, plain text]({d['text_guide']}): levels, results, deep links, limits",
        "- [Summary, JSON](/api/v2/evaluator/summary): counts, Critical observations, links", "",
        "## Screens (deep links)",
        f"- [Observation {s['example_observation']['id']}]({d['observation_example']})",
        f"- [Corridor at Km 119+700]({d['corridor_example']})",
        f"- [Register of structures]({d['register']})",
        f"- [History]({d['history']})",
        f"- [Decision]({d['decision']})", "",
        "## Submission",
        *([f"- [Source code]({sub['repository']})"] if sub.get("repository") else []),
        f"- [Documentation index]({sub['documentation']})",
        f"- [Reviewer guide]({sub['reviewer_guide']})",
        *([f"- [Demo video]({sub['video']})"] if sub.get("video") else []), "",
        "## Optional",
        "- [Help, known limits](/help/limits)",
        "- [Privacy](/help/privacy)", "",
    ])


@bp.get("/llms.txt")
def llms() -> Response:
    """Markdown index for language-model readers (plain text, never HTML)."""
    body = render_llms(summary()).replace("](/", f"]({origin.base()}/")
    return _public(Response(body, mimetype="text/plain"))


@bp.get("/robots.txt")
def robots() -> Response:
    """Crawler rules: the public pages are open; the API and the signed-in app are not for crawlers."""
    body = "\n".join([
        "User-agent: *", "Allow: /$", "Allow: /guide", "Allow: /llms.txt", "Allow: /docs", "Allow: /api/v2/evaluator/summary",
        "Disallow: /api/", "Disallow: /reviews", "Disallow: /evaluate", "Disallow: /admin", "", f"Sitemap: {origin.base()}/sitemap.xml", "",
    ])
    return _public(Response(body, mimetype="text/plain"))


@bp.get("/sitemap.xml")
def sitemap() -> Response:
    """The public pages only (the signed-in screens are session-bound and are not listed)."""
    paths = ["/", "/guide", "/docs", "/docs/REVIEWER_GUIDE", "/help", "/llms.txt"]
    urls = "".join(f"<url><loc>{_esc(origin.base() + p)}</loc></url>" for p in paths)
    return _public(Response(f"<?xml version=\"1.0\" encoding=\"UTF-8\"?><urlset xmlns=\"http://www.sitemaps.org/schemas/sitemap/0.9\">{urls}</urlset>", mimetype="application/xml"))


# ------------------------------------------------------------------------------------------------ documentation


def _inline(t: str) -> str:
    t = _esc(t)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lambda m: f"<a href=\"{_doc_link(m.group(2))}\">{m.group(1)}</a>", t)
    return t


def _doc_link(url: str) -> str:
    """Links between repository documents become site paths (``X.md`` and ``docs/X.md`` -> ``/docs/X``)."""
    m = re.fullmatch(r"(?:\.{0,2}/)?(?:docs/)?([A-Za-z0-9_]+)\.md(#[\w-]+)?", url)
    return f"/docs/{m.group(1)}{m.group(2) or ''}" if m else url


def render_markdown(text: str) -> str:
    """A small markdown subset (headings, paragraphs, lists, pipe tables, fenced code, inline code, bold, links); raw HTML is escaped."""
    out: List[str] = []
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("```"):
            j = i + 1
            while j < len(lines) and not lines[j].startswith("```"):
                j += 1
            out.append("<pre>" + _esc("\n".join(lines[i + 1:j])) + "</pre>")
            i = j + 1
        elif re.match(r"^#{1,4} ", ln):
            n = len(ln) - len(ln.lstrip("#"))
            out.append(f"<h{n}>{_inline(ln[n + 1:])}</h{n}>")
            i += 1
        elif ln.startswith("|") and i + 1 < len(lines) and re.match(r"^\|[\s:|-]+\|$", lines[i + 1]):
            cells = lambda r: [c.strip() for c in r.strip().strip("|").split("|")]
            head = "".join(f"<th scope=\"col\">{_inline(c)}</th>" for c in cells(ln))
            j, body = i + 2, []
            while j < len(lines) and lines[j].startswith("|"):
                body.append("<tr>" + "".join(f"<td>{_inline(c)}</td>" for c in cells(lines[j])) + "</tr>")
                j += 1
            out.append(f"<table class=\"doc\"><thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody></table>")
            i = j
        elif re.match(r"^\s*([-*]|\d+\.) ", ln):
            tag = "ol" if re.match(r"^\s*\d+\. ", ln) else "ul"
            items = []
            while i < len(lines) and re.match(r"^\s*([-*]|\d+\.) ", lines[i]):
                items.append("<li>" + _inline(re.sub(r"^\s*([-*]|\d+\.) ", "", lines[i])) + "</li>")
                i += 1
            out.append(f"<{tag}>{''.join(items)}</{tag}>")
        elif ln.strip() and not ln.startswith("<!--"):
            para = [ln]
            i += 1
            while i < len(lines) and lines[i].strip() and not re.match(r"^(#{1,4} |```|\||\s*([-*]|\d+\.) )", lines[i]):
                para.append(lines[i])
                i += 1
            out.append("<p>" + _inline(" ".join(para)) + "</p>")
        else:
            i += 1
    return "\n".join(out)


def _doc_names() -> List[str]:
    return sorted(p.stem for p in DOCS_DIR.glob("*.md") if _DOC.match(p.stem))


@bp.get("/docs", defaults={"name": "README"})
@bp.get("/docs/<name>")
def docs(name: str) -> Response:
    """A document of the repository's ``docs`` folder as HTML (only top-level ``docs/*.md``; ``/docs`` is its index)."""
    if not _DOC.match(name) or name not in _doc_names():
        from flask import abort

        abort(404)
    text = (DOCS_DIR / f"{name}.md").read_text(encoding="utf-8")
    title = next((m.group(1) for m in re.finditer(r"^# (.+)$", text, re.M)), name)
    return _public(Response(_page(f"{title} - DPR Drishti documentation", f"{title}: documentation of DPR Drishti.", render_markdown(text)), mimetype="text/html"))


# ------------------------------------------------------------------------------------------------ evaluate


def _level_role(n: int) -> Optional[str]:
    """First working role of level ``n`` in the catalogue (what the Evaluator bar switches to)."""
    return next((r["id"] for r in roles.ROLES if r.get("level") == n and r["kind"] in ("officer", "external")), None)


def screen_path(rid: str, screen: str, args: Any, obs_refs: Dict[str, List[str]]) -> str:
    """The app path of ``/evaluate/<screen>`` for the visitor's own copy ``rid`` (unknown screens open the Overview)."""
    parts = [p for p in screen.strip("/").split("/") if p]
    tab = SCREENS.get(parts[0]) if parts else "overview"
    if tab is None:
        tab, parts = "overview", []
    base = f"/reviews/{quote(rid)}/{tab}"
    if tab == "observations" and len(parts) > 1:
        oid = parts[1]
        if not _OBS.match(oid) or oid not in obs_refs:
            return base
        src = args.get("src", "")
        src = src if _REF.match(src) and src in obs_refs[oid] else (obs_refs[oid][0] if obs_refs[oid] else "")
        return f"{base}/{oid}" + (f"?src={src}" if src else "")
    if tab == "corridor":
        ch = args.get("ch", "")
        return base + "?view=map" + (f"&ch={ch}" if re.fullmatch(r"\d{1,7}", ch) else "")
    return base


@bp.get("/evaluate", defaults={"screen": ""})
@bp.get("/evaluate/<path:screen>")
def evaluate(screen: str) -> Response:
    """Sign in as the evaluator (idempotent) and redirect to a screen of the visitor's own copy of the sample.

    ``?as=pd|ro|hq|appraisal`` acts as that level's first role. The signed token travels in the URL *fragment*
    (``#t=<token>&v=<visitor>``), which browsers never send to a server or log; the app moves it into storage and removes
    it from the address bar. The visitor id is kept in the ``drishti_visitor`` cookie, so a second visit reuses the same
    copy. New copies are limited per address (``SAMPLE_NEW_PER_IP_HOUR``); repeat visits cost nothing.
    """
    from .api.officers import start_session
    from . import showcase

    vid = request.cookies.get("drishti_visitor", "")
    vid = vid if _VISITOR.match(vid) else ""
    level = {"pd": 1, "ro": 2, "hq": 3, "appraisal": 4}.get(request.args.get("as", ""))
    out = start_session("evaluator", "", vid, _level_role(level) if level else None)
    src = showcase.source() or {}
    refs = {o["id"]: [r["ref_id"] for r in o["refs"]] for o in src.get("observations", [])}
    sample = out.get("sample") or {}
    if sample.get("code") == "rate_limited":  # too many new copies from this address (server.api.reviews._allow_new_copy)
        resp = Response(sample.get("error") or "Too many new sample copies from this address. Please try again later.", status=429, mimetype="text/plain")
        resp.headers["Retry-After"] = "600"
        resp.headers["Cache-Control"] = "no-store"
        return resp
    rid = sample.get("review_id")
    if not rid:
        return Response("The sample review is not installed on this server.", status=503, mimetype="text/plain")
    resp = redirect(f"{screen_path(rid, screen, request.args, refs)}#t={out['token']}&v={out['visitor']}", code=302)
    resp.set_cookie("drishti_visitor", out["visitor"], max_age=365 * 86400, samesite="Lax", path="/")
    resp.headers["X-Robots-Tag"] = "noindex, nofollow"
    resp.headers["Cache-Control"] = "no-store"
    return resp
