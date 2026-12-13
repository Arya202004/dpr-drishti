"""Browser checks of the review workspace in real Chrome against a locally started server.

@module   tests.test_e2e_review_workspace
@layer    ui
@stability stable

Opt-in (slow; needs Chrome, Playwright, the built UI in ui/dist and the NH-753B dataset folder)::

    DRISHTI_E2E=1 [DRISHTI_DATASET_DIR=...] [AXE_JS=<path to axe.min.js>] [E2E_SHOTS=<dir>] python -m pytest tests/test_e2e_review_workspace.py

A fresh Flask process is started on a free port with a temporary store, so the checks never touch real data.
Scenario (one evaluator acting as the Project Director): open the NH-753B review, step observations with J/K, open
the source pane on the cited page with the quote boxed, dismiss an observation with a reason code, see the entry in
History, switch "Act as" (Project Director -> Domain Expert -> Appraisal desk) and see the lens, the decision gate and
the actions follow without a reload (B3), and pass the Decision page gate (blocked with reasons, then ready, then
forwarded). At 390 px no screen scrolls sideways. The page runs under the real Content Security Policy: axe-core
(``AXE_JS``) is served from the same origin by a Playwright route, every screen must have no serious or critical
violation, and no ``securitypolicyviolation`` event or console error may occur.
"""

from __future__ import annotations

import os
import pathlib
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.skipif(os.environ.get("DRISHTI_E2E") != "1", reason="browser checks are opt-in: set DRISHTI_E2E=1")


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def base_url():
    """Start the server in a subprocess (temporary store) and yield its base URL."""
    from server import dataset

    if dataset.root() is None:
        pytest.skip("NH-753B dataset folder not available")
    if not (ROOT / "ui" / "dist" / "manifest.json").exists():
        pytest.skip("UI not built (run ui/build.sh)")
    port = _free_port()
    store = tempfile.mkdtemp(prefix="drishti_e2e_")
    env = {**os.environ, "DRISHTI_STORE": store, "DRISHTI_SECRET": "e2e-secret", "DRISHTI_DATASET_DIR": str(dataset.root()),
           "DRISHTI_ALLOW_HEADER_AUTH": "0", "DRISHTI_MOCK_LLM": "1", "DRISHTI_PREPARE": "0", "PYTHONPATH": str(ROOT)}
    env.pop("GEMINI_API_KEY", None)
    code = f"from server.app import app; app.run(host='127.0.0.1', port={port}, threaded=True)"
    proc = subprocess.Popen([sys.executable, "-c", code], cwd=str(ROOT), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}"
    for _ in range(120):
        try:
            urllib.request.urlopen(url + "/api/health", timeout=1)
            break
        except OSError:
            time.sleep(0.5)
    else:
        proc.kill()
        pytest.fail("server did not start")
    yield url
    proc.terminate()
    proc.wait(10)


@pytest.fixture(scope="module")
def page(base_url):
    """One Chrome page signed in as an evaluator (acting as Project Director, Level 1)."""
    sync = pytest.importorskip("playwright.sync_api")
    with sync.sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        pg = browser.new_page(viewport={"width": 1440, "height": 900})
        pg.errors = []
        pg.on("pageerror", lambda e: pg.errors.append(str(e)))
        pg.on("console", lambda m: pg.errors.append(m.text) if m.type == "error" and "401" not in m.text else None)
        pg.add_init_script("window.__csp = []; document.addEventListener('securitypolicyviolation', e => window.__csp.push(e.violatedDirective + ' ' + e.blockedURI));")
        if os.environ.get("AXE_JS"):
            pg.route("**/__axe.js", lambda r: r.fulfill(path=os.environ["AXE_JS"], content_type="application/javascript"))
        pg.goto(base_url + "/")
        pg.get_by_role("link", name="Open the NH-753B review").click()
        pg.wait_for_url("**/overview")
        pg.rid = pg.evaluate("fetch('/api/v2/me',{headers:{Authorization:'Bearer '+localStorage.getItem('drishti.token')}}).then(r=>r.json()).then(j=>j.sample_id)")
        pg.base = base_url
        yield pg
        browser.close()


def _axe(pg, name):
    """Run axe-core (when AXE_JS is set) and fail on serious or critical violations; save a screenshot if asked."""
    shots = os.environ.get("E2E_SHOTS")
    if shots:
        pg.screenshot(path=str(pathlib.Path(shots) / f"e2e_{name}.png"))
    assert pg.evaluate("window.__csp") == [], f"{name}: CSP violations"
    if not os.environ.get("AXE_JS"):
        return
    pg.add_script_tag(url="/__axe.js")  # same origin: allowed by script-src 'self', no CSP bypass
    res = pg.evaluate("axe.run(document, {runOnly: ['wcag2a','wcag2aa','wcag21a','wcag21aa','best-practice']}).then(r => r.violations.map(v => ({id: v.id, impact: v.impact, n: v.nodes.length, target: v.nodes[0].target.join(' ')})))")
    bad = [v for v in res if v["impact"] in ("serious", "critical")]
    assert not bad, f"{name}: {bad}"


def _open(pg, path, wait):
    pg.goto(f"{pg.base}/reviews/{pg.rid}{path}")
    pg.locator(wait).first.wait_for(timeout=30000)


def test_overview_opens_with_the_readiness_headline(page):
    _open(page, "/overview", ".ov__head")
    page.get_by_text("Not ready to forward:").wait_for()
    assert page.get_by_role("link", name="F-01").first.is_visible()
    tip = page.locator(".rh__gate .rh__tip")
    assert "Not available: 3 Critical observations have no decision" in tip.inner_text()
    assert page.locator(".rh__gate button").get_attribute("aria-disabled") == "true"
    _axe(page, "03_overview")


def test_list_and_j_k_stepping(page):
    _open(page, "/observations", ".ol__table tbody tr")
    assert page.locator(".ol__count em").inner_text() == "87"  # lens default "To decide" on a fresh review
    _axe(page, "04_list")
    page.locator(".ol__table tbody tr", has_text="F-01").first.click()
    page.wait_for_url("**/observations/F-01**")
    page.locator(".od__title").wait_for()
    page.keyboard.press("j")
    page.wait_for_url("**/observations/F-02**")
    assert page.locator(".od__title").inner_text() == "Land requirement does not reconcile"
    assert page.locator(".od__step em").inner_text() == "2 of 87"
    page.keyboard.press("k")
    page.wait_for_url("**/observations/F-01**")
    page.keyboard.press("j")
    page.wait_for_url("**/observations/F-02**")


def test_source_pane_opens_the_cited_page_with_the_quote_boxed(page):
    pane = page.locator(".sp")
    pane.locator(".sp__page img").wait_for(timeout=30000)
    page.wait_for_function("() => { const i = document.querySelector('.sp__page img'); return i && i.complete && i.naturalWidth > 0; }")
    assert pane.locator(".sp__doc").inner_text() == "DPR - page 27"
    assert pane.locator(".sp__box:not(.sp__box--other)").count() == 1
    page.locator(".od__lv").nth(2).locator(".source-ref").click()  # the land table on page 46
    page.wait_for_function("() => document.querySelector('.sp__doc').textContent === 'DPR - page 46'")
    assert "Source 3 of 8" in pane.locator(".sp__tools").inner_text()
    assert "src=" in page.url
    _axe(page, "05_detail")


def test_dismiss_with_a_reason_and_see_it_in_history(page):
    page.keyboard.press("d")
    form = page.locator("form.rv-form")
    form.wait_for()
    form.get_by_role("button", name="Record dismissal").click()
    form.get_by_text("Select a reason code.").wait_for()
    form.locator("select").select_option("DIS-03")
    form.locator("textarea").fill("Settled by the land plan in Volume III, page 12.")
    form.get_by_role("button", name="Record dismissal").click()
    page.get_by_text("F-02 dismissed. Reason: Addressed elsewhere in the submission.").wait_for()
    page.locator(".od__status", has_text="Dismissed by Project Director").wait_for()
    _open(page, "/history", ".hi__table")
    row = page.locator(".hi__table tr", has_text="Dismissed")
    row.wait_for()
    assert "F-02" in row.inner_text() and "Settled by the land plan" in row.inner_text()
    assert "none altered" in page.locator(".hi__check").inner_text()
    _axe(page, "10_history")


def test_documents_and_viewer(page):
    _open(page, "/documents", ".dc__table")
    assert page.locator(".dc__table tbody tr").count() == 15
    _axe(page, "06_documents")
    page.get_by_role("link", name="DPR", exact=True).click()
    page.wait_for_url("**/documents/d_dpr**")
    page.goto(f"{page.base}/reviews/{page.rid}/documents/d_dpr/p/27?hl=r_0011")
    page.locator(".dv__paper img").wait_for(timeout=30000)
    assert page.locator(".sp__box").count() >= 1
    assert "Observations on this page" in page.locator(".dv__side").inner_text()
    _axe(page, "06_viewer")


def _act_as(pg, role):
    """Switch the evaluator's role in the evaluator bar and wait until the session names it."""
    pg.get_by_label("Act as").select_option(role)
    # each role views its own copy of the review at its level (made on the first switch, which takes a moment); wait for it
    probe = """async r => { const h = {headers: {Authorization: 'Bearer ' + localStorage.getItem('drishti.token')}};
        const me = await (await fetch('/api/v2/me', h)).json(); if (me.act_as !== r || !me.sample_id) return null;
        const rv = await (await fetch('/api/v2/reviews/' + me.sample_id, h)).json();
        return rv.lens && rv.lens.role === r ? me.sample_id : null; }"""
    for _ in range(120):
        sid = pg.evaluate(probe, role)
        if sid:
            pg.rid = sid
            return
        pg.wait_for_timeout(500)
    raise AssertionError(f"the session never switched to {role}")


def test_act_as_changes_lens_gate_and_actions_without_reload(page):
    _open(page, "/corridor", ".ld")
    assert page.locator(".cor-lens").count() == 0  # Project Director: the whole corridor, no lens line
    assert page.locator(".rh__actions .btn-primary").inner_text().strip().endswith("Forward to Regional Office")
    page.evaluate("window.__noReload = true")
    _act_as(page, "hq-de")
    page.locator(".cor-lens", has_text="Structures and differences").wait_for(timeout=15000)
    page.locator(".rh__actions .btn-primary", has_text="Mark volume complete").wait_for(timeout=15000)
    _open(page, "/observations/F-09", ".od__title")
    page.locator(".od__actions .btn-primary").wait_for()
    assert page.locator(".od__actions button", has_text="Refer").count() == 0  # the Domain Expert does not refer
    _act_as(page, "l4-member")
    _open(page, "/corridor", ".ld")
    page.locator(".cor-lens", has_text="Open Critical and Major").wait_for(timeout=15000)
    page.locator(".rh__actions .btn-primary", has_text="Record recommendation").wait_for(timeout=15000)
    _open(page, "/overview", "#ov-brief")  # the Appraisal desk leads with the brief
    _act_as(page, "piu-pd")
    _open(page, "/observations/F-09", ".od__title")
    page.locator(".od__actions button", has_text="Refer to RO vetting").wait_for(timeout=15000)
    assert page.evaluate("window.__noReload") is None  # navigation is client-side; the flag only survives without a reload
    _axe(page, "act_as")


@pytest.mark.parametrize("path, wait", [("/overview", ".ov__head"), ("/corridor", ".ld"), ("/register", ".reg-table, table")])
def test_mobile_screens_do_not_scroll_sideways(page, path, wait):
    page.set_viewport_size({"width": 390, "height": 844})
    try:
        _open(page, path, wait)
        page.wait_for_timeout(400)
        width = page.evaluate("document.documentElement.scrollWidth")
        assert width <= 400, f"{path}: {width}"
        page.get_by_role("button", name="Menu").click()  # the navbar collapses behind one button
        assert page.locator("#nav-search").is_visible()
        page.get_by_role("button", name="Menu").click()
    finally:
        page.set_viewport_size({"width": 1440, "height": 900})


def test_decision_page_is_gated_until_ready_then_forwards(page):
    _open(page, "/decision", ".dp__head")
    assert page.locator(".dp__head").inner_text() == "Not ready to forward"
    primary = page.locator(".dp__acts .btn-primary")
    assert primary.get_attribute("aria-disabled") == "true"
    assert "Forward to Regional Office is not available" in page.locator("#dp-reason").inner_text()
    _axe(page, "11_decision")
    h = {"Authorization": "Bearer " + page.evaluate("localStorage.getItem('drishti.token')"), "Content-Type": "application/json"}
    for oid in ("F-01", "F-05"):
        page.request.post(f"{page.base}/api/v2/reviews/{page.rid}/observations/{oid}/decision", headers=h, data='{"action":"accept","reason_code":"ACC-01","reason_text":"Checked against the cited pages."}')
    for kind in ("test_check_5pct", "inspection_report"):
        page.request.post(f"{page.base}/api/v2/reviews/{page.rid}/certificates", headers=h, data='{"kind":"%s","date":"2026-12-13"}' % kind)
    page.reload()
    page.locator(".dp__head").wait_for()
    page.get_by_role("button", name="Template").click()
    page.wait_for_function("() => document.querySelector('.dp__note-h').textContent.includes('draft saved')", timeout=15000)
    page.wait_for_function("() => !document.querySelector('.dp__acts .btn-primary').getAttribute('aria-disabled')")
    assert page.locator(".dp__head").inner_text().startswith("Ready to forward")
    page.locator(".dp__acts .btn-primary").click()
    page.get_by_role("dialog").get_by_role("button", name="Forward to Regional Office").click()
    page.locator(".dp__alert--ok", has_text="Forwarded").wait_for(timeout=15000)
    assert not page.errors, page.errors


def test_mobile_detail_is_one_column(page):
    page.set_viewport_size({"width": 390, "height": 844})
    _open(page, "/observations/F-07", ".od__title")
    assert page.locator(".od__mbar").is_visible() and not page.locator(".sp").is_visible()
    assert page.locator(".navbar").is_hidden()
    page.wait_for_function("() => !document.querySelector('.od__actions .btn-primary').disabled", timeout=30000)  # the crop counts as the source shown
    width = page.evaluate("document.documentElement.scrollWidth")
    assert width <= 400, width
    _axe(page, "13_mobile")
    page.set_viewport_size({"width": 1440, "height": 900})
