"""Front door: public routes expose only the public showcase; counts agree everywhere; documentation names real things.

@module   tests.test_front_door
@layer    api
@stability stable

Covers FIRST_MINUTE 7.5 and 10 for the pieces that need no browser: the public pages and summary (whitelisted fields,
nothing read from the store, session or query), real 404s and 405s, the ``/evaluate`` entry (idempotent, fragment
token, deep links), the guide's structure, and the consistency rules (every count in the summary, guide, llms.txt, README
and reviewer guide comes from the showcase data; every path and test the reviewer guide names exists).
"""

from __future__ import annotations

import json
import pathlib
import re
from html.parser import HTMLParser

import pytest

from server import middleware, public
from server.showcase import build_summary, links

ROOT = pathlib.Path(__file__).resolve().parent.parent
ALLOWED_KEYS = {
    "schema", "generated_from", "data_build", "provenance",
    "product", "product.name", "product.version", "product.purpose",
    "sample", "sample.id", "sample.title", "sample.extent", "sample.length_km", "sample.total_project_cost_cr",
    "counts", "counts.observations", "counts.by_grade", "counts.by_grade.Critical", "counts.by_grade.Major", "counts.by_grade.Minor",
    "counts.by_grade.Advisory", "counts.by_category", "counts.documents", "counts.structures", "counts.quotes_verified",
    "counts.checked_no_observation", "counts.not_checked",
    "levels", "levels[].n", "levels[].name", "levels[].duty", "levels[].roles", "levels[].url",
    "guided_route_steps",
    "critical_observations", "critical_observations[].id", "critical_observations[].title", "critical_observations[].in_doubt",
    "critical_observations[].url", "critical_observations[].sources", "critical_observations[].sources[].document",
    "critical_observations[].sources[].page", "critical_observations[].sources[].label", "critical_observations[].sources[].url",
    "example_observation", "example_observation.id",
    "deep_links", "how_to_verify", "limits",
    "submission", "submission.repository", "submission.documentation", "submission.reviewer_guide", "submission.video",
}
ALLOWED_KEY_PREFIXES = ("counts.by_category.", "deep_links.")
#: What a public page must never contain: credentials, file paths, quotes' file names, contact details.
FORBIDDEN = [r"Bearer\s", r"\btoken\b", r"X-Officer", r"\.pdf\b", r"\.xlsx\b", r"[A-Z]:\\", r"/home/", r"/Users/", r"[\w.+-]+@[\w-]+\.[\w.]+", r"\b\d{10}\b", r"drishti_visitor", r"Geo Designs"]
PAGES = ["/guide", "/llms.txt", "/api/v2/evaluator/summary"]


@pytest.fixture(autouse=True)
def _scale(monkeypatch):
    from server import config

    monkeypatch.setattr(config, "RATE_LIMIT_SCALE", 50.0)


@pytest.fixture(scope="module")
def src():
    return json.loads((ROOT / "server" / "showcase" / "nh753b.json").read_text(encoding="utf-8"))


def _hrefs(markup: str):
    class P(HTMLParser):
        def __init__(self):
            super().__init__()
            self.out, self.heads = [], []
            self._h = None

        def handle_starttag(self, tag, attrs):
            if tag == "a" and dict(attrs).get("href"):
                self.out.append(dict(attrs)["href"])
            if re.fullmatch(r"h[1-4]", tag):
                self._h = [tag, ""]

        def handle_data(self, data):
            if self._h:
                self._h[1] += data

        def handle_endtag(self, tag):
            if self._h and tag == self._h[0]:
                self.heads.append((tag, self._h[1]))
                self._h = None

    p = P()
    p.feed(markup)
    return p


# ------------------------------------------------------------------------------------------------ whitelist and safety


def test_summary_has_only_whitelisted_fields(anon_client):
    body = anon_client.get("/api/v2/evaluator/summary").json
    keys = set(build_summary.flatten_keys(body))
    extra = {k for k in keys if k not in ALLOWED_KEYS and not k.startswith(ALLOWED_KEY_PREFIXES)}
    assert extra == set()
    assert len(json.dumps(body)) < 20_000


@pytest.mark.parametrize("path", PAGES)
def test_public_pages_leak_nothing(anon_client, path):
    text = anon_client.get(path).get_data(as_text=True)
    for pat in FORBIDDEN:
        assert not re.search(pat, text), (path, pat)
    assert not re.search(r"\"quote\"|quote_verified|\"bbox\"|\"locator\"|\"description\":", text)  # no quoted text, boxes or analysis prose
    assert len(text) < 30_000


def test_public_pages_ignore_query_session_and_every_evaluator_copy(client, anon_client):
    """The same bytes whoever asks, whatever is in the query, and whatever evaluators have done to their own copies."""
    before = {p: anon_client.get(p).get_data() for p in PAGES}
    r = anon_client.post("/api/login", json={"id": "evaluator", "name": "", "visitor": "c3" * 16})
    assert r.status_code == 200
    auth = {"Authorization": "Bearer " + r.json["token"]}
    rid = r.json["sample"]["review_id"]
    anon_client.post(f"/api/v2/reviews/{rid}/observations/F-02/remarks", json={"text": "remark in my own copy"}, headers=auth)
    for p in PAGES:
        assert anon_client.get(p, headers=auth).get_data() == before[p]
        assert anon_client.get(p + "?run=" + rid + "&id=753b2026a1&format=full").get_data() == before[p]


def test_summary_is_read_from_a_file_not_computed_per_request(monkeypatch, anon_client):
    calls = []
    monkeypatch.setattr(build_summary, "build", lambda *a, **k: calls.append(1))
    assert anon_client.get("/api/v2/evaluator/summary").status_code == 200
    assert calls == []


def test_every_non_api_route_is_declared_public_get_only(app):
    rules = [r for r in app.url_map.iter_rules() if not r.rule.startswith("/api/") and r.endpoint != "static"]
    for r in rules:
        assert r.rule in middleware.PUBLIC_PAGES or r.rule in middleware._UI_RULES, r.rule
        assert (r.methods or set()) <= {"GET", "HEAD", "OPTIONS"}, r.rule
    assert {r.rule for r in rules} >= {"/guide", "/llms.txt", "/robots.txt", "/sitemap.xml", "/evaluate", "/docs"}


@pytest.mark.parametrize("path", ["/guide", "/llms.txt", "/robots.txt", "/sitemap.xml", "/api/v2/evaluator/summary", "/evaluate", "/docs"])
@pytest.mark.parametrize("method", ["POST", "PUT", "DELETE", "PATCH"])
def test_public_routes_refuse_other_methods(anon_client, path, method):
    assert anon_client.open(path, method=method, json={}).status_code == 405


# ------------------------------------------------------------------------------------------------ 404 and the shell


def test_unknown_paths_are_real_404s(anon_client):
    for path in ["/nonexistent", "/guide/extra", "/reviews-old", "/.env", "/docs/nope", "/docs/..%2Fserver%2Fapp", "/static/x.js"]:
        r = anon_client.get(path)
        assert r.status_code == 404, path
        assert "<div id=\"root\">" not in r.get_data(as_text=True), path
        assert "/guide" in r.get_data(as_text=True), path
    api = anon_client.get("/api/v2/nothing-here")
    assert api.status_code == 404 and api.json["code"] == "not_found"


def test_known_app_routes_serve_the_titled_shell(anon_client):
    root = anon_client.get("/")
    text = root.get_data(as_text=True)
    assert root.status_code == 200 and "<title>DPR Drishti - Open the NH-753B review or sign in</title>" in text
    assert "87 observations" in text and "3 Critical" in text and "index,follow" in text
    assert "href=\"/guide\"" in text.split("<noscript>")[1]
    app_page = anon_client.get("/reviews/abc/overview")
    assert app_page.status_code == 200 and "noindex" in app_page.get_data(as_text=True)
    assert "<title>Help - DPR Drishti</title>" in anon_client.get("/help/limits").get_data(as_text=True)
    import json as _json

    from server.api.state import UI_DIR

    built = _json.loads((UI_DIR / "manifest.json").read_text(encoding="utf-8"))  # built files carry a content hash (ui/build.sh)
    assert anon_client.get(built["main_js"]).status_code == 200 and anon_client.get(built["main_css"]).status_code == 200
    assert anon_client.get("/main.js").status_code == 404


def test_pages_have_title_description_and_cache_headers(anon_client):
    for path in ["/guide"]:
        r = anon_client.get(path)
        text = r.get_data(as_text=True)
        assert "<title>Evaluator guide (plain text) - DPR Drishti</title>" in text and "<meta name=\"description\"" in text
        assert r.headers["Cache-Control"] == "public, max-age=300" and r.mimetype == "text/html"
    assert anon_client.get("/llms.txt").mimetype == "text/plain"
    assert anon_client.get("/robots.txt").mimetype == "text/plain"
    assert anon_client.get("/sitemap.xml").mimetype == "application/xml"
    s = anon_client.get("/api/v2/evaluator/summary")
    assert s.mimetype == "application/json" and s.headers["Access-Control-Allow-Origin"] == "*"
    assert anon_client.get("/evaluate-text").status_code == 301


def test_robots_and_sitemap_name_only_public_pages(anon_client):
    robots = anon_client.get("/robots.txt").get_data(as_text=True)
    assert "Disallow: /api/" in robots and "Allow: /api/v2/evaluator/summary" in robots and "Sitemap:" in robots
    sm = anon_client.get("/sitemap.xml").get_data(as_text=True)
    assert "/guide" in sm and "/docs/REVIEWER_GUIDE" in sm and "/reviews" not in sm and "/evaluate" not in sm


# ------------------------------------------------------------------------------------------------ summary = data


def test_summary_fields_equal_the_showcase_data(anon_client, src):
    s = anon_client.get("/api/v2/evaluator/summary").json
    obs = src["observations"]
    grades = {g: sum(1 for o in obs if o["grade"]["system"] == g) for g in ("Critical", "Major", "Minor", "Advisory")}
    assert s["counts"]["observations"] == len(obs) == sum(grades.values())
    assert s["counts"]["by_grade"] == grades
    assert s["counts"]["documents"] == len(src["documents"])
    assert s["counts"]["structures"] == len(src["structures"])
    assert s["counts"]["not_checked"] == len(src["not_checked"]) and s["counts"]["checked_no_observation"] == len(src["checked_and_ok"])
    assert s["counts"]["quotes_verified"] == sum(1 for o in obs for r in o["refs"] if r.get("quote_verified"))
    crit = sorted(o["id"] for o in obs if o["grade"]["system"] == "Critical")
    assert [o["id"] for o in s["critical_observations"]] == crit
    for o in s["critical_observations"]:
        real = next(x for x in obs if x["id"] == o["id"])
        assert o["title"] == real["title"] and o["sources"]
        pages = {(r["doc_label"], r["page"]) for r in real["refs"]}
        assert all((x["document"], x["page"]) in pages for x in o["sources"])
    from server.desks import evaluator

    assert s["guided_route_steps"] == len(evaluator.ROUTE)
    assert [lv["name"] for lv in s["levels"][:4]] == ["PIU scrutiny", "RO vetting", "HQ technical scrutiny", "Appraisal desk"]


def test_generated_files_are_current():
    """The summary file, docs/_generated/counts.md and every counts block equal what the data produces now."""
    assert build_summary.stale(build_summary.build()) == []


# ------------------------------------------------------------------------------------------------ guide, llms, links


def test_guide_has_the_structured_headings_in_order(anon_client):
    p = _hrefs(anon_client.get("/guide").get_data(as_text=True))
    heads = [(t, h.strip()) for t, h in p.heads]
    assert [h for t, h in heads if t == "h1"] == ["DPR Drishti: evaluator guide (plain text)"]
    h2 = [h for t, h in heads if t == "h2"]
    assert h2 == ["What it is", "Start here", "The four levels", "NH-753B Sagbara-Netrang - Draft DPR R1: results", "Where the results come from", "Go to a screen",
                  "How to verify", "Limits", "Also submitted", "For machines"]


def test_guide_shows_the_real_counts(anon_client, src):
    text = re.sub(r"<[^>]+>", " ", anon_client.get("/guide").get_data(as_text=True))
    c = build_summary.build(src)["counts"]
    for label, n in [("Observations", c["observations"]), ("Critical", c["by_grade"]["Critical"]), ("Documents read", c["documents"]),
                     ("Structures compared", c["structures"]), ("Not checked", c["not_checked"])]:
        assert re.search(rf"{label}\s+{n}\b", text), (label, n)
    for o in build_summary.build(src)["critical_observations"]:
        assert o["id"] in text and o["sources"][0]["label"] in text


def test_every_internal_link_in_guide_llms_and_summary_resolves(anon_client):
    hrefs = set(_hrefs(anon_client.get("/guide").get_data(as_text=True)).out)
    hrefs |= set(re.findall(r"\]\((/[^)]*)\)", anon_client.get("/llms.txt").get_data(as_text=True)))
    summary = anon_client.get("/api/v2/evaluator/summary").json
    hrefs |= {x for x in re.findall(r"\"(/[^\"]*)\"", json.dumps(summary)) if x.startswith(("/evaluate", "/guide", "/docs", "/llms", "/api"))}
    internal = sorted(h for h in hrefs if h.startswith("/") and "#" not in h)
    assert len(internal) > 20
    for h in internal:
        r = anon_client.get(h)
        assert r.status_code < 400, (h, r.status_code)


def test_submission_links_are_one_value_everywhere(anon_client, monkeypatch):
    monkeypatch.setenv("DRISHTI_REPO_URL", "https://example.org/team/dpr-drishti")
    monkeypatch.setenv("DRISHTI_VIDEO_URL", "https://example.org/watch/drishti")
    s = anon_client.get("/api/v2/evaluator/summary").json["submission"]
    assert s["repository"] == "https://example.org/team/dpr-drishti" and s["video"] == "https://example.org/watch/drishti"
    for path in ("/guide", "/llms.txt"):
        text = anon_client.get(path).get_data(as_text=True)
        assert s["repository"] in text and s["video"] in text, path


def test_unset_links_are_placeholders_the_release_check_catches(monkeypatch):
    monkeypatch.delenv("DRISHTI_REPO_URL", raising=False)
    monkeypatch.delenv("DRISHTI_VIDEO_URL", raising=False)
    assert links.unresolved() == ["video"]
    monkeypatch.setenv("DRISHTI_REPO_URL", "https://example.org/r")
    assert links.unresolved() == ["video"]
    monkeypatch.setenv("DRISHTI_VIDEO_URL", "javascript:alert(1)")  # not an http(s) address: ignored
    assert links.unresolved() == ["video"]


# ------------------------------------------------------------------------------------------------ /evaluate


def _go(client, path, cookie=None):
    if cookie:
        client.set_cookie("drishti_visitor", cookie)
    return client.get(path)


def test_evaluate_signs_in_and_lands_on_the_overview_of_the_visitors_own_copy(app):
    c = app.test_client()
    r = c.get("/evaluate")
    assert r.status_code == 302 and r.headers["X-Robots-Tag"].startswith("noindex") and r.headers["Cache-Control"] == "no-store"
    m = re.fullmatch(r"/reviews/([0-9a-f]+)/overview#t=([^&]+)&v=([0-9a-f]{32})", r.headers["Location"])
    assert m, r.headers["Location"]
    rid, token, vid = m.groups()
    assert rid != "753b2026a1"  # an owner-scoped copy, never the pinned showcase
    me = c.get("/api/v2/me", headers={"Authorization": "Bearer " + token}).json
    assert me["evaluator"] and me["sample_id"] == rid
    assert "drishti_visitor=" + vid in r.headers["Set-Cookie"]


def test_evaluate_is_idempotent_and_separates_visitors(app):
    a = app.test_client()
    first = a.get("/evaluate").headers["Location"].split("#")[0]
    assert a.get("/evaluate").headers["Location"].split("#")[0] == first  # the cookie from the first visit
    assert a.get("/evaluate/overview").headers["Location"].split("#")[0] == first
    other = app.test_client().get("/evaluate").headers["Location"].split("#")[0]
    assert other != first


def test_evaluate_deep_links(app):
    c = app.test_client()
    loc = lambda p: c.get(p).headers["Location"].split("#")[0]
    rid = loc("/evaluate").split("/")[2]
    assert loc("/evaluate/observations/F-02") == f"/reviews/{rid}/observations/F-02?src=r_0011"
    assert loc("/evaluate/observations/F-02?src=r_0013") == f"/reviews/{rid}/observations/F-02?src=r_0013"
    assert loc("/evaluate/observations/F-02?src=r_9999") == f"/reviews/{rid}/observations/F-02?src=r_0011"  # not one of its references
    assert loc("/evaluate/corridor?ch=119700") == f"/reviews/{rid}/corridor?view=map&ch=119700"
    assert loc("/evaluate/corridor?ch=x") == f"/reviews/{rid}/corridor?view=map"
    for tab in ("register", "history", "decision", "documents", "observations"):
        assert loc(f"/evaluate/{tab}") == f"/reviews/{rid}/{tab}"
    assert loc("/evaluate/observations/F-999") == f"/reviews/{rid}/observations"
    assert loc("/evaluate/nothing-like-this") == f"/reviews/{rid}/overview"  # never a 404
    assert loc("/evaluate/observations/..%2f..") == f"/reviews/{rid}/observations"


def test_evaluate_as_level_acts_as_that_levels_role(app):
    c = app.test_client()
    for key, level in (("pd", 1), ("ro", 2), ("hq", 3), ("appraisal", 4)):
        token = re.search(r"#t=([^&]+)", c.get(f"/evaluate?as={key}").headers["Location"]).group(1)
        me = c.get("/api/v2/me", headers={"Authorization": "Bearer " + token}).json
        assert me["role"]["level"] == level and me["evaluator"]


def test_evaluate_new_copies_are_rate_limited_but_repeat_visits_are_not(app, monkeypatch):
    from server import config, ratelimit

    ratelimit.reset()
    monkeypatch.setattr(config, "RATE_LIMIT_SCALE", 0.1)  # 2 new copies per hour per client
    c = app.test_client()
    assert c.get("/evaluate").status_code == 302
    for _ in range(5):
        assert c.get("/evaluate").status_code == 302
    codes = [app.test_client().get("/evaluate").status_code for _ in range(4)]
    assert 429 in codes
    ratelimit.reset()


# ------------------------------------------------------------------------------------------------ documentation


def test_docs_are_served_from_the_docs_folder_only(anon_client):
    assert anon_client.get("/docs").status_code == 200
    assert anon_client.get("/docs/TECHNICAL").status_code == 200
    for bad in ("..", "server", "../README", "_generated", "counts", "ARCHITECTURE.md"):
        assert anon_client.get(f"/docs/{bad}").status_code == 404, bad
    page = anon_client.get("/docs/ETHICS").get_data(as_text=True)
    assert "<script" not in page and "<main" in page


def test_markdown_renderer_escapes_raw_html():
    out = public.render_markdown("# T\n\n<script>alert(1)</script> and `code` and [a](TECHNICAL.md)\n\n| a | b |\n|---|---|\n| 1 | 2 |\n")
    assert "<script" not in out and "&lt;script&gt;" in out and "<code>code</code>" in out and "href=\"/docs/TECHNICAL\"" in out and "<th scope=\"col\">a</th>" in out


# ------------------------------------------------------------------------------------------------ consistency (README, reviewer guide)

README = (ROOT / "README.md").read_text(encoding="utf-8")
STALE = [r"\b41 observations\b", r"\b2 Critical\b", r"DPR " + "Saar" + "thi", r"dark mode", r"dark theme"]


def test_readme_counts_equal_the_data_and_nothing_stale_remains():
    block = re.search(r"<!-- counts:start -->\n(.*?)\n<!-- counts:end -->", README, re.S)
    assert block, "README.md lacks the generated counts block"
    assert block.group(1) == build_summary.counts_lines(build_summary.build())
    for f in [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md")), ROOT / "CHANGELOG.md"]:
        if f.name == "CHANGELOG.md":
            continue
        for pat in STALE:
            assert not re.search(pat, f.read_text(encoding="utf-8"), re.I), (f.name, pat)


def test_every_number_the_readme_states_about_the_sample_is_the_data():
    c = build_summary.build()["counts"]
    text = README
    for m in re.finditer(r"(\d[\d,]*) (observations|Critical|Major|Minor|Advisory|documents|structures)\b", text):
        n, what = int(m.group(1).replace(",", "")), m.group(2)
        ok = {"observations": c["observations"], "Critical": c["by_grade"]["Critical"], "Major": c["by_grade"]["Major"], "Minor": c["by_grade"]["Minor"],
              "Advisory": c["by_grade"]["Advisory"], "documents": c["documents"], "structures": c["structures"]}[what]
        if what == "documents" or what == "structures":
            continue  # other documents (the v1 sample, uploads) are named in running text
        assert n == ok or what == "observations" and "sample" not in text[max(0, m.start() - 80):m.end()].lower(), (m.group(0),)


GUIDE = ROOT / "docs" / "REVIEWER_GUIDE.md"


@pytest.mark.skipif(not GUIDE.exists(), reason="docs/REVIEWER_GUIDE.md not written yet")
def test_reviewer_guide_names_only_things_that_exist():
    text = GUIDE.read_text(encoding="utf-8")
    ticks = set(re.findall(r"`([^`\n]+)`", text))
    tracked = {p for p in __import__("subprocess").run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout.splitlines()}
    corpus = "\n".join((ROOT / p).read_text(encoding="utf-8", errors="ignore") for p in tracked if p.startswith(("tests/", "server/", "ui/src/", "ui/tests/")) and p.endswith((".py", ".js", ".jsx", ".mjs")))
    missing = []
    for t in ticks:
        base = t.split("::")[0].split("#")[0].rstrip("/")
        if re.fullmatch(r"(?:[\w.-]+/)+[\w.*-]+(?:\.[a-z]+)?/?", base) and not base.startswith(("/", "http")) and not base.startswith("api/"):
            if "*" in base:
                continue
            if not any(p == base or p.startswith(base + "/") for p in tracked):
                missing.append(t)
        elif re.fullmatch(r"test_\w+", t) or "::test_" in t:
            name = t.split("::")[-1]
            if f"def {name}(" not in corpus:
                missing.append(t)
        elif re.fullmatch(r"[\w.-]+\.(py|md|json|mjs|jsx)", t):
            if not any(p.endswith("/" + t) or p == t for p in tracked):
                missing.append(t)
    assert missing == []
    for m in re.finditer(r"\]\((docs/[^)#]+|[A-Z_]+\.md|[./]*[\w/.-]+\.md)(?:#[^)]*)?\)", text):
        target = m.group(1)
        assert (GUIDE.parent / target).exists() or (ROOT / target).exists(), target


# ------------------------------------------------------------------------------------------------ saved accessibility snapshots

ARIA = ROOT / "tests" / "aria"


def _first(lines, needle):
    return next((i for i, ln in enumerate(lines, 1) if needle in ln), 0)


def test_saved_entry_snapshot_answers_the_agents_questions_within_a_few_lines():
    """tests/aria/entry.aria.yml is what an agent reading only the accessibility tree gets (rewritten by UPDATE_ARIA=1 in the browser test)."""
    c = build_summary.build()["counts"]
    lines = (ARIA / "entry.aria.yml").read_text(encoding="utf-8").splitlines()
    assert 0 < _first(lines, 'heading "DPR Drishti" [level=1]') <= 14
    assert 0 < _first(lines, 'link "Open the NH-753B review"') <= 90
    levels = [re.search(r'region "(.+)"', ln).group(1) for ln in lines if re.match(r"\s*- region \"(PIU scrutiny|RO vetting|HQ technical scrutiny|Appraisal desk)\"", ln)]
    assert levels == ["PIU scrutiny", "RO vetting", "HQ technical scrutiny", "Appraisal desk"]
    head = "\n".join(lines[:30])
    for n in (c["observations"], c["by_grade"]["Critical"], c["documents"]):
        assert f'strong: "{n}"' in head
    assert len([ln for ln in lines if "Sign in as" in ln and "button" in ln]) == 17


def test_saved_overview_snapshot_has_the_critical_rows_with_sources():
    s = build_summary.build()
    lines = (ARIA / "overview.aria.yml").read_text(encoding="utf-8").splitlines()
    assert 0 < _first(lines, "Not ready to forward") <= 150
    assert 0 < _first(lines, f'row "Decide Critical {s["counts"]["by_grade"]["Critical"]} Incomplete"') <= 150
    rows = [ln for ln in lines if re.match(r"\s*- 'row \"F-\d+ ", ln)]
    assert [re.search(r'row "(F-\d+)', r).group(1) for r in rows] == [o["id"] for o in s["critical_observations"]]
    for r, o in zip(rows, s["critical_observations"]):
        assert o["sources"][0]["label"] in r
    assert 0 < next((i for i, ln in enumerate(lines, 1) if re.search(r'button "DPR p\. \d+: Open ', ln)), 0) <= 150
