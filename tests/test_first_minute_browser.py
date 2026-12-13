"""The first minute in real Chrome: the rushed judge, every role's first click, the agent reading only the accessibility tree.

@module   tests.test_first_minute_browser
@layer    ui
@stability stable

Opt-in (slow; needs Chrome, Playwright, the built UI in ``ui/dist``; the NH-753B dataset folder only for the page image)::

    DRISHTI_E2E=1 [AXE_JS=<path to axe.min.js>] [UPDATE_ARIA=1] python -m pytest tests/test_first_minute_browser.py

A fresh server is started on a free port with a temporary store (same fixture as ``test_e2e_review_workspace``).

* T1 rushed judge: URL -> the Critical findings with their sources in at most 3 clicks and 10 s, no console error, no slow request.
* T2 every role's first click opens a populated screen without asking for a name; officer logins show no Evaluator bar.
* T3 agent: only ``aria_snapshot()`` - the entry button, the four levels, the counts and a source link are found within a
  fixed number of lines (``UPDATE_ARIA=1`` rewrites ``tests/aria/*.aria.yml``, which ``tests/test_front_door.py`` re-checks without a browser).
* T4 no JavaScript: guide, llms.txt, summary, 404 and the no-script start page.
* T5 deep links: each ``/evaluate/...`` address opens the intended screen signed in as the evaluator; a second visit reuses the copy.
* T8 axe (0 serious or critical) on the entry, the guide and the Overview at 1440 and 390 px; no sideways scroll; touch targets.
"""

from __future__ import annotations

import os
import pathlib
import re
import time

import pytest

from tests.test_e2e_review_workspace import base_url  # noqa: F401  (module fixture: a running server)

ROOT = pathlib.Path(__file__).resolve().parent.parent
ARIA = ROOT / "tests" / "aria"
pytestmark = pytest.mark.skipif(os.environ.get("DRISHTI_E2E") != "1", reason="browser checks are opt-in: set DRISHTI_E2E=1")
#: The agent finds each of these within this many lines of the accessibility snapshot of the page.
ENTRY_LINES, OVERVIEW_LINES = 90, 150


@pytest.fixture(scope="module")
def browser():
    sync = pytest.importorskip("playwright.sync_api")
    with sync.sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        yield b
        b.close()


def _page(browser, width=1440, js=True, axe=False):
    ctx = browser.new_context(viewport={"width": width, "height": 900}, java_script_enabled=js)
    pg = ctx.new_page()
    pg.errors, pg.slow, pg.clicks = [], [], 0
    pg.on("pageerror", lambda e: pg.errors.append(str(e)))
    pg.on("console", lambda m: pg.errors.append(m.text) if m.type == "error" else None)

    def done(r):
        t = r.timing
        if t and t.get("responseEnd", 0) > 3000:
            pg.slow.append((r.url, t["responseEnd"]))

    pg.on("requestfinished", done)
    if axe and os.environ.get("AXE_JS"):
        pg.route("**/__axe.js", lambda r: r.fulfill(path=os.environ["AXE_JS"], content_type="application/javascript"))
    return ctx, pg


def _click(pg, locator):
    pg.clicks += 1
    locator.click()


def _line(text: str, needle: str) -> int:
    """1-based number of the first snapshot line containing ``needle`` (0 when absent)."""
    return next((i for i, ln in enumerate(text.splitlines(), 1) if needle in ln), 0)


def _entry_snapshot(pg):
    pg.get_by_role("link", name="Source code").wait_for()  # the summary has arrived
    return pg.locator("body").aria_snapshot()


def _overview_snapshot(pg):
    pg.get_by_role("link", name="F-01", exact=True).first.wait_for()
    return pg.locator("body").aria_snapshot()


def _save(name: str, text: str):
    if os.environ.get("UPDATE_ARIA") == "1":
        ARIA.mkdir(exist_ok=True)
        (ARIA / f"{name}.aria.yml").write_text(text + "\n", encoding="utf-8", newline="\n")


# ------------------------------------------------------------------------------------------------ T1


def test_t1_rushed_judge_sees_sourced_findings_in_three_clicks_and_ten_seconds(base_url, browser):
    ctx, pg = _page(browser)
    t0 = time.perf_counter()
    pg.goto(base_url + "/")
    _click(pg, pg.get_by_role("link", name="Open the NH-753B review"))  # click 1
    pg.wait_for_url(re.compile(r"/reviews/[^/]+/overview$"))
    pg.get_by_role("heading", name=re.compile(r"^Not ready to forward")).wait_for()
    rows = pg.locator("tr.ov__critrow")
    rows.first.wait_for()
    assert rows.count() == 3
    for i in range(3):
        row = rows.nth(i)
        assert re.fullmatch(r"F-\d+", row.get_by_role("link").first.inner_text().strip())
        assert row.locator(".source-ref", has_text=re.compile(r"\bp\. \d+")).count() >= 1, row.inner_text()
    first = rows.first.locator(".source-ref").first
    label = first.inner_text().strip()
    _click(pg, first)  # click 2
    pane = pg.get_by_role("complementary", name=re.compile(r"^Source:"))
    pane.wait_for()
    pane.locator("blockquote.quote").wait_for()
    assert pane.locator("blockquote.quote").inner_text().strip(" \"")  # the quoted text is on screen
    from server import dataset

    if dataset.root() is not None:
        pg.wait_for_function("() => { const i = document.querySelector('.source-page img'); return i && i.complete && i.naturalWidth > 0; }", timeout=30000)
    elapsed = time.perf_counter() - t0
    assert pg.clicks <= 3 and elapsed <= 10, (pg.clicks, elapsed)
    assert re.search(r"[?&]src=r_\d+", pg.url), pg.url
    assert pg.errors == [] and pg.slow == [], (pg.errors, pg.slow, label)
    ctx.close()


# ------------------------------------------------------------------------------------------------ T2


def test_t2_every_roles_first_click_opens_a_populated_screen(base_url, browser):
    ctx, pg = _page(browser)
    pg.goto(base_url + "/")
    pg.get_by_role("link", name="Source code").wait_for()
    names = pg.locator("button[aria-label^='Sign in as']").evaluate_all("els => els.map(e => e.getAttribute('aria-label'))")
    ctx.close()
    assert len(names) == 17  # 15 working roles of the four levels, the Chairman and the Administrator
    for name in names:
        ctx, pg = _page(browser)
        pg.goto(base_url + "/")
        pg.get_by_role("button", name=name, exact=True).click()
        if "Administrator" in name:
            pg.wait_for_url("**/admin")
            pg.get_by_role("heading", level=1).first.wait_for()
        elif "Chairman" in name:
            pg.wait_for_url("**/reviews")
            pg.get_by_role("heading", name="Matters reserved to the Authority").wait_for()  # the Chairman's own desk (reserved matters only)
        else:
            pg.wait_for_url(re.compile(r"/reviews/[^/]+/overview$"))
            pg.get_by_role("heading", name="Observations by grade").wait_for()  # tasks, status or brief first, then the counts
            assert pg.get_by_role("cell", name="87").count() >= 1 or "87" in pg.locator("main").inner_text()
            body = pg.locator("body").inner_text()
            assert not re.search(r"No reviews|Nothing to|Enter your name|cannot be opened", body), (name, body[:200])
        assert pg.locator(".evb").count() == 0, f"{name}: an officer login shows no Evaluator bar"
        assert pg.errors == [], (name, pg.errors)
        ctx.close()


def test_evaluator_bar_is_a_tinted_stepper_with_the_route_length(base_url, browser):
    ctx, pg = _page(browser)
    pg.goto(base_url + "/")
    pg.get_by_role("link", name="Open the NH-753B review").click()
    pg.wait_for_url(re.compile(r"/overview$"))
    bar = pg.get_by_role("region", name="Evaluator")
    bar.wait_for()
    bar.get_by_role("button", name=re.compile(r"^Guided route . step 1 of 11$")).wait_for()  # N comes from the route data (11 steps)
    assert bar.locator("[aria-current=step]").count() == 1 and "PIU scrutiny" in bar.locator("[aria-current=step]").inner_text()
    assert pg.evaluate("getComputedStyle(document.querySelector('.evb')).backgroundColor") == "rgb(231, 240, 246)"  # the accent tint
    before = pg.url.split("?")[0]
    bar.get_by_role("button", name=re.compile(r"^Level 2 .* view as Regional Officer")).click()
    pg.wait_for_function("() => document.querySelector('.evb__select') && document.querySelector('.evb__select').value === 'ro-ro'")
    # the screen keeps its place, on that role's own copy of the review (the id changes, the screen does not)
    assert re.sub(r"/reviews/[0-9a-f]+/", "/reviews/X/", pg.url.split("?")[0]) == re.sub(r"/reviews/[0-9a-f]+/", "/reviews/X/", before)
    assert "/reviews/" + before.split("/reviews/")[1].split("/")[0] + "/" not in pg.url
    assert not re.search(r"[.!?]\s", bar.inner_text()), "no prose in the bar"
    assert pg.errors == []
    ctx.close()


# ------------------------------------------------------------------------------------------------ T3


def test_t3_agent_reads_only_the_accessibility_tree(base_url, browser):
    ctx, pg = _page(browser)
    pg.goto(base_url + "/")
    entry = _entry_snapshot(pg)
    _save("entry", entry)
    lines = entry.splitlines()
    assert 0 < _line(entry, 'heading "DPR Drishti" [level=1]') <= 14
    assert 0 < _line(entry, 'link "Open the NH-753B review"') <= ENTRY_LINES
    assert 0 < _line(entry, 'list "Review levels, from submission to sanction"') <= ENTRY_LINES
    regions = [ln.strip() for ln in lines if re.match(r"\s*- region \"(PIU scrutiny|RO vetting|HQ technical scrutiny|Appraisal desk)\"", ln)]
    assert [re.search(r'"(.+)"', r).group(1) for r in regions] == ["PIU scrutiny", "RO vetting", "HQ technical scrutiny", "Appraisal desk"]
    head = "\n".join(lines[: ENTRY_LINES // 3])
    assert re.search(r"strong: \"87\"", head) and re.search(r"strong: \"3\"", head) and re.search(r"strong: \"15\"", head) and "Critical" in head
    for name in ("Plain-text guide", "Documentation", "Source code"):  # the demo video link appears once its address is set
        assert f'link "{name}"' in entry.split("contentinfo")[1], name
    assert 'region "Sample review"' in entry
    assert len(lines) < 160

    _click(pg, pg.get_by_role("link", name="Open the NH-753B review"))
    pg.wait_for_url(re.compile(r"/overview$"))
    ov = _overview_snapshot(pg)
    _save("overview", ov)
    assert 0 < _line(ov, "Not ready to forward") <= OVERVIEW_LINES
    assert 0 < _line(ov, 'row "Decide Critical 3 Incomplete"') <= OVERVIEW_LINES
    src = [i for i, ln in enumerate(ov.splitlines(), 1) if re.search(r'button "DPR p\. \d+: Open ', ln)]
    assert src and src[0] <= OVERVIEW_LINES, src
    assert len([ln for ln in ov.splitlines() if re.match(r"\s*- link \"F-0[125]\":", ln)]) >= 6  # headline ids + the three rows
    ctx.close()


# ------------------------------------------------------------------------------------------------ T4


def test_t4_without_javascript_the_facts_are_still_there(base_url, browser):
    ctx, pg = _page(browser, js=False)
    for path, ctype in (("/guide", "text/html"), ("/llms.txt", "text/plain"), ("/api/v2/evaluator/summary", "application/json")):
        r = pg.request.get(base_url + path)
        assert r.status == 200 and r.headers["content-type"].startswith(ctype), path
        assert "87" in r.text() and "Critical" in r.text(), path
    assert pg.request.get(base_url + "/nonexistent").status == 404
    pg.goto(base_url + "/guide")
    assert pg.get_by_role("heading", level=1).inner_text().startswith("DPR Drishti")
    assert pg.get_by_role("link", name="F-02", exact=True).first.is_visible()
    pg.goto(base_url + "/")
    assert pg.get_by_role("link", name="Plain-text guide").first.is_visible()
    assert "87 observations" in pg.title() + pg.locator("noscript").first.inner_text() + pg.locator("meta[name=description]").get_attribute("content")
    assert pg.title() == "DPR Drishti - Open the NH-753B review or sign in"
    ctx.close()


# ------------------------------------------------------------------------------------------------ T5


def test_t5_deep_links_open_the_intended_screen_as_the_evaluator(base_url, browser):
    ctx, pg = _page(browser)
    cases = [
        ("/evaluate", r"/reviews/([^/]+)/overview$", "Overview - NH-753B"),
        ("/evaluate/observations/F-02", r"/reviews/([^/]+)/observations/F-02\?src=r_0011$", "Observation F-02 - NH-753B"),
        ("/evaluate/corridor?ch=119700", r"/reviews/([^/]+)/corridor\?view=map&ch=119700$", "Corridor - NH-753B"),
        ("/evaluate/register", r"/reviews/([^/]+)/register$", "Register - NH-753B"),
        ("/evaluate/history", r"/reviews/([^/]+)/history$", "History - NH-753B"),
        ("/evaluate/decision", r"/reviews/([^/]+)/decision$", "Decision - NH-753B"),
    ]
    ids = set()
    for path, rx, title in cases:
        pg.goto(base_url + path)
        pg.wait_for_url(re.compile(rx))
        pg.get_by_role("region", name="Evaluator").wait_for()
        pg.wait_for_function("t => document.title.startsWith(t)", arg=title)
        ids.add(re.search(rx, pg.url).group(1))
        assert "#t=" not in pg.url and "t=" not in pg.url.split("?")[-1], "the handed-over token is cleared from the address bar"
    assert len(ids) == 1, "a second visit reuses the same copy"
    pg.goto(base_url + "/evaluate/observations/F-02")
    pg.wait_for_url(re.compile(r"F-02\?src=r_0011$"))
    pg.wait_for_function("() => document.querySelector('.sp__doc') && document.querySelector('.sp__doc').textContent === 'DPR - page 27'")  # the source pane is open on arrival
    assert pg.errors == [], pg.errors
    ctx.close()


# ------------------------------------------------------------------------------------------------ T8


def _axe(pg, name):
    if not os.environ.get("AXE_JS"):
        pytest.skip("AXE_JS not set")
    pg.add_script_tag(url="/__axe.js")
    res = pg.evaluate("axe.run(document, {runOnly: ['wcag2a','wcag2aa','wcag21a','wcag21aa','best-practice']}).then(r => r.violations.map(v => ({id: v.id, impact: v.impact, target: v.nodes[0].target.join(' ')})))")
    bad = [v for v in res if v["impact"] in ("serious", "critical")]
    assert not bad, f"{name}: {bad}"


@pytest.mark.parametrize("width", [1440, 390])
def test_t8_axe_and_layout_on_entry_guide_and_overview(base_url, browser, width):
    ctx, pg = _page(browser, width=width, axe=True)
    pg.goto(base_url + "/")
    pg.get_by_role("link", name="Source code").wait_for()
    pg.wait_for_timeout(400)
    _axe(pg, f"entry {width}")
    assert pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"), "entry scrolls sideways"
    if width == 390:
        small = pg.evaluate("""() => [...document.querySelectorAll('main button, main a.btn, details > summary')].filter(e => e.offsetParent).map(e => [e.textContent.trim().slice(0, 30), Math.round(e.getBoundingClientRect().height)]).filter(x => x[1] < 44)""")
        assert small == [], small
    pg.goto(base_url + "/guide")
    pg.get_by_role("heading", level=1).wait_for()
    _axe(pg, f"guide {width}")
    assert pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"), "guide scrolls sideways"
    pg.goto(base_url + "/")
    pg.get_by_role("link", name="Open the NH-753B review").click()
    pg.wait_for_url(re.compile(r"/overview$"))
    pg.locator("tr.ov__critrow").first.wait_for()
    pg.wait_for_timeout(400)
    _axe(pg, f"overview {width}")
    assert pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"), "overview scrolls sideways"
    assert pg.errors == [], pg.errors
    ctx.close()
